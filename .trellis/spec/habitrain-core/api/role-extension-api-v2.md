# Role Extension API v2 Contracts (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/api/java/com/habitrain/core/api/role/v2/**`、`role/extension/{ProviderRegistrationTransaction,RoleExtensionRegistry}.java`、`src/test/java/com/habitrain/core/api/role/v2/{ProviderRegistrationTransactionTest,RoleExtensionModifyReplaceAliasTest,G10SnapshotContractTest,RoleActionApiTest,RoleStateApiTest,RoleChangeApiTest,RoleWireDeclarationLimitTest,V2Overhaul210Test}.java`。

---

## 1. Fabric 入口点与只读门面红线

- **双 Entrypoint 声明**：
  - 通用/服务端扩展：`habitrain:role_extensions` → `RoleExtensionEntrypoint#register(RoleExtensionRegistrar)` + `default boolean requiresClient()`（默认 `false`；仅当客户端必须安装对应扩展时覆写返回 `true`，握手门控据此对未装客户端扩展的玩家 fail-closed 拦截角色动作）。
  - 物理客户端扩展：`habitrain:role_client_extensions` → `RoleClientExtensionEntrypoint#register(RoleClientExtensionRegistrar)`（仅物理客户端加载）。
- **禁止通过门面直写**：
  - `RoleExtensionApi.instance().registrar()` 返回只读壳，**所有写方法抛 `IllegalStateException`**。
  - `RoleClientExtensionApi.instance()` 上的旧写形方法全部 `@Deprecated` 且抛 `UnsupportedOperationException`。
  - 一切注册（`ADD` / `MODIFY` / `REPLACE` / `ALIAS` / hooks / state / action / voice / chat / 客户端表现）只能在 entrypoint 回调入参 `registrar` 上执行；禁止 provider 直接调用上游 `TMMRoles.registerRole(...)` 或 `Harpymodloader.FORCED_MODDED_ROLE`。

---

## 2. 注册事务、命名空间、冲突与延迟校验矩阵

### 2.1 原子事务与整批回滚

- 每个 provider 的 `register(registrar)` 在 `CoreLifecycleScope.runUnprivileged()`（剥离核心特权）与独立 `ProviderRegistrationTransaction` 中执行：
  1. staging 阶段**不触碰** `TMMRoles`。
  2. `commit()` 先预检全部 `ADD` 及 `NEW_ID_WITH_ALIAS` 的 `REPLACE` ID 是否与 `TMMRoles` 冲突，再对 5 个角色注册表 + `TMMRoles.ROLES` / `CACHE.MAFIA_ROLES` / `COMPONENT_KEYS` 拍事务快照。
  3. 任意阶段抛 `RuntimeException` 或 `Error` 时全量回滚，零部分残留，且不影响其他 provider。
- **高危陷阱**：任何 Builder（`RoleStateSpec`、`RoleActionSpec`、`RolePatch`、`RoleDefinition`、`RoleReplacement`）在 `build()` 抛 `IllegalStateException` 会直接中止整个 provider 事务并整批回滚，`RoleDiagnostics` **不会**留下 `INVALID` 诊断行。

### 2.2 命名空间、`entryKey` 与确定性 `entryId`

- `RoleKey`：`of(ns, path)`、`tryParse(str)`、`parse(str)` 均执行 `trim + toLowerCase(Locale.ROOT)`；`of(ResourceLocation)` 保持原样。
- **命名空间所有权**：`ADD` 角色 ID、`NEW_ID_WITH_ALIAS` 替换角色 ID、`ALIAS.to()`、`state` ID、`action` ID、`voice` ID、`chat` ID 的 namespace **必须精确等于 `providerId`**，否则 `IllegalArgumentException`。
- **替换 ID 规则**：
  - `KEEP_CANONICAL_ID`（旧别名 `PRESERVE_TARGET_ID` 已弃用）：replacement ID 必须等于 `target`。
  - `NEW_ID_WITH_ALIAS`：replacement ID 必须不等于 `target` 且归属 `providerId`。
- **`entryKey` 与确定性 `entryId`**（同 provider 内重复 `entryId` 抛 `IllegalArgumentException`）：
  - `MODIFY` / `REPLACE`：`provider + "$" + (entryKey != null ? entryKey : target.path()) + "@" + target`
  - `ALIAS`：`provider + "$" + from + "->" + to`
  - `Hooks`：`provider + "$hooks:" + role + "#" + (++hookSeq)`
  - `State` / `Action` / `Voice` / `Chat`：`spec.id().toString()`
