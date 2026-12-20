"""Read-only check of the SRE/Core boundary. Use --dist after rebuilding both modules."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

from audit_api_consumers import ROOT, SRE, classifier, constant_pool, declared_roles, packaged_classes, references
from check_mixin_ratchet import JAVA_TRIVIA, extract_mixin_targets
from verify_workspace import ROLE_RESOURCE, check_artifact, declarations

CORE = "habitrain-core"
DISCONNECT_OWNER = {
    SRE: "io/wifi/starrailexpress/game/ServerDisconnect",
    CORE: "com/habitrain/core/internal/ServerDisconnect",
}
BASELINE = Path(__file__).with_name("l1_l2_baseline.json")
SRE_PACKAGES = ("io.wifi.", "org.agmas.", "pro.fazeclan.river.stupid_express.", "net.exmo.")
CORE_PACKAGE = "com.habitrain.core."
ENTRYPOINTS = ("sre:role_bootstrap", "sre:role_client_bootstrap")
RETIRED = {"habitrain:role_extensions", "habitrain:role_client_extensions"}
# Both are static entry points with no inherited game methods. Avoid inferring
# method resolution for arbitrary Java classes from a constant pool alone.
HOSTS = {"io/wifi/starrailexpress/api/registry/RolePacks", "io/wifi/starrailexpress/client/RoleClientAssets"}
RELATION_FIELDS = ("occupationRoles", "occupationedRoles", "opposingRoles", "relatedRoles")
WRITES = re.compile(
    r"\b(?:(?:getRoles|roleView)\s*\(\s*\)|TMMRoles\s*\.\s*(?:ROLES|COMPONENT_KEYS|SPARSE_SLOT_KEYS|CACHE\s*\.\s*MAFIA_ROLES)"
    r"|" + "|".join(RELATION_FIELDS) + r")"
    r"\s*\.\s*(?:add|addAll|clear|put|putAll|putIfAbsent|remove|removeIf|removeAll|retainAll|set|replace|replaceAll|"
    r"compute|computeIfAbsent|computeIfPresent|merge)\s*\("
)


def read_json(path):
    return json.loads(path.read_bytes())


def role_inventory(resources):
    """Count base definitions separately from optional pack overrides."""
    roles, assets = {}, set()
    for file in sorted(resources.glob("**/sre_roles/**/*.json")):
        name = file.relative_to(resources).as_posix()
        match = ROLE_RESOURCE.fullmatch(name)
        if not match:
            raise ValueError(f"Invalid role resource path: {name}")
        kind, namespace, path = match.groups()
        key = f"{namespace}:{path}"
        data = read_json(file)
        if not isinstance(data, dict):
            raise ValueError(f"Expected JSON object: {name}")
        if name.startswith("resourcepacks/"):
            continue
        if kind == "assets":
            assets.add(key)
        elif data.get("load_mode", "replace") == "replace":
            roles[key] = {
                "faction": data["faction"],
                "skills": [item["handler"] for item in data.get("skills", [])],
                "shop": len(data.get("components", {}).get("starrailexpress:shop_catalog", {}).get("entries", [])),
            }
    if not roles or roles.keys() - assets:
        raise ValueError(f"{resources}: empty catalog or missing assets {sorted(roles.keys() - assets)}")
    return roles


def source_edges(module, filename, source, errors):
    """Lexical indicators only. Ignore comments and quoted code, retain exact mod ID literals."""
    literals = []

    def strip(match):
        value = match[0]
        if value.startswith('"'):
            literals.append(value[1:-1])
        return " "

    code = JAVA_TRIVIA.sub(strip, source)
    if filename != DISCONNECT_OWNER[module] + ".java" and re.search(
            r"\bServerPlayConnectionEvents\s*\.\s*DISCONNECT\b", code):
        errors.append(f"{filename}: use ServerDisconnect for server-thread cleanup")
    if module == SRE:
        if re.search(r"\bcom\s*\.\s*habitrain\s*\.\s*core\s*\.", code) or any(
                value.replace("/", ".").startswith(CORE_PACKAGE) for value in literals):
            errors.append(f"{filename}: SRE references Core")
        for mod_id in literals:
            if mod_id in ("habitrain_core", "vanilla_override"):
                yield f"id {mod_id} {filename}"
    else:
        for match in WRITES.finditer(code):
            yield f"write {filename} {''.join(match[0].split())[:-1]}"
        for value in literals:
            if value.startswith(SRE_PACKAGES) and re.fullmatch(r"[\w.$]+", value):
                yield f"class-name {filename} {value}"


def check_sources(module, errors, indicators):
    name = module["id"]
    directory = ROOT / module["dir"]
    resources = directory / "src/main/resources"
    meta = read_json(resources / "fabric.mod.json")
    props = dict(re.findall(r"(?m)^([\w.]+)\s*=\s*(\S+)", (directory / "gradle.properties").read_text("utf-8")))
    if meta["id"] != module["mod_id"] or props["mod_version"] != module["version"]:
        errors.append(f"{name}: manifest / Gradle / Fabric identity mismatch")
    providers = meta["entrypoints"]
    if RETIRED.intersection(providers) or not all(providers.get(key) for key in ENTRYPOINTS):
        errors.append(f"{name}: missing v3 or retired role entrypoint")
    files = {}
    for scope in ("api", "main"):
        base = directory / "src" / scope / "java"
        java = sorted(base.rglob("*.java"))
        if not java:
            raise ValueError(f"No Java sources: {base}")
        files[scope] = len(java)
        for file in java:
            indicators.update(source_edges(name, file.relative_to(base).as_posix(), file.read_text("utf-8"), errors))
    mixins = declarations(lambda path: (resources / path).read_bytes())
    for _, _, _, cls in mixins:
        source = directory / "src/main/java" / (cls.replace(".", "/") + ".java")
        for target in extract_mixin_targets(source.read_text("utf-8")):
            if target.startswith(CORE_PACKAGE if name == SRE else SRE_PACKAGES):
                errors.append(f"Cross-layer Mixin: {cls} -> {target}")
    roles = role_inventory(resources)
    if name == CORE:
        api = (directory / "src/api/java/com/habitrain/core/api/CoreApi.java").read_text("utf-8")
        for field, key in (("API_VERSION", "api_version"), ("ROLE_API_VERSION", "role_api")):
            match = re.search(r'\b' + field + r'\s*=\s*"([^"]+)"', api)
            if not match or match[1] != meta["custom"]["habitrain_core:" + key]:
                errors.append(f"{name}: {field} differs from fabric.mod.json")
    return {
        "version": props["mod_version"], "files": files, "mixins": dict(Counter(row[2] for row in mixins)),
        "roles": roles, "namespaces": dict(Counter(k.split(":")[0] for k in roles)),
    }, meta, props


def check_direction(modules, meta, props, errors):
    for name, layer, deps in [(SRE, 1, []), (CORE, 2, [SRE])]:
        mod = modules[name]
        if mod["layer"] != layer or mod["depends_on"] != deps or mod["status"] != "active":
            errors.append(f"{name}: unexpected manifest layer, status or dependencies")
    core_ids = {meta[CORE]["id"], *meta[CORE].get("provides", [])}
    if core_ids.intersection(meta[SRE]["depends"]) or meta[SRE]["id"] not in meta[CORE]["depends"]:
        errors.append("Fabric requires Core -> SRE only")
    if props[CORE]["sre_version"] != modules[SRE]["version"]:
        errors.append("Core sre_version differs from SRE version")


def edges_for_class(module, source, targets, exports, errors):
    """Class references, not member visibility. Keep nested targets, group callers by outer class."""
    caller = source.partition("$")[0].replace("/", ".")
    if module == CORE:
        bucket = "api" if source in exports["core"] else "main"
        for target in targets:
            dotted = target.replace("/", ".")
            if not dotted.startswith(SRE_PACKAGES):
                continue
            kind = "api" if target in exports["api"] else "role-api" if target in exports["role-api"] else "impl"
            yield bucket, kind, caller, dotted
    else:
        for target in targets:
            if target.startswith("com/habitrain/core/"):
                errors.append(f"SRE -> Core: {caller} -> {target}")


def api_types(directory):
    """Use the declared package, which can change before the source directory is renamed."""
    names = set()
    for file in (directory / "src/api/java").rglob("*.java"):
        if file.stem in {"package-info", "module-info"}:
            continue
        match = re.search(r"(?m)^\s*package\s+([\w.]+)\s*;", JAVA_TRIVIA.sub(" ", file.read_text("utf-8")))
        if not match:
            raise ValueError(f"Missing package in {file}")
        names.add(match[1].replace(".", "/") + "/" + file.stem)
    return names


def host_calls(pool):
    for item in pool:
        if isinstance(item, tuple) and item[0] == 10:
            owner = pool[pool[item[1]][1]]
            if owner in HOSTS:
                _, method, desc = pool[item[2]]
                yield owner, pool[method] + pool[desc]


def raw_disconnect(pool):
    """Include fully qualified and static imports, plus aliases of the Fabric event."""
    for item in pool:
        if isinstance(item, tuple) and item[0] == 9:
            owner = pool[pool[item[1]][1]]
            _, name, _ = pool[item[2]]
            if owner == "net/fabricmc/fabric/api/networking/v1/ServerPlayConnectionEvents" and pool[name] == "DISCONNECT":
                return True
    return False


def direct_relation_fields(pool):
    """Catch a mutable collection even when the caller writes through a local alias."""
    for item in pool:
        if isinstance(item, tuple) and item[0] == 9:
            owner = pool[pool[item[1]][1]]
            _, name, _ = pool[item[2]]
            if owner.startswith("io/wifi/starrailexpress/api/") and pool[name] in RELATION_FIELDS:
                yield f"{owner}.{pool[name]}"


def host_methods(jar, owner):
    result = subprocess.run(
        ["javap", "-J-Duser.language=en", "-public", "-s", "-classpath", str(jar), owner.replace("/", ".")],
        capture_output=True, text=True, errors="replace", timeout=30,
    )
    if result.returncode:
        raise ValueError(f"javap failed for {owner}: {result.stderr.strip()}")
    return {method + desc for method, desc in re.findall(
        r"public static [^\n(]+ ([\w$]+)\([^\n]*\n\s*descriptor: (\S+)", result.stdout)}


def compile_map_probe(jars, source):
    """Only the published headers may satisfy the consumer's Java signatures."""
    for jar in jars:
        if not jar.is_file():
            raise ValueError(f"Missing classifier: {jar}")
    with tempfile.TemporaryDirectory() as output:
        result = subprocess.run(
            ["javac", "--release", "21", "-proc:none", "-sourcepath", output, "-d", output,
             "-classpath", os.pathsep.join(map(str, jars)), str(source)],
            capture_output=True, text=True, errors="replace", timeout=60)
        if result.returncode or not (Path(output) / "example/MinimalRoleMapProbe.class").is_file():
            raise ValueError(f"API-only map probe failed: {result.stderr.strip()}")


