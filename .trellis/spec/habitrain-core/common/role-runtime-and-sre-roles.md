# Role v2 Runtime, Built-in Roles, Modes & Rest Area (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/java/com/habitrain/core/role/**`、`game/sre/{role,modifier,mode,rest}/**`、`mixin/rest/RestAreaServerPlayerMixin.java`、`src/test/java/com/habitrain/core/role/**`、`src/test/java/com/habitrain/core/game/sre/**`。

---

## 1. 角色扩展 v2 运行时数据流（`com.habitrain.core.role.*`）

核心管线：**`extension`（事务注册/基线/覆盖）→ `snapshot`（编译与 4 槽切换）→ `catalog`（有效目录查询）→ `behavior` / `action` / `capability` / `state` / `change` / `config` / `diag` / `force` / `legacy` / `book`**。

### 1.1 可逆覆盖与延迟关系链接（`role/extension/`）
- `RoleExtensionServiceImpl.install()` 将现有 `RoleExtensionApi.instance()` 安装为 SRE 的 `RoleCatalogBridgeSpi` 桥。其 `SreRoleCatalog` 实现接管名称、长短描述、初始道具、商店、皮肤、可见池与分配查询。按当前角色实例读取覆盖，避免把同一 ID 的旧对象和替换对象混为一谈。初始道具返回 `null` 会沿用上游默认值，空列表表示明确清空。
- 安装前的 `TMMRoles.ROLES` 登记到 `LegacyRoleScan`，来源标为 `pre-bootstrap`。后续从 `onLegacyRoleRegisterAttempt` 捕获来源，保留旧附属包的直接注册入口。
- `RoleBaselineStore` 按对象身份只捕获一次上游 `SRERole` 原始基线。
- `RoleRuntimeOverlayApplier` 的 `relationResolver` 在 `onInitialize()` 绑定；**`freeze()` 与编译 `pending` 快照期间绝不改写关系图**，仅在 `activate(snapshot)` 时执行：`restoreAll()` → `captureRelationGraphForSnapshot` → `linkActiveRelations()` → 逐角色 `materialize()` → `SreRoleRefreshService.refreshServer`。
- `compileReplacements` 通过 `replacementCompileCache` 保持替换角色对象同一性。

### 1.2 四槽位快照状态机与局内热改安全（`role/snapshot/`）
- 4 个槽位：`lobby`、`round`（开局锁定，局内不可变）、`settlement`（`lastEnded()`）、`pending`（局中改配置排队，下局生效）；`current()` 优先级 `round > settlement > lobby`。
- **局内热改保护**：若 `round != null || lastEnded() != null`，先冻结本局 manifest，重算条目入 `pending` 且**不广播**新 snapshot/manifest，避免破坏局内客户端握手与 HUD。
- **自动切换时机**：`OnGameStarted` 晋升 `pending` 并锁 `round`；`MatchEventBridge.CLEANUP` 切 `settlement` 并调度下一 `END_SERVER_TICK` 晋升 `pending` 为 `lobby` 并重播。

### 1.3 状态存储、原子同步与 `ROLE-RT-13`（`role/state/`）
- `Persistence.NONE/ROUND` 存内存；`WORLD/PERMANENT` 经 `Codec`（`JsonOps` + `maxSerializedBytes`）写入 `CcaRoleStateStore`：
  - `PLAYER` → `HabiRolePlayerStateComponent`（`RespawnCopyStrategy.ALWAYS_COPY`）
  - `WORLD` → `HabiRoleWorldStateComponent`
  - `ROUND` → `HabiRoleRoundStateStore`
- 版本迁移失败保留原始字节并标 `DATA_MIGRATION_REQUIRED`；`serverStop()` 仅清 transient 与 round 桶，不抹除持久化数据。
- 全量重同步走原子批协议 `snapshotBegin → snapshotValue* → snapshotEnd`（失败发 `snapshotCancelled` 保旧镜像）；删槽发 `removed` 墓碑。

### 1.4 行为、12 步 Action 校验与 11 阶段变更事务
- **Behavior（`RoleEventDispatcher` / `RoleHookRegistry`）**：每类上游事件仅注 1 个全局监听；每 `(role, hookType, provider, entry)` 独立熔断器（连续 5 次异常熔断，开局/换快照复位）；`AllowGameEnd` 唯一监听点走 `foldWin()` 写 `SREGameRoundEndComponent`（`WinFoldOwnershipTest`）。
- **Action 12 步校验链（`RoleActionServiceImpl`，严格按序）**：
  1. `RoleHandshakeGate`（fail-closed）→ 2. 存在性 → 3. 快照启用 → 4. 方向非 `S2C` → 5. `maxBytes` → 6. 序号滑窗防重放/过期（`STALE_BEHIND = 64`）→ 7. 角色匹配 → 8. 存活参与 → 9. 目标解码（`PLAYER_UUID`/`BLOCK_POS`/`ENTITY_ID > 0`）+ 同维 + 目标存活 + 距离（`BLOCK_POS` 默限 64 格 + 建筑高度 + `isLoaded`）+ 视线 → 10. 冷却（拒绝不扣限流）→ 11. 频率限流（**先扣配额再调 handler**）→ 12. 执行 handler（仅成功扣冷却与记序号）。
