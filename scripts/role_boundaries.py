"""Audit built role extensions and the direction of SRE's built-in content dependencies."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile

from audit_api_consumers import (CORE, ROOT, SRE, constant_pool, constant_pool_end,
                                 content_jars, references)
from build_order import build_order

POLICY = Path(__file__).with_name("role_edges.json")
ENGINE = "io/wifi/starrailexpress/"
RESTRICTED = tuple(ENGINE + name + "/" for name in ("game", "api", "cca"))
CONTENT = ("org/agmas/noellesroles/", "org/agmas/harpymodloader/",
           "pro/fazeclan/river/stupid_express/", "net/exmo/", ENGINE + "content/")
UPSTREAM = CONTENT + ("io/wifi/", "com/habitrain/core/")
ROLE_FILE = re.compile(r"(?:resourcepacks/[^/]+/)?data/([^/]+)/sre_roles/(.+)\.json")
RESOURCE_ID = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+")
ROLE_FIELD = re.compile(r"(?:^|/)[^/]*Roles(?:\$[^/]+)?$")
REFLECTION = {
    "java/lang/Class": ("forName", "getDeclared", "getField", "getMethod", "getConstructor", "newInstance"),
    "java/lang/ClassLoader": ("loadClass", "defineClass"),
    "java/lang/invoke/MethodHandles": ("privateLookupIn",),
    "java/lang/invoke/MethodHandles$Lookup": ("find", "unreflect", "define"),
}


def class_name(pool, index):
    return pool[pool[index][1]]


@dataclass
class Definition:
    parents: list[str]
    declared: set[str]
    visible: set[str]

    @classmethod
    def read(cls, data):
        """JVMS 4.1, 4.5 and 4.6. Compare JVM signatures in the same remapped namespace."""
        pool, cursor = constant_pool_end(data)
        _, this, parent, count = struct.unpack_from(">4H", data, cursor)
        cursor += 8
        parents = [class_name(pool, parent)] if parent else []
        parents.extend(class_name(pool, i) for i in struct.unpack_from(f">{count}H", data, cursor))
        cursor += count * 2
        declared, visible = set(), set()
        for _ in ("fields", "methods"):
            count, = struct.unpack_from(">H", data, cursor)
            cursor += 2
            for _ in range(count):
                access, name, descriptor, attributes = struct.unpack_from(">4H", data, cursor)
                cursor += 8
                signature = pool[name] + ":" + pool[descriptor]
                declared.add(signature)
                if access & 0x0005:  # ACC_PUBLIC or ACC_PROTECTED
                    visible.add(signature)
                for _ in range(attributes):
                    length, = struct.unpack_from(">I", data, cursor + 2)
                    cursor += 6 + length
        return class_name(pool, this), cls(parents, declared, visible)


def definitions(jars):
    result = {}
    for path in jars:
        with ZipFile(path) as archive:
            classes = [name for name in archive.namelist() if name.endswith(".class")]
            if not classes:
                raise ValueError(f"Missing classes in {path.name}")
            for name in classes:
                key, definition = Definition.read(archive.read(name))
                if key in result or key + ".class" != name:
                    raise ValueError(f"Duplicate or misplaced class {key} in {path.name}")
                result[key] = definition
    return result


def declares(classes, owner, member, *, public=False):
    # javac can encode a reference with its subclass as owner. Constructors are never inherited.
    seen, pending = set(), [owner]
    while pending:
        key = pending.pop()
        if key in seen or key not in classes:
            continue
        seen.add(key)
        item = classes[key]
        if member in (item.visible if public else item.declared):
            return True
        if not member.startswith("<init>:"):
            pending.extend(item.parents)
    return False


def member_references(pool):
    # A method handle points to a Fieldref, Methodref or InterfaceMethodref in this same pool.
    for item in pool:
        if isinstance(item, tuple) and item[0] in (9, 10, 11):
            _, name, desc = pool[item[2]]
            yield class_name(pool, item[1]), pool[name], pool[desc], item[0] == 9


def is_spi(target):
    return target.startswith("com/habitrain/core/api/spi/") or target.partition("$")[0].endswith("Spi")


def inspect(source, pool, *, upstream, headers, engine=False, downstream=False, roles=()):
    """Return exact restricted edges, manual review findings and forbidden consumer references."""
    edges, review, errors = set(), set(), set()
    restricted = engine and source.startswith(RESTRICTED)
    types, _ = references(pool)
    for target in types:
        if restricted and target.startswith(CONTENT):
            edges.add(f"{source} -> {target}")
        if downstream and (target in upstream or target.startswith(UPSTREAM)):
            if target not in headers:
                errors.add(f"{source} -> implementation {target}")
            elif is_spi(target):
                edges.add(f"{source} -> SPI {target}")
    for owner, name, desc, field in member_references(pool):
        member = name + ":" + desc
        link = f"{source} -> {owner}#{member}"
        if restricted and owner.startswith(CONTENT):
            edges.add(link)
        if restricted and field and ROLE_FIELD.search(owner):
            review.add("role-field " + link)
        if downstream and owner in headers and is_spi(owner):
            edges.add(f"{source} -> SPI {owner}#{member}")
        if (downstream and owner in headers and not declares(headers, owner, member, public=True)
                and declares(upstream, owner, member)):
            errors.add(f"{source} -> implementation member {owner}#{member}")
        if owner.startswith("java/lang/reflect/") or name.startswith(REFLECTION.get(owner, ())):
            review.add("reflection " + link)
    for item in pool:
        if not isinstance(item, tuple) or item[0] != 8:
            continue
        value = pool[item[1]]
        if value.replace(".", "/").startswith(UPSTREAM) or value.replace(".", "/") in upstream:
            review.add(f"class-name {source} -> {value}")
        if restricted and (value in roles or RESOURCE_ID.fullmatch(value)):
            kind = "role-id" if value in roles else "resource-id"
            review.add(f"{kind} {source} -> {value}")
    return edges, review, errors


def compare(edges, policy, today):
    """An allowance belongs to one exact edge. Removing another edge never grants credit."""
    if policy.get("format") != 1 or not isinstance(policy.get("groups"), list):
        raise ValueError("Invalid role edge policy")
    allowed, errors = set(), set()
    for group in policy["groups"]:
        for key in ("kind", "owner", "expires", "alternative", "removal_test"):
            if not isinstance(group.get(key), str) or not group[key].strip():
                raise ValueError(f"Role edge group missing {key}")
        if group["kind"] not in ("bootstrap", "compatibility", "gameplay", "spi"):
            raise ValueError(f"Unknown role edge kind {group['kind']}")
        expires = date.fromisoformat(group["expires"])
        if not isinstance(group.get("edges"), list) or not group["edges"]:
            raise ValueError(f"Missing explicit edges in {group['kind']}")
        for edge in group["edges"]:
            if not isinstance(edge, str) or edge.count(" -> ") != 1 or edge in allowed or "*" in edge:
                raise ValueError(f"Invalid or duplicate role edge {edge}")
            allowed.add(edge)
            if expires <= today:
                errors.add(f"Expired {group['expires']} ({group['owner']}): {edge}")
    errors.update("New restricted dependency: " + edge for edge in edges - allowed)
    return errors, allowed - edges


def scan(artifacts, headers, policy, *, probes=(), today=None):
    if not {SRE, CORE} <= artifacts.keys() or len(headers) != 3:
        raise ValueError("Expected two upstream mods and three released API classifiers")
    upstream = definitions([artifacts[SRE], artifacts[CORE]])
    public = definitions(headers)
    if missing := set(public) - upstream.keys():
        raise ValueError(f"API classes missing from runtime: {sorted(missing)[:5]}")
    roles = set()
    for path in artifacts.values():
        with ZipFile(path) as archive:
            for entry in archive.namelist():
                if match := ROLE_FILE.fullmatch(entry):
                    roles.update((match[2], f"{match[1]}:{match[2]}"))
    edges, review, errors = set(), {}, set()
    for module, path in artifacts.items():
        findings = set()
        probe = module in probes
        for archive in content_jars(path):
            if probe and not any(n.endswith(".class") for n in archive.namelist()):
                errors.add(f"{module}: probe contains no classes")
            if "fabric.mod.json" in archive.namelist():
                metadata = json.loads(archive.read("fabric.mod.json"))
                for key in ("entrypoints", "mixins", "accessWidener", "jars"):
                    if metadata.get(key):
                        findings.add(f"{key} " + json.dumps(metadata[key], sort_keys=True))
                    if probe and key != "entrypoints" and metadata.get(key):
                        errors.add(f"{module}: disallowed probe {key}")
            for name in archive.namelist():
                if probe and name.endswith((".jar", ".accesswidener", ".mixins.json")):
                    errors.add(f"{module}: disallowed probe artifact {name}")
                if not name.endswith(".class"):
                    continue
                data = archive.read(name)
                source = name[:-6]
                if probe:
                    binary_name, _ = Definition.read(data)
                    if binary_name != source or source in upstream or source.startswith(UPSTREAM):
                        errors.add(f"{module}: shadowed or misplaced class {source}")
                found, manual, invalid = inspect(source, constant_pool(data), engine=module == SRE,
                                                 downstream=module not in (SRE, CORE), upstream=upstream,
                                                 headers=public, roles=roles)
                if probe:
                    invalid.update(found)  # no grandfathered SPI access for challenges
                else:
                    edges.update(found)
                findings.update(manual)
                errors.update(f"{module}: {error}" for error in invalid)
        review[module] = sorted(findings)
    as_of = today or datetime.now(timezone.utc).date()
    rejected, unused = compare(edges, policy, as_of)
    errors.update(rejected)
    return {
        "checked_utc": as_of.isoformat(),
        "policy_sha256": hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest(),
        "probes": sorted(probes),
        "artifacts": {key: hashlib.sha256(path.read_bytes()).hexdigest() for key, path in artifacts.items()},
        "headers": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in headers},
        "edges": sorted(edges), "unused": sorted(unused), "review": review, "violations": sorted(errors),
    }


def workspace_headers(root, modules):
    paths = []
    for module in modules:
        if module["id"] not in (CORE, SRE):
            continue
        folder = root / module["dir"] / "build/libs"
        for kind in (("api", "role-api") if module["id"] == SRE else ("api",)):
            matches = list(folder.glob(f"*-{module['version']}-{kind}.jar"))
            if len(matches) != 1:
                raise ValueError(f"Missing or ambiguous {module['id']} {kind} classifier")
            paths.extend(matches)
    return paths


def verify(modules, jars, *, root=ROOT, frozen=None, probes=(), report=None):
    if frozen:
        artifacts = {SRE: frozen / "sre.jar", CORE: frozen / "core.jar"}
        headers = [frozen / name for name in ("sre-api.jar", "sre-role-api.jar", "core-api.jar")]
    else:
        artifacts = {mod["id"]: jars[mod["mod_id"]] for mod in modules}
        headers = workspace_headers(root, modules)
    with ZipFile(artifacts[SRE]) as sre, ZipFile(artifacts[CORE]) as core:
        reserved = {json.loads(archive.read("fabric.mod.json"))["id"] for archive in (sre, core)}
    challenges = set()
    for path in probes:
        with ZipFile(path) as jar:
            module = json.loads(jar.read("fabric.mod.json"))["id"]
        if module in artifacts or module in reserved:
            raise ValueError(f"Duplicate probe {module}")
        artifacts[module] = path
        challenges.add(module)
    results = scan(artifacts, headers, json.loads(POLICY.read_text("utf-8")), probes=challenges)
    report = report or root / "build/verification/role-boundaries.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(results, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    count = sum(len(records) for records in results["review"].values())
    print(f"Role boundaries: {len(artifacts)} artifacts, {len(results['edges'])} restricted edges, "
          f"{len(results['unused'])} absent allowances, {count} items for manual review in {report.name}")
    if results["violations"]:
        raise ValueError("\n".join(results["violations"][:25]))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--frozen", type=Path, help="Directory of the five V5 upstream JARs")
    parser.add_argument("--probe", type=Path, action="append", default=[])
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    modules, jars = [], {}
    if not args.frozen:
        modules = build_order(json.loads((args.root / "workspace.manifest.json").read_text("utf-8-sig")))
        for path in (args.root / "dist").glob("*.jar"):
            with ZipFile(path) as jar:
                key = json.loads(jar.read("fabric.mod.json"))["id"]
            if key in jars:
                raise ValueError(f"Duplicate mod {key}")
            jars[key] = path
        if set(jars) != {m["mod_id"] for m in modules}:
            raise ValueError("Built JARs do not match the workspace manifest")
    verify(modules, jars, root=args.root, frozen=args.frozen, probes=args.probe, report=args.report)
