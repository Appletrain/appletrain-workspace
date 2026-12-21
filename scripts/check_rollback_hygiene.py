#!/usr/bin/env python3
"""Static hygiene gate for time-rollback moments and skills across all active mods.

Prevents regressions where a new or existing "XX moment" / rollback skill snapshots
and restores player inventories while forgetting ground ItemEntity drops, hand-rolling
entity rollback loops, or invoking synchronous MatchCheckpointApi.restore() inside
OnPlayerDeath.EVENT before GameMode.killPlayer finishes death drops and bounties.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys


INV_SAVE_RE = re.compile(r"\.getInventory\s*\(\s*\)\s*\.save\s*\(")
INV_LOAD_RE = re.compile(r"\.getInventory\s*\(\s*\)\s*\.load\s*\(")
ITEM_ENTITY_HANDROLL_RE = re.compile(r"\bnew\s+ItemEntity\s*\(|\bItemEntity\b[^;]{0,160}\bsaveWithoutId\s*\(")
ON_PLAYER_DEATH_RE = re.compile(r"\bOnPlayerDeath\s*\.\s*EVENT\s*\.\s*register\s*\(")
SYNC_RESTORE_RE = re.compile(r"\bMatchCheckpointApi\s*\.\s*restore\s*\(")


def strip_java_comments_and_strings(text: str) -> str:
    """Removes // and /* */ comments and replaces string/char literal bodies with spaces."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        if c in ('"', "'"):
            quote = c
            out.append(c)
            i += 1
            while i < n:
                ch = text[i]
                if ch == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                    continue
                if ch == quote:
                    out.append(ch)
                    i += 1
                    break
                out.append("\n" if ch == "\n" else " ")
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def find_matching_paren(text: str, open_idx: int) -> int:
    depth = 0
    for idx in range(open_idx, len(text)):
        ch = text[idx]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return idx
    return len(text)


def audit_java_source(rel_path: str, source: str) -> list[str]:
    """Audits one Java file (workspace-relative POSIX path) and returns violation strings."""
    cleaned = strip_java_comments_and_strings(source)
    violations: list[str] = []

    is_checkpoint_impl = rel_path.endswith("MatchCheckpointService.java") or rel_path.endswith("MatchCheckpointApi.java")
    has_inv_save = bool(INV_SAVE_RE.search(cleaned))
    has_inv_load = bool(INV_LOAD_RE.search(cleaned))

    if has_inv_save and has_inv_load and not is_checkpoint_impl:
        if "MatchCheckpointApi" not in cleaned:
            violations.append(
                f"{rel_path}: snapshots and restores player inventory without using L1 MatchCheckpointApi "
                f"(ground ItemEntity drops and containers will not roll back)"
            )
        if ITEM_ENTITY_HANDROLL_RE.search(cleaned):
            violations.append(
                f"{rel_path}: hand-rolls ItemEntity snapshot/respawn inside an inventory rollback class; "
                f"delegate ground-drop rollback to L1 MatchCheckpointApi"
            )

    if not is_checkpoint_impl:
        for match in ON_PLAYER_DEATH_RE.finditer(cleaned):
            open_idx = match.end() - 1
            close_idx = find_matching_paren(cleaned, open_idx)
            callback_body = cleaned[open_idx:close_idx]
            if SYNC_RESTORE_RE.search(callback_body):
                violations.append(
                    f"{rel_path}: calls synchronous MatchCheckpointApi.restore() inside OnPlayerDeath.EVENT "
                    f"(runs before GameMode.killPlayer death drops; use PlayerEliminationEvents.AFTER_KILL "
                    f"or MatchCheckpointApi.restoreAfterCurrentTick)"
                )

    return violations


def scan_workspace(root: Path) -> tuple[int, list[str]]:
    manifest = json.loads((root / "workspace.manifest.json").read_text(encoding="utf-8-sig"))
    violations: list[str] = []
    scanned = 0
    for mod in manifest.get("mods", []):
        if mod.get("status") != "active":
            continue
        src_root = root / mod["dir"] / "src" / "main" / "java"
        if not src_root.is_dir():
            continue
        for java_file in sorted(src_root.rglob("*.java")):
            scanned += 1
            rel = java_file.relative_to(root).as_posix()
            violations.extend(audit_java_source(rel, java_file.read_text(encoding="utf-8")))
    return scanned, violations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path("."))
    args = parser.parse_args()
    root = args.workspace.resolve()
    scanned, violations = scan_workspace(root)
    if violations:
        print(f"[FAIL] Rollback hygiene check found {len(violations)} violation(s) across {scanned} files:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1
    print(f"[PASS] Rollback hygiene check passed ({scanned} main Java files scanned across active mods).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