- **Change 11 阶段事务（`RoleChangeTransaction`）**：`CANONICALIZE → VALIDATE → CAPTURE → BEFORE_LOST → UPDATE_SRE → UPDATE_MODE → INIT_NEW → COMMIT_OLD → WRITE_HISTORY → AFTER_ASSIGNED → SYNC_CLIENT`；`inFlightPlayers` 拒绝单玩家重入；回滚恢复 SRE 角色与 `RoleStateServiceImpl` 事务。

---

## 2. 14 个 CCA 组件、16 个内置职业与七美德

### 2.1 14 个 CCA 组件（`game/sre/role/HabiComponents.java`）
- **12 个玩家局内组件（`RespawnCopyStrategy.NEVER_COPY`）**：`apple_shop`、`crime_scapegoat`、`flower_girl`、`swift_wind`、`mime_killer`、`sin_pride`、`sin_envy`、`sin_wrath`、`sin_greed`、`sin_gluttony`、`sin_lust`、`sin_sloth`。
- **1 个玩家持久组件（`RespawnCopyStrategy.ALWAYS_COPY`）**：`role_state_player`（`HabiRolePlayerStateComponent`）。
- **1 个世界持久组件**：`role_state_world`（`HabiRoleWorldStateComponent`）。
- **同局重连恢复契约**：`JOIN` 调 `clearLeftoverRoundStateOnJoin(player)` 按 `HabiRoundSession.currentRoundId` 清理历史残局，并对同局活跃角色按需恢复 `AppleShop`、`Sloth`、`Greed`、`Wrath`、`FlowerGirl`、`Lust` 状态。

### 2.2 16 个内置职业（`CoreRoleExtensionProvider` / `HabiRoles` / `SevenSins`）
- **9 个投稿职业**：
  - 好人（6）：`crime_scapegoat`（>=10 人）、`flower_girl`（花束/赠花 30s）、`mike`（改代码 120s）、`snake_fruit`（专属商店）、`idiot`（`IdiotContent.EGG`）、`doll_tailor`（缝制人偶 `TailorDollEntity`）。
  - 杀手（2）：`swift_wind`（冲刺 20s + Shift 烟雾 120s）、`mime_killer`（>=12 人，默剧禁言 30s）。
  - 杀手方中立（1）：`drone_operator`（`KILLER_INSTINCT`，无人机终端与电池，`DroneOperatorService`）。
- **7 个七宗罪**（全连接双向互斥 `wireOpposingClique`）：
  - 杀手：`sin_envy`；杀手方中立：`sin_wrath`；好人：`sin_gluttony`；独立中立：`sin_pride`、`sin_greed`（`GreedPouchItem`）、`sin_lust`（`LustPolicy.MIN_PLAYERS`）、`sin_sloth`（嗜睡 30s）。
  - 贪婪收纳和收藏计数共用 `GreedPouchItem.canStore`。记者便签的文字保存在玩家的 `SREPlayerNoteComponent` 中，普通便签（`trainmurdermystery:note`、`wathe:note`）无需盗窃标记即可入袋。尊名便签和巨大便签也继承 `NoteItem`，不适用此例外。
- `MatchLifecycleHooks` 通过 `SETTLEMENT_ORDER` 把色欲排在其他玩家之后，`AFTER_WIN_STATS` 先应用待处理的胜负补判，再通知 `MatchEventBridge`。`PENALTY_HANDLED`、`PENALTY_CLEARED` 和 `AFTER_REVIVE` 分别衔接色欲死亡惩罚、管理员清除和复活逻辑。
- 色欲遮蔽使用 `habitrain_core:lust_identity_hidden`，死亡序号仅在服务端记录。进入休息区、重连、切换镜头和重新判罚保留本次死亡的豁免。真正复活后再死亡才递增序号。角色变化、离线、重连与复活触发更新，每刻扫描继续核对，局末记录 `recoveredDeaths` 和 `repairedFlags`。上游计时、镜头和其他来源独立解除。
- **四大硬约束**：
  1. 11 个带 CCA `componentKey` 的角色必须调用 `disableUpstreamAutoReset`（`setAutoReset(false)`，`CoreRoleAutoResetRegressionTest` 守卫），防止上游 `RoleMethodDispatcher.onInit` 与 v2 `onAssigned` 双重 `init()`。
  2. `SevenSinsMutex`（挂 `OnGamePlayerRolesConfirm`）：每局最多 1 名七宗罪（强指角色优先，尊重 `RoleAssignmentProtectionApi`）；降级替换 `fallbackNonSin` 从 v2 `RoleCatalogConsumer.visiblePool()` 选同阵营非七宗罪角色，**严禁**回退 `TMMRoles.LOOSE_END`。
  3. 角色等价判断统一使用 `HabiRoles.isHabiRole` / `sameRole`（经目录 canonicalize，耐受 `REPLACE`），**禁止**用上游角色实例 `==`。
  4. 专属商店必须覆写 `SRERole#getShopEntries()`，绝不可只写 `ShopContent.customEntries`。

