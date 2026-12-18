"""Inventory release bytecode and block calls to retired entry points, including method handles."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile

from build_order import build_order

ROOT = Path(__file__).resolve().parents[1]
WALLET = "io/wifi/starrailexpress/cca/SREPlayerShopComponent"
ROLES = "io/wifi/starrailexpress/api/TMMRoles"
SRE = "star-rail-express"
UPSTREAM = (SRE, "habitrain-core", "habitrain-lottery")
PRIVATE_TYPES = {
    "io/wifi/starrailexpress/SRE", "io/wifi/starrailexpress/client/SREClient",
    "com/habitrain/lottery/storage/PlayerLotteryStore", "com/habitrain/lottery/storage/PlayerLotteryData",
    "com/habitrain/lottery/mail/LocalMailboxStore", "com/habitrain/lottery/network/LotteryNetwork",
}
DESCRIPTOR = re.compile(r"L([a-zA-Z_$][\w$]*(?:/[\w$]+)+)[;<]")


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
        # Also cover arrays, annotations, generic signatures and descriptor-only dependencies.
        if isinstance(item, str) and "/" in item:
            types.update(DESCRIPTOR.findall(item))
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
    return packaged_classes(jars[0])


def packaged_classes(path):
    with ZipFile(path) as jar:
        return {name[:-6] for name in jar.namelist() if name.endswith(".class")}


def declared_roles(directory):
    files = list((directory / "src/roleApi").glob("*.api"))
    names = [line.split()[1] for file in files for line in file.read_text(encoding="utf-8").splitlines()
             if line.startswith("class ")]
    if not names or len(set(names)) != len(names):
        raise ValueError("Missing or duplicate role API declarations")
    return set(names)


def check_inputs(directory, module, public, roles, required=()):
    """Loom can regroup classifiers, so compare the union of visible classes after remapping."""
    path = directory / "build/reports/compile-isolation.json"
    if not path.exists():
        raise ValueError(f"{module} missing compiler inventory. Rebuild with build-all")
    data = json.loads(path.read_text(encoding="utf-8"))
    digest = hashlib.sha256((directory / "build.gradle").read_bytes()).hexdigest()
    if data["module"] != module or digest != data["build_sha256"] or "compileJava" not in data["tasks"]:
        raise ValueError(f"{module} stale compiler inventory")
    for task, inputs in data["tasks"].items():
        visible = {name.removesuffix(".class") for name in inputs["classes"]}
        invalid = visible - public
        if invalid:
            raise ValueError(f"{module} {task} exposes implementation classes: {sorted(invalid)[:8]}")
        if not visible or not inputs["jars"] or any(
                "legacy-api" in jar or not jar.endswith("-api.jar") for jar in inputs["jars"]):
            raise ValueError(f"{module} unexpected upstream libraries: {inputs['jars']}")
        role_jar = any(jar.endswith("-role-api.jar") for jar in inputs["jars"])
        if role_jar and module in {"habitrain-skins", "pifu-mod"}:
            raise ValueError(f"{module} must use the base API only")
        if bool(visible & roles) != role_jar:
            raise ValueError(f"{module} undeclared role API on {task}")
        if task == "compileJava" and set(required) - visible:
            raise ValueError(f"{module} release references classes outside the compile inputs: "
                             f"{sorted(set(required) - visible)[:8]}")
    return {task: inputs["jars"] for task, inputs in data["tasks"].items()}


def audit(modules, artifacts, isolation=False):
    implementations, exports, roles = {}, {}, set()
    report = {"api_classes": {}, "consumers": {}, "violations": []}
    for module in modules:
        name = module["id"]
        if name not in UPSTREAM:
            continue
        api = classes(module, "api")
        report["api_classes"][name] = len(api)
        game = packaged_classes(artifacts[module["mod_id"]])
        if name == SRE:
            roles = classes(module, "role-api")
            if roles != declared_roles(ROOT / module["dir"]) or roles & api:
                raise ValueError("Role API differs from its explicit declarations or shadows the base API")
            report["api_classes"]["role-api"] = len(roles)
            api |= roles
        invalid = (api - game) | {cls for cls in api if "mixin" in cls.lower() or "/internal/" in cls
                                  or cls.partition("$")[0] in PRIVATE_TYPES}
        if not api or invalid:
            raise ValueError(f"{name} contains invalid API classes: {sorted(invalid)[:8]}")
        implementations[name] = game - api
        exports[name] = api

    for module in modules:
        name = module["id"]
        directory = ROOT / module["dir"]
        gradle = (directory / "build.gradle").read_text(encoding="utf-8")
        gradle = re.sub(r"(?m)^\s*//[^\n]*", "", gradle)
        downstream = module["layer"] >= 3
        if downstream and re.search(r"star_rail_express:[^\n'\"]+:dev\b", gradle):
            report["violations"].append(f"{name} consumes SRE :dev")
        if downstream and not re.search(r"""modCompileOnly\s*\(\s*['"]org.agmas:star_rail_express:[^'"]+:api['"]""", gradle):
            report["violations"].append(f"{name} missing compile-only SRE :api dependency")
        legacy = [line.strip() for line in gradle.splitlines() if "legacy-api" in line or "legacyApiJar" in line]
        if legacy:
            report["violations"].append(f"{name} declares retired compile headers")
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
        inputs = {}
        if isolation and downstream:
            public = set().union(*(v for k, v in exports.items() if k != name))
            try:
                inputs = check_inputs(directory, name, public, roles, types & public)
            except ValueError as error:
                report["violations"].append(str(error))
        used = {src: sorted(types & available) for src, available in implementations.items()
                if src != name and available & types}
        if downstream and used:
            for src, found in used.items():
                report["violations"].append(f"{name} references {src} implementation classes: {found[:8]}")
        report["consumers"][name] = {
            "compile_headers": legacy, "compile_inputs": inputs,
            "role_api_references": sorted(types & roles) if name != SRE else [],
            "implementation_references": used, "retired_method_references": methods,
        }
    return report


def verify(modules, artifacts, isolation=False):
    report = audit(modules, artifacts, isolation)
    result = ROOT / "build/verification/api-consumers.json"
    result.parent.mkdir(parents=True, exist_ok=True)
    result.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    consumers = [name for name, data in report["consumers"].items() if data["compile_headers"]]
    checked = sum(bool(data["compile_inputs"]) for data in report["consumers"].values())
    print(f"Compile-only legacy headers: {len(consumers)} modules. Compiler inventories: {checked}. "
          "See build/verification/api-consumers.json")
    if report["violations"]:
        raise ValueError("\n".join(report["violations"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-isolation", action="store_true", help="Also validate actual JavaCompile inputs from build-all")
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