def binary_report(modules, errors, *, built_only, strict):
    jars, digests, headers = {}, {}, []
    for name, mod in modules.items():
        _, artifact, version = mod["maven"].split(":")
        if version != mod["version"] or not re.fullmatch(r"[\w.-]+", artifact + version):
            raise ValueError(f"Unexpected Maven coordinate: {mod['maven']}")
        directory = ROOT / mod["dir"]
        built = directory / "build/libs" / f"{artifact}-{version}.jar"
        headers.append(built.with_name(built.stem + "-api.jar"))
        if name == SRE:
            headers.append(built.with_name(built.stem + "-role-api.jar"))
        jar = built if built_only else ROOT / "dist" / built.name
        digest = hashlib.sha256(jar.read_bytes()).hexdigest()
        if not built_only and digest != hashlib.sha256(built.read_bytes()).hexdigest():
            errors.append(f"{jar.name}: dist differs from build/libs. Recheck after rebuild.")
        with ZipFile(jar) as archive:
            meta = json.loads(archive.read("fabric.mod.json"))
            if (meta["id"], meta["version"]) != (mod["mod_id"], version):
                raise ValueError(f"Wrong identity: {jar.name}")
        check_artifact(directory / "src/main/resources", jar)
        jars[name], digests[name] = jar, digest

    exports = {"api": set(classifier(modules[SRE], "api")), "role-api": set(classifier(modules[SRE], "role-api")),
               "core": set(classifier(modules[CORE], "api"))}
    if exports["role-api"] != declared_roles(ROOT / modules[SRE]["dir"]).keys():
        raise ValueError("SRE :role-api differs from src/roleApi")
    classes = {name: packaged_classes(jar) for name, jar in jars.items()}
    if not all(exports.values()) or exports["api"] & exports["role-api"] or classes[SRE] & classes[CORE]:
        raise ValueError("Empty or overlapping classifiers or duplicate game classes")
    for name, declared in ((SRE, exports["api"] | exports["role-api"]), (CORE, exports["core"])):
        missing = declared - classes[name]
        if missing:
            errors.append(f"{jars[name].name}: {len(missing)} API types missing, e.g. {sorted(missing)[:2]}")
    for name, key in ((SRE, "api"), (CORE, "core")):
        src = api_types(ROOT / modules[name]["dir"])
        built = {cls for cls in exports[key] if "$" not in cls}
        if src != built:
            errors.append(f"{name} :api differs from sources: missing {len(src - built)}, "
                          f"extra {len(built - src)}. Examples: {sorted(src ^ built)[:3]}")

    matrix = defaultdict(lambda: defaultdict(set))
    calls = defaultdict(set)
    for name, jar in jars.items():
        with ZipFile(jar) as archive:
            for source in sorted(classes[name]):
                pool = constant_pool(archive.read(source + ".class"))
                targets, _ = references(pool)
                if source != DISCONNECT_OWNER[name] and raw_disconnect(pool):
                    errors.append(f"{source} bypasses ServerDisconnect. Use the server-thread wrapper.")
                if name == CORE:
                    for field in direct_relation_fields(pool):
                        errors.append(f"{source} accesses native relation storage {field}. Use RoleRelations.")
                    for owner, call in host_calls(pool):
                        calls[owner].add(call)
                for bucket, kind, caller, target in edges_for_class(name, source, targets, exports, errors):
                    matrix[f"{bucket}/{kind}"][target].add(caller)
    for owner, required in calls.items():
        for missing in sorted(required - host_methods(jars[SRE], owner)):
            errors.append(f"Core calls missing SRE host method: {owner}.{missing}")
    report = {
        "location": "build/libs" if built_only else "dist",
        "sha256": digests, "exports": {key: len(values) for key, values in exports.items()},
        "host_calls": {key: sorted(values) for key, values in calls.items()},
        "references": {key: {k: sorted(v) for k, v in rows.items()} for key, rows in matrix.items()},
    }
    if strict and not errors:
        probe = ROOT / modules[CORE]["dir"] / "src/roleExample/java/example/MinimalRoleMapProbe.java"
        compile_map_probe(headers, probe)
        report["map_probe"] = "passed"
    return report


