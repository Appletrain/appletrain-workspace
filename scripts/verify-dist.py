#!/usr/bin/env python3
"""Gate #4: Audit workspace.manifest.json against dist/ release JARs and source metadata.

Checks:
  1. Every active, buildable mod (status == "active" and build != false) has exactly one
     release JAR in dist/, identified by the embedded fabric.mod.json `id`.
  2. Embedded fabric.mod.json `version` matches workspace.manifest.json `version`.
  3. No duplicate mod_id JARs (stale versions) or unknown/orphan JARs remain in dist/.
  4. Any active buildable mod declaring `maven` applies `maven-publish` in build.gradle.
  5. Reports all `build: false` mods transparently and warns if any already depend on
     `starrailexpress >= 5.0.0` (stale `build: false` drift).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path


def parse_gradle_properties(path: Path) -> dict[str, str]:
    props: dict[str, str] = {}
    if not path.is_file():
        return props
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        props[k.strip()] = v.strip()
    return props


def read_jar_mod_meta(jar_path: Path) -> tuple[str | None, str | None, str | None]:
    try:
        with zipfile.ZipFile(jar_path, "r") as zf:
            if "fabric.mod.json" not in zf.namelist():
                return None, None, "missing fabric.mod.json"
            data = json.loads(zf.read("fabric.mod.json").decode("utf-8-sig"))
            mod_id = data.get("id")
            version = data.get("version")
            if not isinstance(mod_id, str) or not mod_id:
                return None, None, "fabric.mod.json missing string 'id'"
            return mod_id, str(version) if version is not None else "", None
    except Exception as exc:  # noqa: BLE001
        return None, None, f"unreadable JAR ({exc})"


def check_sre5_dependency(mod_dir: Path) -> str | None:
    fmj = mod_dir / "src" / "main" / "resources" / "fabric.mod.json"
    if not fmj.is_file():
        return None
    try:
        data = json.loads(fmj.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return None
    depends = data.get("depends")
    if not isinstance(depends, dict):
        return None
    sre_dep = depends.get("starrailexpress")
    if isinstance(sre_dep, str) and re.search(r"5\.\d+", sre_dep):
        return sre_dep
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify workspace.manifest.json <-> dist/ release JARs.")
    parser.add_argument("--strict-drift", action="store_true", help="Treat manifest/version/build:false warnings as errors.")
    parser.add_argument("--quiet", action="store_true", help="Only print summary, warnings, and errors.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    manifest_path = root / "workspace.manifest.json"
    dist_dir = root / "dist"

    if not manifest_path.is_file():
        print(f"[ERROR] Missing manifest: {manifest_path}", file=sys.stderr)
        return 1
    if not dist_dir.is_dir():
        print(f"[ERROR] Missing dist directory: {dist_dir}", file=sys.stderr)
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    mods = manifest.get("mods", [])

    errors: list[str] = []
    warnings: list[str] = []

    # 1. Index dist/*.jar by embedded fabric.mod.json id
    dist_by_mod_id: dict[str, list[tuple[str, str]]] = {}
    jar_files = sorted(
        p for p in dist_dir.glob("*.jar")
        if not p.name.endswith(("-sources.jar", "-dev.jar", "-javadoc.jar"))
    )
    for jar in jar_files:
        mod_id, version, err = read_jar_mod_meta(jar)
        if err:
            errors.append(f"dist/{jar.name}: {err}")
            continue
        assert mod_id is not None and version is not None
        dist_by_mod_id.setdefault(mod_id, []).append((jar.name, version))

    for mod_id, entries in sorted(dist_by_mod_id.items()):
        if len(entries) > 1:
            names = ", ".join(f"{name} ({ver})" for name, ver in entries)
            errors.append(f"Duplicate dist JARs for mod_id '{mod_id}': {names}")

    # 2. Check all manifest entries
    known_mod_ids: set[str] = set()
    buildable_mods = []
    skipped_mods = []

    for mod in sorted(mods, key=lambda x: (x.get("layer", 99), x.get("id", ""))):
        status = mod.get("status", "placeholder")
        if status != "active":
            continue
        mod_id = mod["mod_id"]
        known_mod_ids.add(mod_id)
        if mod.get("build", True) is False:
            skipped_mods.append(mod)
        else:
            buildable_mods.append(mod)

    for mod in buildable_mods:
        repo_id = mod["id"]
        mod_id = mod["mod_id"]
        expected_ver = str(mod["version"])
        mod_dir = root / mod["dir"]

        entries = dist_by_mod_id.get(mod_id, [])
        if not entries:
            errors.append(
                f"[L{mod['layer']}] {repo_id} (mod_id={mod_id}, expected {expected_ver}): missing release JAR in dist/"
            )
        else:
            jar_name, jar_ver = entries[0]
            if jar_ver != expected_ver:
                errors.append(
                    f"[L{mod['layer']}] {repo_id}: dist/{jar_name} version '{jar_ver}' != manifest version '{expected_ver}'"
                )
            elif not args.quiet:
                print(f"[OK]   L{mod['layer']} {repo_id:20s} -> dist/{jar_name} ({jar_ver})")

        # Check gradle.properties version parity (advisory warning)
        props = parse_gradle_properties(mod_dir / "gradle.properties")
        gradle_ver = props.get("mod_version")
        if gradle_ver and gradle_ver != expected_ver:
            warnings.append(
                f"[L{mod['layer']}] {repo_id}: gradle.properties mod_version='{gradle_ver}' != manifest version='{expected_ver}'"
            )

        # Check maven <-> maven-publish consistency so build-all never fails unexpectedly
        if mod.get("maven"):
            bg = mod_dir / "build.gradle"
            if bg.is_file() and "maven-publish" not in bg.read_text(encoding="utf-8", errors="replace"):
                errors.append(
                    f"[L{mod['layer']}] {repo_id}: manifest declares maven='{mod['maven']}' but build.gradle lacks 'maven-publish'"
                )

    # 3. Check orphan JARs in dist/
    for mod_id, entries in sorted(dist_by_mod_id.items()):
        if mod_id not in known_mod_ids:
            for jar_name, jar_ver in entries:
                errors.append(f"Orphan JAR in dist/: {jar_name} (mod_id={mod_id}, version={jar_ver}) not active in manifest")

    # 4. Report skipped (build: false) mods and detect stale build:false drift
    for mod in skipped_mods:
        repo_id = mod["id"]
        mod_id = mod["mod_id"]
        mod_dir = root / mod["dir"]
        sre5 = check_sre5_dependency(mod_dir)
        in_dist = dist_by_mod_id.get(mod_id, [])
        if in_dist:
            jar_list = ", ".join(f"{n} ({v})" for n, v in in_dist)
            warnings.append(
                f"[L{mod['layer']}] {repo_id} is marked build=false in manifest, yet dist/ contains: {jar_list}"
            )
        if sre5:
            warnings.append(
                f"[L{mod['layer']}] {repo_id} is marked build=false, but fabric.mod.json already depends on starrailexpress '{sre5}' (check if ready for build=true)"
            )
        elif not args.quiet:
            print(f"[SKIP] L{mod['layer']} {repo_id:20s} (build=false, pending Scheme A migration)")

    if warnings:
        print("\nWarnings:")
        for w in warnings:
            print(f"  [WARN] {w}")

    if errors:
        print("\nErrors:", file=sys.stderr)
        for e in errors:
            print(f"  [FAIL] {e}", file=sys.stderr)
        return 1

    if args.strict_drift and warnings:
        print("\n[FAIL] --strict-drift enabled and warnings were reported.", file=sys.stderr)
        return 1

    print(
        f"\n[PASS] dist/ verified: {len(buildable_mods)} buildable active mods matched, "
        f"{len(skipped_mods)} build=false skipped, {len(warnings)} warning(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
