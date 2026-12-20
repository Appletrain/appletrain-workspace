"""Inventory release bytecode and block calls to retired entry points, including method handles."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile

from build_order import build_order

ROOT = Path(__file__).resolve().parents[1]
WALLET = "io/wifi/starrailexpress/cca/SREPlayerShopComponent"
ROLES = "io/wifi/starrailexpress/api/TMMRoles"
CORE_ROLES = "com/habitrain/core/api/role/"
SRE = "star-rail-express"
CORE = "habitrain-core"
CORE_ISOLATED = {
    "compileApiJava": "src/api/java",
    "compileRoleExampleJava": "src/roleExample/java",
    "compileRoleRulesJava": "src/main/java/com/habitrain/core/role/rules",
}
UPSTREAM = (SRE, "habitrain-core", "habitrain-lottery")
PRIVATE_TYPES = {
    "io/wifi/starrailexpress/SRE", "io/wifi/starrailexpress/client/SREClient",
    "com/habitrain/lottery/storage/PlayerLotteryStore", "com/habitrain/lottery/storage/PlayerLotteryData",
    "com/habitrain/lottery/mail/LocalMailboxStore", "com/habitrain/lottery/network/LotteryNetwork",
}
DESCRIPTOR = re.compile(r"L([a-zA-Z_$][\w$]*(?:/[\w$]+)+)[;<]")


def constant_pool(data):
    return constant_pool_end(data)[0]


def constant_pool_end(data):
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
    return pool, cursor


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
                    or (owner == ROLES and pool[name] in {"register", "registerRole", "registerBuiltin"})
                    or (owner == "io/wifi/starrailexpress/api/SRERole" and pool[name] == "registerAs")
                    or (owner == "io/wifi/starrailexpress/api/RoleSkill" and pool[name] == "registerLegacy")
                    or (owner.startswith(CORE_ROLES) and owner.endswith("/RoleDefinition") and pool[name] == "fromRole")):
                calls.add(pool[name])
    return types, calls


def retired_role_types(types):
    """Reject pre-versioned, v1 and v2 APIs, even if an obsolete class is packaged but unused."""
    return {cls for cls in types if cls.startswith(CORE_ROLES) and not cls.startswith(CORE_ROLES + "v3/")}


def classifier(module, kind):
    folder = ROOT / module["dir"] / "build/libs"
    jars = list(folder.glob(f'*-{module["version"]}-{kind}.jar'))
    if len(jars) != 1:
        raise ValueError(f"Missing or ambiguous {module['id']} {kind} classifier: {jars}")
    with ZipFile(jars[0]) as jar:
        return {name[:-6]: hashlib.sha256(jar.read(name)).hexdigest()
                for name in jar.namelist() if name.endswith(".class")}


def content_jars(path):
    """The two Lottery source sets ship inside the main artifact. Other nested JARs are vendors."""
    with ZipFile(path) as jar:
        yield jar
        for name in jar.namelist():
            if name.startswith("META-INF/jars/habitrain_prelaunch") and name.endswith(".jar"):
                with ZipFile(io.BytesIO(jar.read(name))) as nested:
                    yield nested


def packaged_classes(path):
    return {name[:-6] for jar in content_jars(path) for name in jar.namelist() if name.endswith(".class")}


def class_owners(modules, artifacts):
    providers = {}
    for module in modules:
        for cls in packaged_classes(artifacts[module["mod_id"]]):
            providers.setdefault(cls, []).append(module["id"])
    duplicates = [f"{cls} in {sorted(names)}" for cls, names in providers.items() if len(names) > 1]
    if duplicates:
        raise ValueError("Conflicting class owners: " + ", ".join(sorted(duplicates)))
    return {cls: names[0] for cls, names in providers.items()}


def declared_roles(directory):
    declarations = {}
    for file in sorted((directory / "src/roleApi").glob("*.api")):
        cls = None
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.startswith("class "):
                cls = line.split()[1]
                if cls in declarations:
                    raise ValueError(f"duplicate role API declaration: {cls}")
                declarations[cls] = []
            if cls and line.strip() and not line.strip().startswith("#"):
                declarations[cls].append(line.strip())
    if not declarations:
        raise ValueError("Missing role API declarations")
    return declarations


def allowed(consumer, provider):
    # Only Core still compiles against the named SRE :dev artifact.
    return consumer == provider or (consumer, provider) == ("habitrain-core", SRE)


def check_core_inventory(directory, data):
    """A stale or empty isolated task must not make a Core implementation dependency disappear."""
    script = directory / "gradle/api-sourceset-isolation.gradle"
    if not script.is_file() or data.get("isolation_sha256") != hashlib.sha256(script.read_bytes()).hexdigest():
        raise ValueError("habitrain-core stale isolation configuration. Rebuild with build-all")
    main = set(data["tasks"]["compileJava"].get("sources", ()))
    for task, root in CORE_ISOLATED.items():
        inputs = data["tasks"].get(task, {})
        sources = set(inputs.get("sources", ()))
        expected = {p.relative_to(directory).as_posix() for p in (directory / root).rglob("*.java")}
        if not expected or not sources.issuperset(expected) or main.intersection(sources):
            raise ValueError(f"habitrain-core missing, stale or duplicated sources on {task}")
        jars = inputs.get("jars", [])
        if (len(jars) != 2 or any(not name.startswith("star_rail_express-") or not name.endswith("-api.jar")
                                 or "legacy-api" in name for name in jars)
                or sum(name.endswith("-role-api.jar") for name in jars) != 1):
            raise ValueError(f"habitrain-core requires only SRE :api and :role-api on {task}: {jars}")


def check_inputs(directory, module, public, roles, required=(), *, owners=None, downstream=True, local_api=()):
    """Loom can regroup classifiers, so compare the union of visible classes after remapping."""
    path = directory / "build/reports/compile-isolation.json"
    if not path.exists():
        raise ValueError(f"{module} missing compiler inventory. Rebuild with build-all")
    data = json.loads(path.read_text(encoding="utf-8"))
    digest = hashlib.sha256((directory / "build.gradle").read_bytes()).hexdigest()
    if (data["module"] != module or digest != data["build_sha256"] or "compileJava" not in data["tasks"]
            or (owners is not None and data.get("format") != 2)):
        raise ValueError(f"{module} stale compiler inventory. Rebuild with build-all")
    if module == CORE:
        check_core_inventory(directory, data)
    for task, inputs in data["tasks"].items():
        visible = {name.removesuffix(".class") for name in inputs["classes"]}
        retired = retired_role_types(visible)
        if retired:
            raise ValueError(f"{module} {task} exposes retired role API: {sorted(retired)[:8]}")
        isolated = module == CORE and task in CORE_ISOLATED
        if owners is not None:
            visible.intersection_update(owners)
            if not isolated:
                visible = {cls for cls in visible if not allowed(module, owners[cls])}
        if isolated:
            if task != "compileApiJava":
                visible.difference_update(local_api)
            if not (visible & roles and visible & (public - roles)):
                raise ValueError(f"habitrain-core {task} missing base or role API classes")
        invalid = visible - public
        if invalid:
            found = [f"{owners[c]} {c}" if owners else c for c in sorted(invalid)[:8]]
            raise ValueError(f"{module} {task} exposes implementation classes: {found}")
        if not downstream:
            continue
        if task in ("compileJava", "compileApiJava") and (not visible or not inputs["jars"]):
            raise ValueError(f"{module} missing upstream libraries on {task}")
        if any("legacy-api" in jar or not jar.endswith("-api.jar") for jar in inputs["jars"]):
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
    owners = class_owners(modules, artifacts)
    signatures, roles = {}, set()
    report = {"api_classes": {}, "consumers": {}, "violations": [], "class_owners": owners,
              "api_fingerprints": signatures}
    for module in modules:
        name = module["id"]
        if name not in UPSTREAM:
            continue
        headers = classifier(module, "api")
        if name == "habitrain-core":
            required = {CORE_ROLES + "v3/" + cls for cls in (
                "RoleBehaviorBootstrap", "RoleBindings", "RoleClientBehaviorBootstrap", "client/RoleClientBindings")}
            if required - headers.keys() or retired_role_types(headers):
                raise ValueError("Core role API must expose only V3 and include both bootstrap contracts")
        report["api_classes"][name] = len(headers)
        if name == SRE:
            declarations = declared_roles(ROOT / module["dir"])
            role_headers = classifier(module, "role-api")
            roles = set(role_headers)
            if roles != set(declarations) or roles.intersection(headers):
                raise ValueError("Role API differs from its explicit declarations or shadows the base API")
            report["api_classes"]["role-api"] = len(roles)
            for cls, digest in role_headers.items():
                # Include the declaration so a signature edit is visible even before recompiling.
                headers[cls] = hashlib.sha256("\n".join([digest, *declarations[cls]]).encode()).hexdigest()
        invalid = {cls for cls in headers if owners.get(cls) != name or "mixin" in cls.lower()
                   or "/internal/" in cls or cls.partition("$")[0] in PRIVATE_TYPES}
        if not report["api_classes"][name] or invalid:
            raise ValueError(f"{name} contains invalid API classes: {sorted(invalid)[:8]}")
        signatures.update(headers)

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
        types, methods, used = set(), {}, {}
        public = {cls for cls in signatures if owners[cls] != name}
        for jar in content_jars(artifacts[module["mod_id"]]):
            for file in jar.namelist():
                if not file.endswith(".class"):
                    continue
                referenced, calls = references(constant_pool(jar.read(file)))
                for cls in sorted(retired_role_types(referenced | {file[:-6]})):
                    report["violations"].append(f"{name} {file} contains retired role API {cls}")
                types.update(referenced)
                for cls in sorted((referenced & owners.keys()) - public):
                    src = owners[cls]
                    if src == name:
                        continue
                    used.setdefault(src, set()).add(cls)
                    if not allowed(name, src):
                        report["violations"].append(f"{name} {file} references {src} implementation {cls}")
                for call in sorted(calls):
                    methods.setdefault(call, []).append(file[:-6])
                    report["violations"].append(f"{name} {file} references {call}")
        inputs = {}
        if isolation:
            try:
                inputs = check_inputs(directory, name, public, roles, types & public,
                                      owners=owners, downstream=downstream, local_api=signatures.keys() - public)
            except ValueError as error:
                report["violations"].append(str(error))
        report["consumers"][name] = {
            "compile_headers": legacy, "compile_inputs": inputs,
            "api_references": sorted(types & public),
            "role_api_references": sorted(types & roles) if name != SRE else [],
            "implementation_references": {src: sorted(found) for src, found in used.items()},
            "retired_method_references": methods,
        }
    return report


def impact(before, current, plan):
    """Union old and new consumers so removed classes and migrated call sites are covered."""
    old, new = before["api_fingerprints"], current["api_fingerprints"]
    checked = set(current["consumers"])
    changed = {cls for cls in old.keys() | new.keys() if old.get(cls) != new.get(cls)
               and (current["class_owners"].get(cls) or before["class_owners"][cls]) in checked}
    direct = {name for report in (before, current) for name, data in report["consumers"].items()
              if name in checked and changed.intersection(data["api_references"])}
    affected = direct.copy()
    for mod in plan:  # build_order already placed each provider before all its consumers
        if mod["id"] in checked and affected.intersection(mod["depends_on"]):
            affected.add(mod["id"])
    return {"changed": sorted(changed), "consumers": sorted(direct),
            "recompile": [m["id"] for m in plan if m["id"] in affected],
            "unknown": sorted({m["id"] for m in plan} - checked)}


def verify(modules, artifacts, isolation=False, compare=None):
    report = audit(modules, artifacts, isolation)
    plan = build_order(json.loads((ROOT / "workspace.manifest.json").read_text(encoding="utf-8-sig")))
    report["unknown"] = sorted({m["id"] for m in plan} - report["consumers"].keys())
    report["scope"] = "subset" if report["unknown"] else "full"
    if compare:
        previous = json.loads(Path(compare).read_text(encoding="utf-8"))
        if "api_fingerprints" not in previous:
            raise ValueError("Comparison requires a baseline from the all-module API audit")
        from release_plan import inventory, read_json
        diff = impact(previous, report, plan)
        runtime = inventory(ROOT / "dist", plan, read_json(ROOT / "workspace.presets.json"), report["consumers"])
        affected = set(diff["recompile"])
        provider_ids = {runtime["mods"][name]["id"] for name in affected}
        diff["optional_tests"] = [case for case in runtime["optional_tests"]
                                  if case["consumer"] in affected or case["provider"] in provider_ids]
        diff["presets"] = sorted(runtime["presets"]) if diff["changed"] else []
        output = ROOT / "build/verification/api-impact.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(diff, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(diff, sort_keys=True))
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
    parser.add_argument("--compare", type=Path, help="Previous api-consumers.json for API change impact")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "workspace.manifest.json").read_text(encoding="utf-8-sig"))
    jars = {}
    for path in (ROOT / "dist").glob("*.jar"):
        with ZipFile(path) as z:
            mod_id = json.loads(z.read("fabric.mod.json"))["id"]
            if mod_id in jars:
                raise ValueError(f"Duplicate mod {mod_id}")
            jars[mod_id] = path
    verify(build_order(manifest), jars, args.require_isolation, args.compare)
