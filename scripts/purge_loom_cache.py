#!/usr/bin/env python3
"""Invalidate only remapped workspace dependencies after a local Maven publish."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path


def purge_workspace_loom_caches(workspace_root: Path, dry_run: bool = False,
                                published: str | None = None) -> int:
    root = workspace_root.resolve()
    manifest = json.loads((root / "workspace.manifest.json").read_text(encoding="utf-8-sig"))
    active = [m for m in manifest["mods"] if m["status"] == "active"]
    artifacts = {
        m["id"]: m["maven"].split(":")[:2]
        for m in active if m["layer"] <= 3 and m.get("maven")
    }
    if published and published not in artifacts:
        raise ValueError(f"Unknown upstream module: {published}")
    count = 0
    for mod in active:
        dependencies = [artifacts[d] for d in mod["depends_on"]
                        if d in artifacts and (not published or d == published)]
        if not dependencies:
            continue
        # Loom 1.17 stores <artifact>-<mapping hash> under the Maven group.
        # Legacy file dependencies also include the version before the hash.
        cache = root / mod["dir"] / ".gradle/loom-cache/remapped_mods/remapped"
        if not cache.is_dir():
            continue
        if cache.resolve() != cache or mod["dir"] != f"mods/{mod['id']}" or not re.fullmatch(r"[a-z0-9-]+", mod["id"]):
            raise ValueError(f"Unexpected cache location: {cache}")
        for group, artifact in dependencies:
            if not re.fullmatch(r"[\w-]+(?:\.[\w-]+)*", group):
                raise ValueError(f"Unexpected Maven group: {group}")
            pattern = re.compile(re.escape(artifact) + r"(?:-[0-9]+(?:\.[0-9]+)*)?-[0-9a-f]{8}")
            for parent in (cache.joinpath(*group.split(".")), cache / "unspecified"):
                if parent.resolve() != parent:
                    raise ValueError(f"Refusing linked cache path: {parent}")
                if not parent.is_dir():
                    continue
                for entry in sorted(parent.iterdir()):
                    if not pattern.fullmatch(entry.name) or not entry.is_dir():
                        continue
                    if entry.resolve() != entry:
                        raise ValueError(f"Refusing linked cache entry: {entry}")
                    print(f"[purge-loom-cache] {'Would remove' if dry_run else 'Removing'} {entry.relative_to(root)}")
                    if not dry_run:
                        shutil.rmtree(entry)
                    count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path("."))
    parser.add_argument("--published", help="Only invalidate this upstream module's remapped artifacts")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    count = purge_workspace_loom_caches(args.workspace, args.dry_run, args.published)
    print(f"[purge-loom-cache] {count} matching cache entries.")