def compare(current, baseline, errors, strict):
    for section, rows in current.items():
        if section == "source":
            for key, count in sorted(rows.items()):
                if count > baseline[section].get(key, 0):
                    errors.append(f"New source boundary: {key} ({count} occurrences)")
        else:
            for target, callers in rows.items():
                allowed = set() if strict and section == "api/impl" else set(baseline[section].get(target, []))
                for caller in sorted(set(callers) - allowed):
                    errors.append(f"{section}: {caller} -> {target}")


def audit(dist, strict, *, built_only=False):
    modules = {}
    for item in read_json(ROOT / "workspace.manifest.json")["mods"]:
        if item["id"] in (SRE, CORE):
            if item["dir"] != "mods/" + item["id"] or item["id"] in modules:
                raise ValueError("Unexpected module path or duplicate ID")
            modules[item["id"]] = item
    errors, indicators, modules_report, meta, props = [], Counter(), {}, {}, {}
    for name in (SRE, CORE):
        modules_report[name], meta[name], props[name] = check_sources(modules[name], errors, indicators)
    check_direction(modules, meta, props, errors)
    duplicate = modules_report[SRE]["roles"].keys() & modules_report[CORE]["roles"].keys()
    if duplicate:
        errors.append(f"Duplicate base roles: {sorted(duplicate)}")
    current = {"source": dict(indicators)}
    result = {"modules": modules_report, "errors": errors, "observed": current}
    if dist or strict or built_only:
        binary = result["binary"] = binary_report(modules, errors, built_only=built_only, strict=strict)
        if errors:
            # A mismatched classifier would misclassify its API references as
            # implementation code. Don't compare or suggest a new baseline.
            binary.pop("references")
            return result
        for section in ("api/impl", "main/impl"):
            current[section] = binary["references"].get(section, {})
    compare(current, read_json(BASELINE), errors, strict)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dist", action="store_true", help="check dist against build/libs and scan bytecode")
    mode.add_argument("--built", action="store_true", help="inspect build/libs only, without validating dist")
    parser.add_argument("--strict-api", action="store_true",
                        help="reject all Core API gaps and compile the map probe using only API jars (default --dist)")
    parser.add_argument("--json", action="store_true", help="emit inventory and caller lists")
    args = parser.parse_args()
    try:
        result = audit(args.dist, args.strict_api, built_only=args.built)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.TimeoutExpired) as exc:
        result = {"errors": [str(exc)]}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        for name, item in result.get("modules", {}).items():
            print(f"{name} {item['version']}: {len(item['roles'])} base roles, "
                  f"{sum(item['mixins'].values())} mixins, Java files {item['files']}")
        if "references" in result.get("binary", {}):
            print("Bytecode from", result["binary"]["location"])
            if "map_probe" in result["binary"]:
                print("API-only map probe passed (javac --release 21)")
            for key, rows in sorted(result["binary"]["references"].items()):
                print(f"Core/SRE {key}: {len(rows)} target types, {len(set().union(*rows.values()))} outer callers")
            for target, callers in result["observed"]["api/impl"].items():
                print(f"API GAP: {target} ({len(callers)} callers)")
        elif not result["errors"]:
            print("Source only. Run --dist to check binary dependencies and API gaps.")
        for error in result["errors"]:
            print("ERROR:", error, file=sys.stderr)
        print("FAIL" if result["errors"] else "PASS (no new boundary violations)")
    return int(bool(result["errors"]))


if __name__ == "__main__":
    sys.exit(main())
