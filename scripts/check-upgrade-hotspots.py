#!/usr/bin/env python3
"""Gate #5: Upstream SRE upgrade high-risk hotspot audit.

Scans active mods in workspace.manifest.json for the exact structural fragility patterns
that cause silent gameplay regressions across StarRailExpress upgrades:
  1. Brittle Mixin `@Redirect` / `ordinal =` injections (enforced zero in guarded mods;
     advisory inventory across other active mods).
  2. Mixins JSON with `injectors.defaultRequire < 1` (silent failure on upstream drift).
  3. `build: false` manifest entries whose fabric.mod.json already targets SRE 5.x.
  4. High-churn SRE target inventory (GunShootPayload, ShopComponent, LimitedInventoryScreen,
     HandCuffsItem, SniperRifleItem) + SWAT sniper reload wiring sanity check.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REDIRECT_RE = re.compile(r"@Redirect\b")
ORDINAL_RE = re.compile(r"\bordinal\s*=\s*\d+")
HIGH_CHURN_TARGETS = (
    "GunShootPayload",
    "ShopComponent",
    "LimitedInventoryScreen",
    "HandCuffsItem",
    "SniperRifleItem",
)
# Mods where new @Redirect usage is strictly forbidden by team gate
ZERO_REDIRECT_GUARDED_MODS = {"habi-role-port"}


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//.*", "", text)
    return text


def scan_mod_mixins(mod_id: str, mod_dir: Path) -> tuple[list[str], list[str], list[str]]:
    """Returns (redirect_hits, ordinal_hits, high_churn_hits)."""
    redirect_hits: list[str] = []
    ordinal_hits: list[str] = []
    high_churn_hits: list[str] = []

    src_root = mod_dir / "src" / "main" / "java"
    if not src_root.is_dir():
        return redirect_hits, ordinal_hits, high_churn_hits

    for java_file in sorted(src_root.rglob("*.java")):
        raw = java_file.read_text(encoding="utf-8", errors="replace")
        if "@Mixin" not in raw:
            continue
        rel = java_file.relative_to(mod_dir).as_posix()
        cleaned = strip_comments(raw)
        for idx, line in enumerate(raw.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith(("//", "*", "/*")):
                continue
            if REDIRECT_RE.search(line):
                redirect_hits.append(f"{mod_id}:{rel}:{idx}")
            if ORDINAL_RE.search(line):
                ordinal_hits.append(f"{mod_id}:{rel}:{idx}")
        for target in HIGH_CHURN_TARGETS:
            if re.search(rf"@Mixin\b[^\n]*\b{target}\b", cleaned):
                high_churn_hits.append(f"{mod_id}:{rel} -> {target}")

    return redirect_hits, ordinal_hits, high_churn_hits


def check_mixins_json(mod_id: str, mod_dir: Path) -> list[str]:
    issues: list[str] = []
    res_dir = mod_dir / "src" / "main" / "resources"
    if not res_dir.is_dir():
        return issues
    for mj in sorted(res_dir.glob("*mixins*.json")):
        try:
            data = json.loads(mj.read_text(encoding="utf-8-sig"))
        except Exception as exc:  # noqa: BLE001
            issues.append(f"{mod_id}:{mj.name} invalid JSON ({exc})")
            continue
        injectors = data.get("injectors")
        default_req = injectors.get("defaultRequire") if isinstance(injectors, dict) else None
        if not isinstance(default_req, int) or default_req < 1:
            issues.append(
                f"{mod_id}:{mj.name} injectors.defaultRequire={default_req!r} (must be >= 1 to fail fast on upstream drift)"
            )
    return issues


def check_swat_reload_wiring(root: Path) -> list[str]:
    failures: list[str] = []
    sre_dir = root / "mods" / "star-rail-express"
    input_handler = sre_dir / "src/main/java/io/wifi/starrailexpress/client/InputHandler.java"
    sniper_item = sre_dir / "src/main/java/io/wifi/starrailexpress/content/item/SniperRifleItem.java"
    if not input_handler.is_file() or not sniper_item.is_file():
        return ["star-rail-express InputHandler.java or SniperRifleItem.java not found"]

    ih_text = input_handler.read_text(encoding="utf-8", errors="replace")
    if "key.starrailexpress.sniper_reload" not in ih_text or "tryReloadFromKeybind" not in ih_text:
        failures.append("star-rail-express: InputHandler.java is missing sniper_reload keybind -> tryReloadFromKeybind wiring")

    for locale in ("zh_cn", "en_us", "zh_tw"):
        lang = sre_dir / f"src/main/resources/assets/starrailexpress/lang/{locale}.json"
        if not lang.is_file():
            failures.append(f"star-rail-express: missing lang file {locale}.json")
            continue
        data = json.loads(lang.read_text(encoding="utf-8-sig"))
        if "key.starrailexpress.sniper_reload" not in data:
            failures.append(f"star-rail-express: lang/{locale}.json missing key.starrailexpress.sniper_reload")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit upstream SRE upgrade hotspots across active mods.")
    parser.add_argument("--all", action="store_true", help="Include build=false mods in the scan.")
    parser.add_argument("--strict", action="store_true", help="Fail on advisory defaultRequire / drift findings too.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    manifest = json.loads((root / "workspace.manifest.json").read_text(encoding="utf-8-sig"))

    hard_errors: list[str] = []
    advisories: list[str] = []
    all_redirects: dict[str, list[str]] = {}
    all_ordinals: dict[str, list[str]] = {}
    all_high_churn: list[str] = []

    for mod in sorted(manifest.get("mods", []), key=lambda x: (x.get("layer", 99), x.get("id", ""))):
        if mod.get("status") != "active":
            continue
        mod_id = mod["id"]
        mod_dir = root / mod["dir"]
        is_buildable = mod.get("build", True) is not False

        if not is_buildable:
            fmj = mod_dir / "src/main/resources/fabric.mod.json"
            if fmj.is_file():
                try:
                    deps = json.loads(fmj.read_text(encoding="utf-8-sig")).get("depends", {})
                    sre_dep = deps.get("starrailexpress", "")
                    if isinstance(sre_dep, str) and re.search(r"5\.\d+", sre_dep):
                        advisories.append(
                            f"Manifest drift: {mod_id} has build=false but fabric.mod.json depends on starrailexpress '{sre_dep}'"
                        )
                except Exception:  # noqa: BLE001
                    pass
            if not args.all:
                continue

        redirects, ordinals, high_churn = scan_mod_mixins(mod_id, mod_dir)
        if redirects:
            all_redirects[mod_id] = redirects
            if mod_id in ZERO_REDIRECT_GUARDED_MODS:
                hard_errors.append(
                    f"Guarded mod '{mod_id}' reintroduced @Redirect ({len(redirects)}): {', '.join(redirects)}"
                )
        if ordinals:
            all_ordinals[mod_id] = ordinals
        all_high_churn.extend(high_churn)

        for mj_issue in check_mixins_json(mod_id, mod_dir):
            if mod_id in ZERO_REDIRECT_GUARDED_MODS:
                hard_errors.append(mj_issue)
            else:
                advisories.append(mj_issue)

    hard_errors.extend(check_swat_reload_wiring(root))

    print("=== Gate #5: Upstream SRE Upgrade Hotspot Report ===")
    print(f"High-churn SRE Mixin targets ({len(all_high_churn)}):")
    for hit in all_high_churn:
        print(f"  - {hit}")

    total_redirects = sum(len(v) for v in all_redirects.values())
    total_ordinals = sum(len(v) for v in all_ordinals.values())
    print(f"\nBrittle Mixin inventory: {total_redirects} @Redirect, {total_ordinals} ordinal= across active mods")
    for mod_id, hits in sorted(all_redirects.items()):
        print(f"  - {mod_id}: {len(hits)} @Redirect (e.g. {hits[0]})")
    for mod_id, hits in sorted(all_ordinals.items()):
        print(f"  - {mod_id}: {len(hits)} ordinal= (e.g. {hits[0]})")

    if advisories:
        print(f"\nAdvisories ({len(advisories)}):")
        for adv in advisories:
            print(f"  [WARN] {adv}")

    if hard_errors:
        print(f"\nHard gate failures ({len(hard_errors)}):", file=sys.stderr)
        for err in hard_errors:
            print(f"  [FAIL] {err}", file=sys.stderr)
        return 1

    if args.strict and advisories:
        print("\n[FAIL] --strict enabled and advisories were reported.", file=sys.stderr)
        return 1

    print("\n[PASS] Upgrade hotspot hard gates passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