- **`MODIFY` 确定性折叠顺序**：`PatchPriority`（`EARLY(-100) < NORMAL(0) < LATE(100)`）→ `providerId` 字典序 → `entryKey` 字典序。

### 2.3 延迟校验与错误矩阵（`onInitialize` 不可调用 `TMMRoles.getRole(...)` 做 fail-fast）

| 场景 | 触发时机 | 行为与结果 |
| --- | --- | --- |
| `ALIAS`（含 `NEW_ID_WITH_ALIAS`）成环 | `freeze()` | 抛 `IllegalStateException` |
| `NEW_ID_WITH_ALIAS` 替换 ID 与 `ADD` ID 冲突 | `freeze()` | 抛 `IllegalStateException` |
| `MODIFY`/`REPLACE` 目标不存在，或 `ALIAS.to()` 不存在 | 重建 / 编译 | **不抛异常**，标记 `EntryStatus.INVALID` 并记录 `WARN` |
| `ALIAS.from()` 不存在 | 重建 / 编译 | **合法**（用于兼容迁移已移除的旧角色 ID） |
| 多 `REPLACE` 指向同一 target（不同 `entryKey`）或多 `ALIAS` 抢占同一 `from` | 重建 / 编译 | **不抛异常**，全部入库并标 `EntryStatus.CONFLICT`，**均不生效**（绝不依赖加载顺序），直到仅剩 1 项启用或配置 `conflictWinner`（`<target>#replace` / `<from>#alias`） |

---

## 3. 核心只读门面、2.1.x 新增护栏与三槽位快照

### 3.1 核心服务入口

- **`RoleExtensionApi`**（`apiVersion() == "2.0"`）：`instance()`、`supports(RoleCapabilityKey)`、`loadProviders()`。
- **`RoleCatalogApi`**：`find(RoleKey)`、`canonicalize(ResourceLocation)`、`effectiveRoles([RoleQuery])`、`resolve(SRERole)`、`resolveStored(String)`、`isActive`/`isReplaced`/`isModified`/`isAdded`、`snapshot()`、`restore(RoleSnapshotId, RoleKey)`、`currentSnapshot()`、`roundSnapshot()`、`lastEndedSnapshot()`（三者均为抽象方法，实现必须覆写）。
  - **`RoleQuery`**：维度间 AND、集合内 OR；`LOTTERY_CARD`/`SELF_SELECT` 自动排除 `otherModeRole`。
- **`RoleVisibilityApi`**：静态门面 `resolve(SRERole)`、`isVisible(SRERole)`、`filterVisible(Collection<SRERole>)`（按解析后 `identifier` 去重防替换体重复计入）、`isAvailable()`；`habitrain-lottery` 的 `RolePoolVisibility` 必须通过本 API 过滤角色池。
- **`RoleChangeApi`**：`assign`、`transform(player, role, cause[, options])`、`remove`、`current(@Nullable player)`、`history(player)`；`onLost` 钩子严格先于 `ResetCause.ROLE_LOST` 执行。
- **`RoleForceApi`**：`queueExact`、`queueFaction`、`queueRoleType(player, int | RoleAssignmentType)`（`CIVILIAN(1), NEUTRAL(2), KILLER_NEUTRAL(3), KILLER(4), VIGILANTE(5)`）、`isQueued`、`clear`。
- **`RoleDiagnostics`**：`report()`、`entries()`、`aliases()`、`snapshotInfo()`；`DiagnosticStatus` 含 `ACTIVE | DISABLED | INVALID | CONFLICT | LEGACY_UNMANAGED | HOOK_CIRCUIT_BROKEN`。

### 3.2 `2.1.x` 新增公共安全与保护门面（`V2Overhaul210Test` 守卫）

- **`SkillTargetGuardApi`**（v2.1.0 新增）：
  - 统一注册服务端与客户端技能目标免疫守卫：`registerServerGuard`、`registerClientUuidGuard`、`registerClientEntityGuard`。
  - 底层由 `SkillTargetGuardServerMixin`（11 个内部 Mixin）与 `SkillTargetGuardClientMixin`（2 个内部 Mixin）执行拦截。
  - **非定向/自施放技能防误吞规则**（`8e97218` 修复）：当 `RoleSkill.beginUse` 准星碰巧扫过被保护/休息区目标而触发拦截时，若该技能属于非定向/自施放技能（非 `withTarget()` 且非 `EXAMPLER`/`IMITATOR`），必须以 `target = null` 重新派发，既不暴露被保护目标也不吞掉玩家自身技能。