### 2.3 七美德修饰符（`game/sre/modifier/`）
- 注册 6 个新美德：`virtue_humility`(max 3)、`virtue_mercy`(max 2, `civilianOnly=true`)、`virtue_patience`(max 3)、`virtue_diligence`(max 3)、`virtue_temperance`(max 2)、`virtue_chastity`(max 2) + 非抽取词条 `lust_charmed`(max 0, chance 0)；**关联上游 `TraitorAndModifiers.GENEROUS`**，绝不重复注册。
- **单美德互斥**：`ModifierAssigned` 监听到任意美德（含慷慨）时剥除该玩家其余美德；宽容在 `ModifierAssigned` 与 `OnGameTrueStarted` 双重剥除非好人阵营。
- **谦逊提示通道**（`8e97218`）：`HumilityVirtue.onTaskComplete` 将感谢消息发送到聊天栏（`displayClientMessage(..., false)`），不再发至 actionbar，避免与 HUD 冲突。
- **网络隐私过滤（`PrivateModifierSync`）**：将 `virtue_mercy` 与 `lust_charmed` 的同步 NBT 限制为仅本人与同维附身旁观者可见。

---

## 3. 模式桥接、维修模式与淘汰休息区

### 3.1 模式桥接与维修模式（`game/sre/mode/`）
- Core 注册 `habitrain_core:sre:murder`（`SREMurderMode`）；已退役 `BlackoutMode` 不存在于打包产物中（`RemovedModePackagingTest` 守卫）。
- `SREOriginalModeBridge` 封装的代理模式必须继承 `AbstractGameMode`，严禁继承 `SREGameModeBase`（防重复注册任务镜像与语音钩子）。
- `RepairModeManager`：OP2 创造模式地图维护；通过 `PlayerParticipationFilter.registerExclusion` 排除对局参与、锁定地图离开投票池，并将待恢复背包/游戏模式持久化到 `<world>/habitrain_repair_pending_restores.dat` 以应对断线/重启。SRE 在初始化、队伍分配、世界 tick、玩家重置与局后恢复时查询同一排除条件。

### 3.2 淘汰休息区与上游复活握手（`game/sre/rest/EliminatedRestAreaService.java`、`mixin/rest/RestAreaServerPlayerMixin.java`）
- **状态隔离**：`ELIMINATED_PLAYERS` 跨断线保留至局终或上游复活；`RESTING_MATCH_LEVELS` **断线即清**（重连若对局仍运行则送回对局维度旁观点，不自动进休息区）。
- **防走私与技能封印**：`/rest`（10t 冷却，Refugee 复活窗口禁止进入）传至主世界 post-game spawn 切 `ADVENTURE` 前暂存清空背包/指针/`ExtraSlots`/药水，并施加短时续期 `ModEffects.SKILL_BANED`（防崩服永久封技）。
- **出界豁免与复活协作（不覆写 `ServerPlayer#isSpectator()`）**：
  - 挂接 `AllowSpectatorPlayerInAreas.EVENT` 豁免 SRE 的 `limitSpectatorPlayer`；
  - `RestAreaServerPlayerMixin` 拦截 `ServerPlayer#setGameMode` 的 `HEAD`/`RETURN` 完成装备恢复、回传对局维度与 `LustRestrictionService.onRevival` 协同；
  - `MatchLifecycleHooks` 将 `PlayerEliminationEvents.IS_RESTING` 绑定到服务端休息区状态和客户端同步名单。SRE 用它阻止休息中玩家作为受害者或攻击者参与击杀，并在存活、淘汰与旁观查询中保持一致。对原版攻击入口的防护仍由主清单的 `RestAreaAttackMixin`、`RestAreaAttackActionMixin` 执行。
  - 显式复活走 `BEFORE_REVIVE` 的 `prepareUpstreamRevival` 与 `onExplicitUpstreamRevival`，完成后由 `AFTER_REVIVE` 通知 `LustRestrictionService`。测试应同时覆盖直接切模式和两种上游复活入口。
