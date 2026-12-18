#!/usr/bin/env python3
"""Print the shared dependency order for both workspace build entry points."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def build_order(manifest: dict) -> list[dict]:
    active = [m for m in manifest["mods"] if m["status"] == "active" and m.get("build", True)]
    pending = {m["id"]: m for m in active}
    if not active or len(pending) != len(active):
        raise ValueError("Empty build plan or duplicate module id")
    for name, mod in pending.items():
        for dep in mod["depends_on"]:
            if dep not in pending:
                raise ValueError(f"{name} needs missing or disabled module {dep}")
            if pending[dep]["layer"] > mod["layer"]:
                raise ValueError(f"Upstream module {name} cannot depend on {dep}")
    result = []
    while pending:
        ready = [m for m in pending.values() if pending.keys().isdisjoint(m["depends_on"])]
        if not ready:
            raise ValueError(f"Dependency cycle among {', '.join(pending)}")
        mod = min(ready, key=lambda m: (m["layer"], m["id"]))
        result.append(pending.pop(mod["id"]))
    return result


if __name__ == "__main__":
    for mod in build_order(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))):
        print(mod["id"], mod["dir"], mod["layer"], int(bool(mod.get("maven"))), sep="|")