- **`C2SValidationGuards`**（v2.1.0 新增）：
  - 共享服务端权威 C2S 校验助手：`allowRateLimited`、`isAliveSurvivalParticipant`、`requireReachableBlockEntity`（委托上游 `ServerPacketPreconditions` / `GameUtils`）。
- **`RoleAssignmentProtectionApi`**：
  - 提供单局角色分配期（`OnGamePlayerRolesConfirm`）按玩家 UUID 的防覆盖保护，在 `GameInitializeEvent` / `OnGameStarted` / `OnGameTrueStarted` / `OnGameEnd` / `SERVER_STOPPING` 自动清空。

### 3.3 快照与归档纯数据契约（`G10SnapshotContractTest`）

- **流转语义**：`lobby` → `beginRound()` 冻结为 `round` → 局中改配置编译进 `pending` → `endRound()` 清空 `round` 并保留 `lastEnded`（`current()` 在 `activatePending()` 前仍指向 `lastEnded`，确保下游 `OnGameEnd` 读到刚结束对局的目录）→ `activatePending()` 清空 `lastEnded` 并把 `pending` 晋升为 `lobby`。
- **归档隔离**：`RoleSnapshot#withoutRuntimeHandles()` 剥离所有活 `SRERole` 句柄与 `CompiledModifyOverlay`，归档视图中 `EffectiveRole#role()` 可为 `null`。
- **版本与 `restore`**：`RoleSnapshotVersions.nextPublished()` 每次唯一递增且永不为 `TEMP`；`restore(unknownOrTempId, key)` **必须**返回 `Optional.empty()`，严禁回退 `current()`。

---

## 4. Definition / Behavior / State / Action / Capability / Client 契约

普通职业可复制 [MinimalRole](../../../../mods/habitrain-core/src/roleExample/java/example/MinimalRole.java)。使用 `RoleExtensionRegistrar.declare` 和 `RoleSkillSpec.self` 声明自施放技能，处理器成功才进入冷却。样例仅需要 Core API 和游戏类型，`compileRoleExample` 排除 SRE，`verifyRoleExample` 检查发行包隔离。Core 本身仍用 SRE `:dev`。

自定义原生子类可用 `RoleDefinition.builderFromRole(role).skill(...).build()` 继承原有阵营与生成配置。Core 在公共初始化和服务端冻结时按角色 ID 发布同一组声明。禁止在 `onCommitted` 再注册技能。服务端无同步的 PLAYER 临时状态允许按引用更新，退出回调先恢复实体再释放状态，手动清理须传玩家、职业及 `ResetCause.ROLE_LOST`。

### 4.1 Definition / Patch / Book

- `RoleDefinition` 必填：`key`、`presentation`、`faction`、`spawn`、`compatibility`、`maxSprintTime >= 0`；可选 `roleFactory` 返回的 `SRERole` ID 必须等于 `key`。
- `RoleCompatibilityProfile`：`occupiedRoleCount < 1` 静默钳为 `1`；未显式调用 `canPickUpRevolver(...)` 时保留上游构造默认。
- `RolePatch` 至少包含一个字段变更（空 patch `build()` 抛 `IllegalStateException`）；支持 `api.role.v2.patch.*`（`ColorPatch`、`DefaultItemsPatch`、`FlagsPatch`、`NamePatch`、`RoleTextPatch`、`ShopPatch`、`ShopTransform`、`SpawnInfoPatch`、`WinConditionHook`）与 `RoleSkillPatch`、`RoleBookPatch`。

### 4.2 Behavior（Hooks & WinPatch）

- `Decision`：`PASS | ALLOW | DENY`；安全门控 `merge` 规则 `DENY > ALLOW > PASS`，能力授予 `mergeAllowWins` 规则 `ALLOW > DENY > PASS`。
- `RoleScope`：`HOLDER | KILLER | VICTIM | TARGET | ANY_ACTIVE_HOLDER | ROUND_PRESENT | GLOBAL_WHILE_ENABLED`（后者运行时受 `presentInRound && snapshot.allowGlobalHooks()` 门控）。
- 8 组钩子：`RoleLifecycleHooks`、`RoleCombatHooks`、`RoleInteractionHooks`（首个非 `PASS` 消费）、`RoleShopHooks`、`RoleTaskHooks`、`RoleMeetingHooks`、`RoleWinHooks`、`RoleTickHooks`。
- `WinPatch`：`NO_CHANGE | ADD_WINNER | REMOVE_WINNER | REPLACE_WINNERS | DECLARE_FACTION_WIN | DECLARE_CUSTOM`；在 `NO_CHANGE` 累加器上 `REMOVE_WINNER` 保持 `NO_CHANGE`。

