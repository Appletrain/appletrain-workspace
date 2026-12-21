"""Check the complete checkout and match each release JAR to its production declarations."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from build_order import build_order
from release_plan import inventory as release_inventory, read_json, require_full
from audit_api_consumers import verify as verify_consumers
from role_boundaries import verify as verify_role_boundaries


def declarations(read):
    meta = json.loads(read("fabric.mod.json"))
    result = []
    for entry in meta.get("mixins", []):
        name = entry if isinstance(entry, str) else entry["config"]
        environment = "*" if isinstance(entry, str) else entry.get("environment", "*")
        if ".." in name or "/" in name or "\\" in name or ":" in name:
            raise ValueError(f"Unexpected config path: {name}")
        cfg = json.loads(read(name))
        for side in ("mixins", "server", "client"):
            for cls in cfg.get(side, []):
                result.append((name, environment, side, cfg["package"] + "." + cls))
    return result


ROLE_RESOURCE = re.compile(r"(?:resourcepacks/[^/]+/)?(data|assets)/([a-z0-9_.-]+)/sre_roles/([a-z0-9_./-]+)\.json")
CLIENT_ADAPTER = b"io/wifi/starrailexpress/api/registry/RoleClientBootstrap$Initializer"


def check_role_resources(resources, archive):
    """A stale release jar can pass the mixin and version checks after a data-only change."""
    def provider_name(provider):
        return provider if isinstance(provider, str) else provider["value"]

    def entrypoints(metadata):
        custom = metadata.get("custom", {})
        if "habitrain_core:role_api" in custom and custom["habitrain_core:role_api"] != "3.0":
            raise ValueError(f"{archive.filename}: obsolete role API version")
        entries = metadata.get("entrypoints", {})
        clients = [provider_name(p) for p in entries.get("client", [])]
        roles = [provider_name(p) for p in entries.get("sre:role_client_bootstrap", [])]
        for name in set(roles + clients):
            path = name.replace(".", "/") + ".class"
            if path not in archive.namelist() or CLIENT_ADAPTER not in archive.read(path):
                continue
            # The adapter invokes onInitializeClient itself. A Fabric registration would run it twice.
            if name in clients or roles.count(name) != 1:
                raise ValueError(f"{archive.filename}: client initializer {name} needs exactly one sre:role_client_bootstrap")
        for key in entries:
            if key.startswith(("habitrain:role", "habitrain_core:role", "sre:role")) and key not in {
                    "sre:role_bootstrap", "sre:role_client_bootstrap"}:
                raise ValueError(f"{archive.filename}: obsolete role entrypoint {key}")
        return entries

    source = entrypoints(json.loads((resources / "fabric.mod.json").read_bytes()))
    shipped = entrypoints(json.loads(archive.read("fabric.mod.json")))
    for key in ("sre:role_bootstrap", "sre:role_client_bootstrap"):
        if source.get(key) != shipped.get(key):
            raise ValueError(f"{archive.filename}: {key} differs from sources")
        for provider in shipped.get(key, []):
            name = provider_name(provider)
            if name.split("::", 1)[0].replace(".", "/") + ".class" not in archive.namelist():
                raise ValueError(f"{archive.filename}: missing role provider {name}")
    expected = {p.relative_to(resources).as_posix() for p in resources.glob("**/sre_roles/**/*.json")}
    files = {name for name in archive.namelist() if "/sre_roles/" in name and name.endswith(".json")}
    if expected != files:
        raise ValueError(f"{archive.filename}: role resources differ: {sorted(expected ^ files)}")
    definitions, assets = set(), set()
    for path in sorted(files):
        match = ROLE_RESOURCE.fullmatch(path)
        if not match:
            raise ValueError(f"Invalid role resource path {path}")
        kind, namespace, role = match.groups()
        data = json.loads(archive.read(path))
        if data != json.loads((resources / path).read_bytes()):
            raise ValueError(f"{archive.filename}: stale role resource {path}")
        if kind == "assets":
            assets.add((namespace, role))
        elif data.get("load_mode", "replace") == "replace":
            definitions.add((namespace, role))
    if definitions and not shipped.get("sre:role_bootstrap"):
        raise ValueError(f"{archive.filename}: missing sre:role_bootstrap")
    if definitions - assets:
        raise ValueError(f"{archive.filename}: missing role assets {sorted(definitions - assets)}")
    return [f"{namespace}:{role}" for namespace, role in sorted(definitions)]


def check_artifact(resources, jar, inventory=None, roles=None):
    expected = declarations(lambda name: (resources / name).read_bytes())
    with ZipFile(jar) as z:
        actual = declarations(z.read)
        if actual != expected:
            raise ValueError(f"{jar.name}: production mixin declarations differ from sources")
        ids = check_role_resources(resources, z)
        if roles is not None:
            roles.extend(ids)
        files = set(z.namelist())
        for config, environment, side, cls in actual:
            if cls.replace(".", "/") + ".class" not in files:
                raise ValueError(f"{jar.name}: missing {cls}")
            if inventory is not None:
                inventory.append({"config": config, "environment": environment, "side": side, "class": cls})
    return len(actual)


def main():
    root = Path(__file__).resolve().parents[1]
    for cmd in [
        ["verify-dist.py", "--strict-drift"],
        ["check-upgrade-hotspots.py", "--all", "--strict"],
        ["check_mixin_ratchet.py", "--workspace", ".", "--strict"],
        ["check_rollback_hygiene.py", "--workspace", "."],
        ["check_l1_l2.py", "--dist", "--strict-api"],
    ]:
        subprocess.run([sys.executable, "-B", "scripts/" + cmd[0], *cmd[1:]], cwd=root, check=True)
    modules = build_order(json.loads((root / "workspace.manifest.json").read_text(encoding="utf-8-sig")))
    dist = root / "dist"
    plan = release_inventory(dist, modules, read_json(root / "workspace.presets.json"))
    require_full(plan, local=True)
    jars = {}
    for path in sorted(dist.glob("*.jar")):
        with ZipFile(path) as z:
            mod_id = json.loads(z.read("fabric.mod.json"))["id"]
        if mod_id in jars:
            raise ValueError(f"Duplicate mod {mod_id}")
        jars[mod_id] = path
    if set(jars) != {m["mod_id"] for m in modules}:
        raise ValueError("Release directory does not match the build plan")
    total = 0
    sums = []
    inventory = {}
    role_packs = {}
    for m in modules:
        jar = jars[m["mod_id"]]
        inventory[m["id"]] = []
        roles = []
        total += check_artifact(root / m["dir"] / "src/main/resources", jar, inventory[m["id"]], roles)
        if roles:
            role_packs[m["id"]] = roles
        sums.append(hashlib.sha256(jar.read_bytes()).hexdigest() + "  dist/" + jar.name)
    verify_role_boundaries(modules, jars)
    verify_consumers(modules, jars, isolation=True)
    output = root / "build/verification"
    output.mkdir(parents=True, exist_ok=True)
    (output / "release-plan.json").write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (output / "mixin-inventory.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    (output / "role-inventory.json").write_text(json.dumps(role_packs, indent=2) + "\n", encoding="utf-8")
    (output / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="ascii")
    print(f"[PASS] {len(modules)} artifacts, {total} declarations. See build/verification/SHA256SUMS")


if __name__ == "__main__":
    main()
