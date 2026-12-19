"""Check the complete checkout and match each release JAR to its production declarations."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from build_order import build_order
from release_plan import inventory as release_inventory, read_json, require_full
from audit_api_consumers import verify as verify_consumers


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


def check_artifact(resources, jar, inventory=None):
    expected = declarations(lambda name: (resources / name).read_bytes())
    with ZipFile(jar) as z:
        actual = declarations(z.read)
        if actual != expected:
            raise ValueError(f"{jar.name}: production mixin declarations differ from sources")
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
    ]:
        subprocess.run([sys.executable, "-B", "scripts/" + cmd[0], *cmd[1:]], cwd=root, check=True)
    modules = build_order(json.loads((root / "workspace.manifest.json").read_text(encoding="utf-8-sig")))
    dist = root / "dist"
    plan = release_inventory(dist, modules, read_json(root / "workspace.presets.json"))
    require_full(plan)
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
    for m in modules:
        jar = jars[m["mod_id"]]
        inventory[m["id"]] = []
        total += check_artifact(root / m["dir"] / "src/main/resources", jar, inventory[m["id"]])
        sums.append(hashlib.sha256(jar.read_bytes()).hexdigest() + "  dist/" + jar.name)
    verify_consumers(modules, jars, isolation=True)
    output = root / "build/verification"
    output.mkdir(parents=True, exist_ok=True)
    (output / "release-plan.json").write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (output / "mixin-inventory.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    (output / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="ascii")
    print(f"[PASS] {len(modules)} artifacts, {total} declarations. See build/verification/SHA256SUMS")


if __name__ == "__main__":
    main()