### 4.3 State（`api.role.v2.state.*`）

- `RoleStateSpec<T>`：`MAX_SYNC_BYTES = 65_536`；默认 `scope=PLAYER, persistence=ROUND, sync=NONE, dataVersion=1, maxSerializedBytes=256`。
- **`build()` 强校验矩阵**（违规抛 `IllegalStateException` 并回滚整批 provider）：
  - `SyncPolicy.OWNER` 仅允许 `StateScope.PLAYER`。
  - `StateScope.ROUND` 禁止配 `Persistence.WORLD` / `PERMANENT`。
  - `Persistence.WORLD`/`PERMANENT` 或 `sync != NONE` 必须提供 `Codec<T>` 且 `maxSerializedBytes >= 1`。
  - `sync != NONE && sync != SERVER_ONLY` 时 `maxSerializedBytes <= 65_536`（`RoleWireDeclarationLimitTest` 守卫）。
  - `migrate(...)` 必须从 `v1` 连续覆盖到 `dataVersion - 1`。
- **`RoleStateApi`**：`get(...)` 对未注册 key 抛 `IllegalArgumentException`（宽松版用 `getOrNull`）；对 `WORLD`/`ROUND` 必须使用带 `worldKey` 的三参重载；条目禁用期间值保留但读返默认、写/同步为 no-op。

### 4.4 Action（`api.role.v2.action.*`）

- `RoleActionSpec`：`MAX_PAYLOAD_BYTES = 65_536`（默认 `maxBytes=256, ratePerSecond=5, cooldownTicks=0, requireCurrentRole=true, requireAlive=true, direction=C2S, targetDecoder=NONE`）；非 `S2C` 必须绑定 `handler`。
- **目标解码与校验矩阵**：
  - `requireTargetAlive`：仅允许 `PLAYER_UUID`。
  - `requireLineOfSight`：允许 `PLAYER_UUID` 与 `ENTITY_ID`（拒绝 `NONE`/`BLOCK_POS`），运行时对两者均校验 `hasLineOfSight`。
  - `maxDistance > 0`：允许 `PLAYER_UUID`、`BLOCK_POS`、`ENTITY_ID`（拒绝 `NONE`）；`BLOCK_POS` 即使 `maxDistance == 0` 运行时仍强制 `64.0` 格上限 + 建筑高度 + `isLoaded`。
  - `ENTITY_ID <= 0` 在运行时返回 `RoleActionReason.TARGET` 拒绝。
- `RoleActionReason` 18 枚举项：`OK, UNKNOWN, WRONG_ROLE, WRONG_DIRECTION, TOO_LARGE, RATE, COOLDOWN, DEAD, HANDLER, RANGE, LINE_OF_SIGHT, REPLAY, STALE, TARGET, TIMEOUT, DISCONNECTED, HANDSHAKE, CONFIG_DISABLED`。
  - 扣费语义：`COOLDOWN` / `CONFIG_DISABLED` 拒绝**不消耗** `ratePerSecond` 配额；`HANDLER` 拒绝**会消耗**配额。

### 4.5 Capability 与无 `@Environment(CLIENT)` 的客户端公开门面

- **`RoleCapabilityApi`**：`status`/`supports` 对 `AVAILABLE` 和 `DEGRADED` 返回 `true`；语音 `setGroup`/`groupOf` 为本局临时分组（断线清该玩家、局终全清）；chat `muteReceive` 仍属 experimental。
- **三个客户端公开门面均刻意不加 `@Environment(EnvType.CLIENT)`**（避免专用服在类解析期崩溃），在非物理客户端调用 `instance()` 快失败抛 `IllegalStateException`：
  1. **`RoleStateClientApi`**：`read(key, scope, worldKey, owner)` 仅读已提交同步镜像、不做客户端迁移；返回 `RoleStateClientValue<T>`（`PRESENT | MISSING | UNKNOWN_SCHEMA | SCHEMA_MISMATCH | DECODE_FAILED`）。
  2. **`RoleActionClientApi`**：按 `(actionId, sequence)` 追踪回调；`clear()` 清空在途 pending 请求但**严禁**清除 `pushListeners`。
  3. **`RoleScreenClientApi`**：支持 `PLAYER_PICK | CONFIRM | LIST`；打开成功后回调至多触发一次（含 Esc/顶替/断线取消）。
