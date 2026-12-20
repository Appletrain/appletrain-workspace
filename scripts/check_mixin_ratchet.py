#!/usr/bin/env python3
"""
Appletrain 5.0 去 Mixin 化工程守卫与预算棘轮门禁脚本 (check_mixin_ratchet.py)

放置位置：scripts/check_mixin_ratchet.py（工作区根目录下）
执行示例：
  python3 scripts/check_mixin_ratchet.py --workspace . --report-only
  python3 scripts/check_mixin_ratchet.py --workspace . --phase 0
  python3 scripts/check_mixin_ratchet.py --workspace . --phase 1 --mod star-rail-express
  python3 scripts/check_mixin_ratchet.py --workspace . --strict

核心特性（已按 19 模组现网工作区校准）：
  - 优先读取 workspace.manifest.json，将 manifest `id` / `dir`（mods/<id>）与 GitHub 仓库名双向映射，
    绝不会因本地目录名为 mods/habitrain-core 而漏检！
  - 支持 --mod <id> 单仓局部验收（开发单个 PR 时快速验证）与 --report-only（基线盘点不阻断）。
  - 核心拦截红线：
      1. 棘轮预算上限 (Ratchet Budget)：每个仓库的 Mixin 总数只许减少、严禁回涨超支。
      2. 零纯原版 @Accessor/@Invoker（Phase 0+）：所有针对 net.minecraft.* / com.mojang.* 的纯访问器接口必须转 .accesswidener。
      3. 零自研上游注入 (--strict / Phase 3)：L2~L4 仓库 @Mixin 目标严禁指向 Appletrain 自研包名。
      4. 零高危指令 (--strict)：严禁残留 @Redirect、ordinal= 偏移硬编码、非 Wathe @Overwrite 及 method="*" 通配注入。
      5. 高频原版类下游禁入 (--strict)：L3/L4 仓库严禁对受保护高频原版核心类挂 Mixin（特批 habitrain-lottery 皮肤渲染薄 Adapter）。
      6. 跨仓私有反射拦截：按文件审核，禁止未经登记的强制访问。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# 分阶段棘轮预算上限 (Phase 0 -> Phase 1 -> Phase 2 -> Phase 3 Strict)
# 键使用 workspace.manifest.json 中的规范 id
PHASE_BUDGETS: Dict[str, Tuple[int, int, int, int]] = {
    "star-rail-express": (269, 199, 190, 165),
    "habitrain-core": (236, 112, 64, 42),
    "habitrain-lottery": (31, 31, 5, 4),
    "habi-role-port": (32, 32, 1, 0),
    "train-double-kghua": (38, 38, 6, 0),
    "habitrain-skins": (21, 21, 1, 0),
    "pifu-mod": (13, 13, 1, 0),
    "vanilla-override": (26, 26, 26, 0),
    "paths-role": (21, 21, 21, 0),
    "qihai": (21, 21, 21, 0),
    "fengliang": (58, 58, 58, 0),
    "cheese-role-pack": (7, 7, 7, 0),
    "bing": (0, 0, 0, 0),
    "xiaoyu": (36, 36, 36, 0),
    "tulpa-addon": (1, 1, 1, 0),
    "wofen": (22, 22, 22, 0),
    "projektred": (10, 10, 10, 0),
    "legion": (6, 6, 6, 0),
    "morpheus": (8, 8, 8, 0),
    "timegap": (0, 0, 0, 0),
}

# GitHub 仓库名到规范 id 的兼容映射（用于独立非 manifest 目录结构回退）
REPO_NAME_ALIASES: Dict[str, str] = {
    "StarRail-Express-Further-modifications": "habitrain-core",
    "More-miscellaneous-modifications-for-the-Train": "habitrain-lottery",
    "Train-double-kghua": "train-double-kghua",
    "Paths-Role-Addon": "paths-role",
    "Train-Military-Technology-Invasion-DLC": "qihai",
    "CheeseRolePack": "cheese-role-pack",
    "Bing": "bing",
    "xiaoyu-addon": "xiaoyu",
    "TulpaAddon": "tulpa-addon",
}

SELF_OWNED_PACKAGE_PREFIXES = (
    "io.wifi.",
    "org.agmas.",
    "pro.fazeclan.",
    "net.exmo.",
    "com.habitrain.",
    "com.habi.",
    "com.kghua.",
    "com.cowboymod.",
    "com.fengliang.",
    "io.qihai.",
    "xiao.hua.",
    "com.mike.",
    "com.pifu.",
    "net.xiaoyu.",
)

L3_L4_IDS = {
    "habitrain-lottery",
    "habi-role-port",
    "train-double-kghua",
    "habitrain-skins",
    "pifu-mod",
    "vanilla-override",
    "paths-role",
    "qihai",
    "fengliang",
    "cheese-role-pack",
    "bing",
    "xiaoyu",
    "tulpa-addon",
    "wofen",
    "projektred",
    "legion",
    "morpheus",
    "timegap",
}

QUADRANT_C_PROTECTED_VANILLA_TARGETS = {
    "Minecraft",
    "Gui",
    "Screen",
    "Player",
    "ServerPlayer",
    "LocalPlayer",
    "LivingEntity",
    "PlayerRenderer",
    "PlayerModel",
    "KeyMapping",
    "ItemRenderer",
    "ItemInHandRenderer",
}

# L3 habitrain-lottery 特批作为全生态唯一皮肤渲染薄 Adapter 接管下列原版物品渲染类
LOTTERY_SKIN_ADAPTER_ALLOWLIST = {"ItemRenderer", "ItemInHandRenderer"}

MIXIN_ANNOTATION_RE = re.compile(r"@Mixin\s*\((.*?)\)", re.DOTALL)
CLASS_LITERAL_RE = re.compile(r"([A-Za-z0-9_$.]+)\.class")
STRING_TARGET_RE = re.compile(r'"([A-Za-z0-9_$/\.]+)"')
IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([A-Za-z0-9_.$]+);", re.MULTILINE)


# SRE's existing local config/serialization code and Wathe adapter. Limit each
# reviewed file separately so a new access cannot hide behind a class name.
SRE_REFLECTION_LIMITS = {
    "io/wifi/WatheBlocker.java": 3,
    "io/wifi/ConfigCompact/ConfigClassHandler.java": 3,
    "io/wifi/ConfigCompact/config_gui_provider/GenericMapGuiProvider.java": 2,
    "io/wifi/ConfigCompact/config_gui_provider/GenericEnumGuiProvider.java": 2,
    "io/wifi/starrailexpress/util/NbtSerializer.java": 5,
    "io/wifi/starrailexpress/content/command/MapManagerSettingsCommand.java": 4,
    "io/wifi/starrailexpress/client/gui/screen/map_dev/modules/AllSettingsModule.java": 2,
}
JAVA_TRIVIA = re.compile(r'//[^\n]*|/\*.*?\*/|""".*?"""|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', re.S)
FORCED_ACCESS = re.compile(r'\b(?:trySetAccessible\s*\(\s*\)|setAccessible\s*\(\s*(?:[^();]+,\s*)?true\s*\))')


def collect_production_mixin_configs(repo_dir: Path) -> List[Path]:
    res_dir = repo_dir / "src" / "main" / "resources"
    metadata = json.loads((res_dir / "fabric.mod.json").read_text(encoding="utf-8-sig"))
    # A production config need not have "mixin" in its filename. Also keep
    # auditing unregistered configs so dropping a metadata entry cannot hide debt.
    paths = {p for p in res_dir.rglob("*mixin*.json") if "workbench" not in p.name.lower()}
    for entry in metadata.get("mixins", []):
        path = res_dir / (entry if isinstance(entry, str) else entry["config"])
        if not path.resolve().is_relative_to(res_dir.resolve()):
            raise ValueError(f"Config outside resources: {path}")
        paths.add(path)
    return sorted(paths)


def extract_mixin_targets(source: str) -> List[str]:
    imports = {m.group(1).split(".")[-1]: m.group(1) for m in IMPORT_RE.finditer(source)}
    targets: List[str] = []
    for match in MIXIN_ANNOTATION_RE.finditer(source):
        body = match.group(1)
        for cls in CLASS_LITERAL_RE.findall(body):
            base = cls.split(".")[0]
            fq = imports.get(base, cls)
            if "." in cls and base in imports:
                fq = imports[base] + "." + ".".join(cls.split(".")[1:])
            targets.append(fq)
        for st in STRING_TARGET_RE.findall(body):
            targets.append(st.replace("/", "."))
    return targets


def is_vanilla_target(fqcn_or_simple: str) -> bool:
    if fqcn_or_simple.startswith(("net.minecraft.", "com.mojang.")):
        return True
    if any(fqcn_or_simple.startswith(p) for p in SELF_OWNED_PACKAGE_PREFIXES):
        return False
    # 无法解析包名时（如显式无前缀同包或隐式导入）保守放行自研判断，仅在明确原版包时归为原版
    return "." not in fqcn_or_simple


def discover_repos(ws: Path, include_unbuilt: bool) -> List[Tuple[str, Path, bool]]:
    """Returns list of (canonical_id, repo_dir, is_buildable)."""
    manifest_path = ws / "workspace.manifest.json"
    discovered: List[Tuple[str, Path, bool]] = []
    seen = set()

    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        for mod in sorted(manifest.get("mods", []), key=lambda x: (x.get("layer", 99), x.get("id", ""))):
            if mod.get("status") != "active":
                continue
            mod_id = mod["id"]
            is_buildable = mod.get("build", True) is not False
            if not is_buildable and not include_unbuilt:
                continue
            candidate = (ws / mod["dir"]).resolve()
            if mod_id in seen:
                raise ValueError(f"Duplicate active mod id: {mod_id}")
            seen.add(mod_id)
            discovered.append((mod_id, candidate, is_buildable))
        return discovered

    # 无 manifest 时回退目录扫描（兼容 mods/<id> 与 GitHub 原仓名）
    for root in (ws, ws / "mods", ws / "repos"):
        if not root.exists():
            continue
        for child in sorted(root.iterdir()):
            if not child.is_dir():
                continue
            canonical = REPO_NAME_ALIASES.get(child.name, child.name)
            if canonical in PHASE_BUDGETS and canonical not in seen:
                seen.add(canonical)
                discovered.append((canonical, child.resolve(), True))
    return discovered


def audit_repository(
    canonical_id: str,
    repo_dir: Path,
    phase_idx: int,
    strict: bool,
) -> Tuple[int, List[str]]:
    errors: List[str] = []
    try:
        configs = collect_production_mixin_configs(repo_dir)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        return 0, [f"[{canonical_id}] Invalid or missing mod metadata: {exc}"]

    declared_mixins: List[Tuple[Path, str]] = []
    for cfg_path in configs:
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            errors.append(f"[{canonical_id}] Failed to parse {cfg_path.name}: {exc}")
            continue

        injectors = data.get("injectors", {})
        if strict and injectors.get("defaultRequire", 0) < 1:
            errors.append(f"[{canonical_id}] {cfg_path.name}: injectors.defaultRequire must be >= 1")

        pkg = data.get("package", "")
        for section in ("mixins", "client", "server"):
            for entry in data.get(section, []):
                fqcn = f"{pkg}.{entry}" if pkg else entry
                declared_mixins.append((cfg_path, fqcn))

    budget_tuple = PHASE_BUDGETS.get(canonical_id)
    if budget_tuple is not None:
        limit = budget_tuple[3 if strict else phase_idx]
        if len(declared_mixins) > limit:
            errors.append(
                f"[{canonical_id}] Mixin budget exceeded: count={len(declared_mixins)} > allowed={limit}"
            )

    java_root = repo_dir / "src" / "main" / "java"
    if not java_root.is_dir():
        errors.append(f"[{canonical_id}] Missing src/main/java")
        return len(declared_mixins), errors

    for java_file in sorted(java_root.rglob("*.java")):
        if "tools/workbench" in java_file.as_posix():
            continue
        source = java_file.read_text(encoding="utf-8", errors="ignore")
        rel = java_file.relative_to(repo_dir).as_posix()

        relative_java = java_file.relative_to(java_root).as_posix()
        limit = SRE_REFLECTION_LIMITS.get(relative_java, 0) if canonical_id == "star-rail-express" else 0
        if "Accessible" in source:
            count = len(FORCED_ACCESS.findall(JAVA_TRIVIA.sub(" ", source)))
            if count > limit:
                errors.append(f"[{canonical_id}] {rel}: unreviewed reflective access ({count} > {limit})")

        if "@Mixin" not in source:
            continue

        targets = extract_mixin_targets(source)

        # Phase 0 起禁止纯原版 @Accessor / @Invoker 接口残留（自研 Accessor 在 Phase 1~3 随 API 清理）
        is_pure_accessor = (
            "interface " in source
            and ("@Accessor" in source or "@Invoker" in source)
            and "@Inject" not in source
            and "@WrapOperation" not in source
            and "@Modify" not in source
        )
        if is_pure_accessor and targets and all(is_vanilla_target(t) for t in targets):
            errors.append(
                f"[{canonical_id}] {rel}: Pure Vanilla @Accessor/@Invoker interface must be migrated to .accesswidener"
            )

        if strict:
            if "@Redirect" in source:
                errors.append(f"[{canonical_id}] {rel}: @Redirect is banned (use domain events or @WrapOperation)")
            if re.search(r"\bordinal\s*=\s*\d+", source):
                errors.append(f"[{canonical_id}] {rel}: Fragile ordinal= index injection is banned")
            if "@Overwrite" in source and "wathe" not in rel.lower():
                errors.append(f"[{canonical_id}] {rel}: Non-Wathe @Overwrite is banned")
            if re.search(r'\bmethod\s*=\s*(?:"\*"|\{[^}]*"\*")', source):
                errors.append(f"[{canonical_id}] {rel}: Wildcard method=\"*\" injection is banned")

            # 红线 3：禁止 L2~L4 注入 Appletrain 自研上游包
            if canonical_id != "star-rail-express":
                for target in targets:
                    if any(target.startswith(p) for p in SELF_OWNED_PACKAGE_PREFIXES):
                        errors.append(
                            f"[{canonical_id}] {rel}: Downstream @Mixin must not target self-owned class '{target}'"
                        )

            # 红线 5：L3/L4 高频原版类禁入
            if canonical_id in L3_L4_IDS:
                for target in targets:
                    simple_name = target.split(".")[-1].split("$")[0]
                    if simple_name in QUADRANT_C_PROTECTED_VANILLA_TARGETS:
                        if canonical_id == "habitrain-lottery" and simple_name in LOTTERY_SKIN_ADAPTER_ALLOWLIST:
                            continue
                        errors.append(
                            f"[{canonical_id}] {rel}: L3/L4 @Mixin on protected high-conflict Vanilla class '{simple_name}'"
                        )

    return len(declared_mixins), errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Appletrain Mixin Ratchet & Architecture Guardrail")
    parser.add_argument("--workspace", default=".", help="Path to workspace root")
    parser.add_argument("--phase", type=int, choices=[0, 1, 2, 3], default=0, help="Migration phase budget")
    parser.add_argument("--strict", action="store_true", help="Enable full Phase 3 zero-tolerance blocking")
    parser.add_argument("--mod", action="append", default=[], help="Restrict check to specific manifest mod id(s)")
    parser.add_argument("--all", action="store_true", help="Include build=false mods in check")
    parser.add_argument("--report-only", action="store_true", help="Print full inventory without failing exit code")
    args = parser.parse_args()

    ws = Path(args.workspace).resolve()
    include_unbuilt = args.all or args.report_only or bool(args.mod) or args.strict or args.phase == 3
    repos = discover_repos(ws, include_unbuilt=include_unbuilt)
    strict_mode = args.strict or args.phase == 3
    available = {r[0] for r in repos}
    if not available:
        parser.error("No active repositories found")
    if args.mod:
        wanted = {REPO_NAME_ALIASES.get(m, m) for m in args.mod}
        if wanted - available:
            parser.error(f"Unknown mod(s): {', '.join(sorted(wanted - available))}")
        repos = [r for r in repos if r[0] in wanted]
    elif (args.all or strict_mode) and set(PHASE_BUDGETS) - available:
        parser.error(f"Missing repositories: {', '.join(sorted(set(PHASE_BUDGETS) - available))}")

    all_errors: List[str] = []
    total_mixins = 0

    for canonical_id, repo_dir, is_buildable in repos:
        count, errs = audit_repository(canonical_id, repo_dir, args.phase, strict_mode)
        if strict_mode and not is_buildable:
            errs.append(f"[{canonical_id}] Disabled in build plan")
        if canonical_id not in PHASE_BUDGETS:
            errs.append(f"[{canonical_id}] Missing phase budget")
        total_mixins += count
        budget = PHASE_BUDGETS.get(canonical_id)
        limit_str = str(budget[3 if strict_mode else args.phase]) if budget else "-"
        status = "OK" if not errs else f"FAIL({len(errs)})"
        build_tag = "" if is_buildable else " [build=false]"
        print(f"  {canonical_id:20s} mixins={count:3d}/{limit_str:>3s}  {status}{build_tag}")
        all_errors.extend(errs)

    mode_label = "STRICT" if strict_mode else f"PHASE-{args.phase}"
    print(f"\nTotal audited: {len(repos)} repositories, {total_mixins} production mixins ({mode_label}).")

    if all_errors:
        print(f"[MIXIN RATCHET {'REPORT' if args.report_only else 'FAILED'}] Found {len(all_errors)} violation(s):")
        for err in all_errors:
            print(f"  - {err}")
        return 0 if args.report_only else 1

    print(f"[MIXIN RATCHET PASSED] All {len(repos)} repositories comply with {mode_label} guardrails.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
