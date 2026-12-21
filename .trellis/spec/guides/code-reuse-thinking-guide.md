# Code Reuse Thinking Guide（Appletrain 代码复用与单一真相源指南）

> **目标**：在新增类、常量、校验器或 Mixin 之前先停一步——工作区 L1–L4 是否已经存在权威实现或公共契约？

---

## 1. 先搜后写（按工作区约定使用 `ast-grep` 与 `rg`）

动手新建工具类或常量前，先在目标模组及上游层检索：

```bash
# 查相似类/方法结构（过滤注释与字符串）
ast-grep --pattern 'public static $$$ $NAME($$$)' mods/<mod-id>/src/main/java

# 查常量、翻译键、Payload ID 或能力键
rg "habitrain_|pathsrole:|starrailexpress:" mods/<mod-id>/src/main/
```

| 问题 | 如果为「是」 |
| --- | --- |
| L1 (`star-rail-express`) 或 L2 (`habitrain-core`) 已有公开 API / Event？ | 直接消费公开契约，禁止拷贝内部逻辑或写脆弱 Mixin |
| 同模组已有单一真相源常量表（如 `SceneLimits`、`StaticSkinSpecs`、`SreTaskMirrors`、`ShrineShopCatalog`）？ | 引用同一常量源，禁止在不同类里维护手抄副本 |
| 多处做同类权限/存活/目标免疫/原子写盘校验？ | 复用共享守卫，不要各自手写一套容易漂移的条件 |

---

## 2. Appletrain 已有可复用权威基础设施（禁止重复造轮子）

| 领域 | 权威设施 | 所在层 | 说明 |
| --- | --- | :---: | --- |
| 角色数据与槽位 | `RoleData` / `SimpleRoleData`、`SparseRoleSlotKey` | L1 | 替代新增独立 CCA；只读必用 `getNullable`/`maybePeek` |
| 技能与被动 HUD | `RoleSkill`、`RolePassive`、`UnifiedSkillHud` | L1 | 自动处理冷却/充能/安全时间/HUD 渲染 |
| 时刻与技能时间回溯检查点 | `MatchCheckpointApi`、`MatchCheckpointEvents` | L1 | 统一快照与还原地面 `ItemEntity`（全 NBT 保真+新 UUID）、容器、`ExtraSlot`、光标/2×2 合成格与可选尸体，自动触发 `BEFORE_CAPTURE`/`BEFORE_REFUGEE_SNAPSHOT` 并经 L2 桥接至 `MatchRollbackEvents`；禁止各“xx时刻”或角色回溯技能手写重复副本（由 `scripts/check_rollback_hygiene.py` 门禁守护） |
| 技能目标免疫守卫 | `SkillTargetGuardApi` | L2 | 跨模组统一保护休息区/结界/坐碗目标（`paths-role` 已通过软依赖桥接入） |
| C2S 通用前提校验 | `C2SValidationGuards`、`C2SRateLimiter` | L2 | 共享限流、存活参与与方块实体可达性校验 |
| 多源药水效果归属 | `EffectOwnershipApi` | L2 | 避免多角色/任务互相误剥缓慢、隐身等药水效果 |
| 候车/局内动态菜单入口 | `InventoryMenuClientApi` | L2 | 下游动态注册入口，杜绝 Core 反向依赖下游 |
| 原子 JSON 持久化 | `AtomicJsonFiles`（`habitrain-core` / `habitrain-lottery` 各自包内） | L2/L3 | 唯一 `.tmp` + `fsync` + `.bak` 校验轮换 + `.corrupt-*` 隔离 |
| 场景容量与编解码上限 | `SceneLimits` | L2 | 所有采集、编解码、网络与客户端重建共享同一上限常量 |
| 皮肤目录与特效/音效 | `HabiSkinApi`、`SkinEffects`、`SkinSounds`、`SkinCardText` | L3 | 所有外观扩展统一走 `habitrain_lottery_skins` 入口点 |

---

## 3. 高频重复反模式与收敛原则

1. **同一协议/配置载荷多处散落解析**：若同一 JSON/NBT/Payload 字段在 2 处以上手工拆解，应由数据归属模块提供统一解析器、校验器与只读投影（如 `ConfigPatch`、`SkinUrlValidator`、`DisguiseIdentityBridge`、`HatAppearanceResolver`）。
2. **多状态分支散落 `if/else`**：状态机流转（如 `TaskInstance.State`、`ModeMapVotePhase`、`AssetTransferRegistry`、`HabiWorldEntrySession`、`ReplayColdProtocol`）应收敛到单一状态归属类中统一处理，UI 与命令只消费投影快照。
3. **不对称的双份清单**：若注册逻辑与校验逻辑各维护一份手写列表，极易漂移（如 `StaticSkinSpecs.REGISTERED_OWN_KEYS`、`verifySkinAssets`、`SreTaskMirrors`）；优先由单一数据源派生，无法合并时必须用 JUnit 契约测试锁死一致性（如 `VersionConstantsConsistencyTest`、`SkinAuditRegressionTest`）。
4. **何时不要过度抽象**：仅用一次的简单逻辑或强行跨层耦合（例如把 `api/skin` 与 SRE 耦合，或把客户端专用类拉入 common）绝不应抽象复用。

---

## 4. 提交前复用自检

- [ ] 是否优先复用了 L1/L2/L3 已有公开 API / Event，而非拷贝或写侵入式 Mixin？
- [ ] 新增常量/清单是否有单一真相源（或配套一致性单测）？
- [ ] 批量修改同类文件（如多角色 HUD 偏移、语言键、Mixin 注入）后，是否用 `rg`/`ast-grep` 复核无漏网之鱼？
