"""Inventory release bytecode and block calls to retired entry points, including method handles."""

import argparse
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile

from build_order import build_order

ROOT = Path(__file__).resolve().parents[1]
WALLET = "io/wifi/starrailexpress/cca/SREPlayerShopComponent"
ROLES = "io/wifi/starrailexpress/api/TMMRoles"
SRE_HEADER_USERS = {
    "habitrain-lottery", "habi-role-port", "train-double-kghua", "habitrain-skins", "paths-role",
    "vanilla-override", "cheese-role-pack", "qihai", "bing", "fengliang", "xiaoyu", "tulpa-addon",
    "wofen", "projektred", "legion", "morpheus",
}


def constant_pool(data):
    """Read JVMS 4.4 entries needed for type and method dependencies. Skip numeric constants."""
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Invalid class file")

    def u2(offset):
        return struct.unpack_from(">H", data, offset)[0]

    pool = [None] * u2(8)
    cursor = 10
    index = 1
    while index < len(pool):
        tag = data[cursor]
        cursor += 1
        if tag == 1:
            length = u2(cursor)
            cursor += 2
            pool[index] = data[cursor:cursor + length].decode("utf-8", errors="replace")
            cursor += length
        elif tag in (7, 8, 16, 19, 20):
            pool[index] = (tag, u2(cursor))
            cursor += 2
        elif tag in (9, 10, 11, 12, 17, 18):
            pool[index] = (tag, u2(cursor), u2(cursor + 2))
            cursor += 4
        elif tag in (5, 6):
            cursor += 8
            index += 1
        elif tag == 3 or tag == 4:
            cursor += 4
        elif tag == 15:
            cursor += 3
        else:
            raise ValueError(f"Unexpected constant tag {tag}")
        index += 1
    return pool


def references(pool):
    types, calls = set(), set()
    for item in pool:
        if not isinstance(item, tuple):
            continue
        if item[0] == 7:
            types.add(pool[item[1]])
        elif item[0] in (10, 11):
            owner = pool[pool[item[1]][1]]
            _, name, descriptor = pool[item[2]]
            if ((owner == WALLET and pool[name] in {"addToBalance", "setBalance"} and pool[descriptor] == "(I)V")
                    or (owner == ROLES and pool[name] in {"registerRole", "registerBuiltin"})):
                calls.add(pool[name])
    return types, calls


def classes(module, classifier):
    folder = ROOT / module["dir"] / "build/libs"
    jars = list(folder.glob(f'*-{module["version"]}-{classifier}.jar'))
    if len(jars) != 1:
        raise ValueError(f"Missing or ambiguous {module['id']} {classifier} classifier: {jars}")
    with ZipFile(jars[0]) as jar:
        return {f[:-6] for f in jar.namelist() if f.endswith(".class")}


def audit(modules, artifacts):
    headers = {}
    report = {"api_classes": {}, "consumers": {}, "violations": []}
    for module in modules:
        name = module["id"]
        if name in {"star-rail-express", "habitrain-core", "habitrain-lottery"}:
            api = classes(module, "api")
            report["api_classes"][name] = len(api)
            if any("mixin" in cls.lower() for cls in api):
                report["violations"].append(f"{name} API contains Mixin classes")
            if name != "habitrain-core":
                headers[name] = classes(module, "legacy-api") - api
    for module in modules:
        name = module["id"]
        gradle = (ROOT / module["dir"] / "build.gradle").read_text(encoding="utf-8")
        gradle = re.sub(r"(?m)^\s*//[^\n]*", "", gradle)
        if module["layer"] >= 3 and re.search(r"star_rail_express:[^\n'\"]+:dev\b", gradle):
            report["violations"].append(f"{name} consumes SRE :dev")
        legacy = sorted(set(re.findall(r"([\w.]+:[\w.-]+):[^\n'\"]+:legacy-api\b", gradle)))
        for dependency in legacy:
            if dependency == "org.agmas:star_rail_express" and name in SRE_HEADER_USERS:
                continue
            if dependency == "com.habitrain.lottery:habitrain_lottery" and name == "train-double-kghua":
                continue
            report["violations"].append(f"{name} introduced legacy headers for {dependency}")
        types, methods = set(), {}
        with ZipFile(artifacts[module["mod_id"]]) as jar:
            for file in jar.namelist():
                if not file.endswith(".class"):
                    continue
                referenced, calls = references(constant_pool(jar.read(file)))
                types.update(referenced)
                for call in sorted(calls):
                    if call == "registerBuiltin" and name == "star-rail-express":
                        continue
                    # The deprecated varargs ABI delegates to its one-argument overload.
                    if call == "registerRole" and file == ROLES + ".class" and name == "star-rail-express":
                        continue
                    methods.setdefault(call, []).append(file[:-6])
                    report["violations"].append(f"{name} {file} references {call}")
        used = {src: sorted(types & available) for src, available in headers.items()
                if src != name and available & types}
        report["consumers"][name] = {"compile_headers": legacy, "legacy_class_constants": used,
                                     "retired_method_references": methods}
    return report


def verify(modules, artifacts, isolation=False):
    report = audit(modules, artifacts)
    result = ROOT / "build/verification/api-consumers.json"
    result.parent.mkdir(parents=True, exist_ok=True)
    result.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    consumers = [name for name, data in report["consumers"].items() if data["compile_headers"]]
    print(f"Compile-only legacy headers: {len(consumers)} modules. See build/verification/api-consumers.json")
    if report["violations"]:
        raise ValueError("\n".join(report["violations"]))
    if isolation and consumers:
        raise ValueError("Legacy headers still used by " + ", ".join(consumers))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-isolation", action="store_true", help="Also reject transitional compile headers")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "workspace.manifest.json").read_text(encoding="utf-8-sig"))
    jars = {}
    for path in (ROOT / "dist").glob("*.jar"):
        with ZipFile(path) as z:
            mod_id = json.loads(z.read("fabric.mod.json"))["id"]
            if mod_id in jars:
                raise ValueError(f"Duplicate mod {mod_id}")
            jars[mod_id] = path
    verify(build_order(manifest), jars, args.require_isolation)
