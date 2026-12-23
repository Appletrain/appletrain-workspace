# Public API Contracts (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/api/java/com/habitrain/core/api/CoreApi.java`、`api/spi/*`、`internal/{CoreLifecycleScope,CoreSpiRegistrar,FailurePolicy}.java`、`src/test/java/com/habitrain/core/api/{ApiLayerDependencyGuardTest,VersionConstantsConsistencyTest,CoreApi24RollbackAndOwnershipTest,GameModeRegistryTest,TaskLifecycleTest,ItemGrantOwnershipTest,ApiValueObjectTest}.java`、`api/spi/CoreSpiWiringTest.java`。

---

## 1. 公开边界分层

仅以下子包对外部模组提供公开兼容承诺（共 257 个源文件，含内部 `api.spi` 19 个）：

| 子包 | 职责 | 典型公开入口 |
| --- | --- | --- |
| `com.habitrain.core.api` | 版本/能力探测、任务、游戏模式、投票、物品回收、休息区状态、效果归属 | `CoreApi`、`TaskRegistry`、`TaskDefinition`、`TaskInstance`、`TaskCategory`、`GameMode`、`GameModeRegistry`、`GameModeIds`、`GameStateProvider`、`WinResult`、`OptionVoteApi`、`ModeMapVoteApi`、`ItemReclaimHelper`、`MatchRestStateApi`、`EffectOwnershipApi` |
| `com.habitrain.core.api.role.v3` | SRE 角色入口的 Core 服务 | `RoleBehaviorBootstrap`、`RoleBindings`、`RoleClientBehaviorBootstrap`、`client.RoleClientBindings` |
| `com.habitrain.core.api.role.v3` | 角色查询、状态、诊断与受管行为（详见 [role-extension-api-v3.md](./role-extension-api-v3.md)） | `RoleExtensionApi`、`RoleCatalogApi`、`RoleVisibilityApi`、`RoleChangeApi`、`RoleForceApi`、`RoleDiagnostics`、`RoleAssignmentProtectionApi`、`SkillTargetGuardApi`、`C2SValidationGuards` 及 `definition`/`behavior`/`state`/`action`/`capability`/`book`/`patch`/`skill`/`client` 子包 |
| `com.habitrain.core.api.scene` | 移动场景 v2/v3 门面、上限常量、值对象、资产编解码与适配器（详见 [scene-and-replay-api.md](./scene-and-replay-api.md)） | `SceneApi`、`SceneMotionApi`、`SceneLimits`、`api.scene.{asset,model,client,compat}.*` |
| `com.habitrain.core.api.match` | 对局阶段、结算事件、回滚事件与回放记录契约 | `MatchPhase`、`MatchStateApi`、`MatchEvents`、`MatchRollbackEvents`、`MatchSettlement`、`api.match.replay.*` |
| `com.habitrain.core.api.item` | 物品绑定、临时绑定和转移限制 | `BoundItemApi` |
| `com.habitrain.core.api.network` | 限速、对局和训练区、已加载方块与距离校验 | `GuardedC2SRegistrar`、`C2SPolicy` |
| `com.habitrain.core.api.menu` | 服务端 ModMenu 门控查询 | `MenuGateApi` |
| `com.habitrain.core.api.client` | 物理客户端专用公开查询与菜单/回放/场景桥接 | `api.client.menu.{MenuGateClientApi,InventoryMenuClientApi}`、`api.client.scene.compat.*`、`api.client.replay.MatchReplayClientApi` |

### 2.2.0 扩展约定

- `BoundItemApi` 在 Core 注册后使用。临时绑定在服务端主线程以主世界游戏刻计时，同一物品多次绑定仅延长有效期，永久绑定优先。服务端统一控制丢弃、容器、收纳袋与偷取。
- 注册 C2S 先声明载荷编解码器，再用 `GuardedC2SRegistrar.register`。每个通道指定每秒速率与 `REQUIRE_ALIVE_IN_MATCH` 或 `ALLOW_IN_PLAY_ZONE`。方块操作必须同时提供坐标提取器和正的距离平方，非空间操作填 0。接收器仍需检查物品、角色、所有权和具体技能条件。
- `RoleInventoryPanelSpec.Registry` 提供头像选择与操作栏。`ClientInputLockApi` 汇总输入限制。`ClientSessionLifecycle` 分发连接初始化、局末、断连、回放进入与退出。异步任务校验连接代次，单机客户端清理须避开服务端状态。

### 明确非公开区域（禁止下游依赖）

- `com.habitrain.core.api.spi.*`：仅作为 Core 内部将实现层注入公开层的唯一桥接通道，**不是**第三方扩展点。
- `com.habitrain.core.internal.*`、`game.*`、`role.*`、`scene.*`、`config.*`、`network.*`、`task.*`、`vote.*`、`client.*`、`mixin.*`、`persist.*`、`misc.*`：均为内部实现包。

---

## 2. `CoreApi` 版本与 19 项能力探测契约

来源：`src/api/java/com/habitrain/core/api/CoreApi.java`，由 `VersionConstantsConsistencyTest` 与 `CoreApi24RollbackAndOwnershipTest` 强守卫：

- **三版本严格分离**：
  - `CoreApi.API_VERSION = "2.7"`（`major.minor`）：仅同大版本发生向后兼容语义能力新增时递增；必须精确等于 `fabric.mod.json` 的 `custom.habitrain_core:api_version`。
  - `CoreApi.ROLE_API_VERSION = "3.0"`（`major.minor`）：必须精确等于 `fabric.mod.json` 的 `custom.habitrain_core:role_api` 与 `RoleExtensionApi.apiVersion()`。
  - `CoreApi.modVersion()`：读取 `FabricLoader` 中的产物版本（单测或未加载时返回 `"unknown"`）；**严禁**下游拿产物版本号判断 API 能力，仅限诊断输出。
- **老核心（<= 2.0.10）兼容探针**：`CoreApi` 引入于 `2.0.11`。下游若需兼容老核心，禁止在入口点或静态字段直接引用 `CoreApi`，须先用 `Class.forName("com.habitrain.core.api.CoreApi", false, classLoader)` 做可失败探测，失败走保守分支（`VersionConstantsConsistencyTest` 守卫 Javadoc）。
- **19 个稳定能力键**（`CoreApi.capabilities()` 只读集合，`capabilityVersions()` 返回实时可用映射；`supports(null)` 及未知键一律 fail-closed 返回 `false`，全部探针外包 `try/catch (Throwable) -> false`）：
  - **纯公开层契约（7 项，类在即 `true`）**：`match.settlement`、`match.events`、`match.rollback`（2.4 新增）、`menu.inventory`（2.5 新增）、`player.sync`（2.6 新增）、`task.registry`、`gamemode.registry`
  - **绑定 SPI 实时装配探针（12 项）**：
    - `role.v3`、`role.v3.override` → `RoleSpi.isInstalled()`
    - `role.visibility` → `CoreSpi.isRoleVisibilityInstalled()`
    - `match.state` → `CoreSpi.isSreRuntimeInstalled()`
    - `match.rest` → `CoreSpi.isRestAreaInstalled()`
    - `menu.gate` → `CoreSpi.isMenuGateInstalled()`
    - `vote.option`、`vote.mode_map` → `CoreSpi.isVoteInstalled()`
    - `scene.motion` → `CoreSpi.isSceneMotionInstalled()`（要求 `RUNTIME && ASSETS && CAPTURE && CONFIG` 四桥全装配）
    - `scene.instances` → `CoreSpi.isSceneInstancesInstalled()`
    - `player.sync.status`（2.7 新增）→ `CoreSpi.isPlayerSyncInstalled()`
    - `effect.ownership`（2.4 新增）→ `CoreSpi.isEffectOwnershipInstalled()`
- **安全敏感能力须直读探针**：`menu.gate`、`match.rest` 等安全门禁不应只在启动期查一次 `supports(...)`，须每次判定读取装配状态，未装配/异常按 fail-closed 处理。
- 角色 API 使用 `role.v3`、`role.v3.override`。升级时同步重编所有使用角色类型的模组，服务端和客户端一并更新。

---

## 3. `api.spi` 与 `CoreLifecycleScope` 装配铁律

来源：`api/spi/{CoreSpi,RoleSpi,CoreLifecycle}.java`、`internal/{CoreLifecycleScope,CoreSpiRegistrar}.java`、`api/spi/CoreSpiWiringTest.java`。

1. **生命周期特权作用域（`CoreLifecycleScope` → `CoreLifecycle`）**：
   - `CoreLifecycle.installProbe(...)` 通过 `StackWalker` 仅允许 `com.habitrain.core.internal.CoreLifecycleScope` 本类在同 `ClassLoader` + 同 `CodeSource URI` 下一次性装配；先赋值后 CAS 防止半装配。
   - `CoreLifecycleScope.run(Runnable)` 可重入（`ThreadLocal<Integer>`），仅白名单核心引导类可调用（`HabiTrainCore`、`LifecycleEventsRegistrar`、`RoleExtensionLifecycleHandler`、`HabiTrainCoreClient`、`RoleClientExtensionHooks`）；非白名单抛 `IllegalStateException`。
   - `CoreLifecycleScope.runUnprivileged(Runnable)` 在执行第三方扩展回调（`register`/`registerClient`）时强制压栈令 `CoreLifecycle.isActive() == false`，防止第三方借调用链特权绕过 `freeze()` 或劫持 SPI 槽位。
2. **唯一公共装配点（`CoreSpiRegistrar.register()`）**：
   - 必须在 `HabiTrainCore#onInitialize()` 的 `CoreLifecycleScope.run(...)` 内执行，且**早于**任何 `GameModeRegistry` / `TaskRegistry` / `RoleExtensionApi` 调用。
   - 公共端装配 `CoreSpi` 全部公共桥（现共 17 桥含 `PlayerSyncBridge`，其中 2 桥为客户端独占：`SceneClientBridge`、`MenuGateClientBridge`）与 `RoleSpi` 8 个服务端懒加载工厂；**严禁**在公共端装配客户端槽位（由 `HabiTrainCoreClient` 独占装配，防止专用服加载客户端类或集成服双装）。
3. **`CoreSpi` vs `RoleSpi` 装配失败策略差异**：
   - `CoreSpi.install*` 统一按「判重 → 判 `CoreLifecycle.isActive()` → 判非 null → apply → 置 `AtomicBoolean`」执行，违规只打 `WARN` 忽略、不抛异常。
   - `RoleSpi.Slot#install` 按同序检查，但违规**直接抛 `IllegalStateException`**；`STATE_CLIENT`/`SCREEN_CLIENT` 返回 `Object` 以避免专用服字节码解析 `@Environment(CLIENT)` 类型。
4. **单测自动装配守卫**：
   - `src/test/resources/junit-platform.properties` 启用 JUnit 扩展自动发现，加载 `RoleSpiTestInstaller` 自动装配测试 SPI。
   - `CoreSpiWiringTest` 反射扫描 `CoreSpi` 全部公共 `*Bridge` 字段，断言 `>= 12`、非 null、非匿名 NOOP。

---

## 4. `ApiLayerDependencyGuardTest` 强制红线

每次 `./gradlew build --no-daemon` 自动执行：

1. **ASM9 零实现层依赖（`apiBytecodeNeverDependsOnImplementationLayers`）**：
   - 扫描 `com/habitrain/core/api/**/*.class`（含内部类/匿名类/Lambda）。
   - 禁止任何字段、方法签名、指令目标或 LDC 字符串常量引用 `com/habitrain/core/` 下除 `com/habitrain/core/api/` 外的实现包。
   - **唯一精确白名单**：仅豁免 `com/habitrain/core/api/spi/CoreLifecycle` 中的字符串常量 `"com/habitrain/core/internal/CoreLifecycleScope"`。
2. **`api.spi` 桥接清单与禁迁回（`apiSpiPackageIsTheOnlyBridgeToImplementation`）**：
   - 校验 `api/spi/` 桥接文件集合完整（含 2.4 新增的 `EffectOwnershipBridge`），且 `api/spi/CoreLifecycleScope.java` **绝不存在**。
3. **禁止公开测试钩子（`apiPackageExposesNoPublicTestHooks`）**：
   - 扫描 `com/habitrain/core/api/**/*.java`，禁止声明 `public static ... (unfreezeForTests|resetTickGuards|clearForTests|...ForTests)(`。此类方法必须保持包私有。

---

## 5. 核心公开类契约与常见误用

### 5.1 `TaskRegistry` / `TaskDefinition` / `TaskInstance` / `TaskCategory`

- **`TaskRegistry`**：`register(...)` 在 `SERVER_STARTED` 冻结后抛 `IllegalStateException`，重复 `fullId` 抛 `IllegalArgumentException`，`null` 抛 `NullPointerException`；`resetLifecycle()` 仅解除 `frozen`（支持单人/局域网二次进存档），不清空已注册定义。`getByGameMode`/`getByCategory` 为注册表视图，不代表派发候选池。
- **`TaskDefinition`**：默认 `category=ALL`、`gameModeId="sre:base"`、`weight=1.0f`、`instinctColor=0xB4C8C8C8`（`int ARGB`，禁 `java.awt.Color`）、`poolEligible=true`（原版 SRE 镜像设 `false`）。`TimeImpact` 已 `@Deprecated(forRemoval=true)` 无运行时效果。
- **`TaskInstance`**：状态机 `ACTIVE | SUCCEEDED | FAILED | CANCELLED` + 稳定 `UUID instanceId`；进入终态冻结修改并 `unbindOwner()`。
  - **发奖红线**：`isFulfilled()` 为兼容遗留标记（失败/取消也返回 `true`）；发奖分支**必须**检查 `isSucceeded() && claimCompletion()`。

### 5.2 `GameMode` / `GameModeRegistry` / `GameModeIds` / `WinResult`

- **`GameModeRegistry`**：
  - **注册键 vs 短 ID**：`register(modId, modeId, mode)` 以 `"modId:modeId"` 为注册键（如 `"habitrain_core:sre:murder"`），而 `GameMode#getId()` 返回短 ID（`"sre:murder"`）；`start(fullId, level)` **必须传注册键**。
  - **启动与停止事务**：校验非重入 → 已注册 → `CoreSpi.isSreGameBlocking`（fail-closed）→ 原生模式走 `startNativeMode` → `reserveMatch` → `onPreStart`/`onStart`（失败回滚 + `onCleanup` + `releaseMatch`）。`stop` 在 `try/finally` 必跑 `onCleanup`、`MatchEvents.ROUND_ENDED` 与 `releaseMatch`。
  - **切勿**用 `GameMode#isActive` 判定大厅状态，统一使用 `MatchStateApi.phase(level)`。
  - 服务端线程调用 `MatchStateApi.round(level)` 查询服务器 UUID、局次序号与维度。投票至结算共享同一键，大厅和非对局维度返回空。`stage(level)` 区分投票、加载、启动、战斗、结算等阶段。`RoleSnapshotId` 仍只表示职业配置版本。
  - 延迟职业操作在调度前捕获 `MatchStateApi.assignment(player)`，完成时通过 `executeIfRunning(server, action)` 重新获取在线玩家。回调必须使用传入的玩家。静默分配、换回同一职业和重新开局均可令旧令牌失效。跨局资产继续按业务键结算。
- **`GameModeIds`**：`BLACKOUT = "habitrain:blackout"`（虽已退役本地停电模式实现，仍保留常量供上游/历史 ID 归一）、`MURDER = "sre:murder"`、`REPAIR = "sre:repair"`、`LOOSE_ENDS = "wathe:loose_ends"`；需区分未知 ID 时用 `canonicalOrEmpty` / `canonicalOrNull`（`canonical` 对 null/空白回落 `"sre:murder"`）。

### 5.3 投票、回收、门控、效果归属与客户端菜单扩展

| 公开类 | 核心契约与上限 | 强制红线 / 常见误用 |
| --- | --- | --- |
| `OptionVoteApi` | 上限：`MAX_OPTIONS=64`、`MAX_ID_LENGTH=64`、`MAX_DISPLAY_NAME_LENGTH=128`、`MAX_TITLE_LENGTH=128`、`MAX_DESCRIPTION_LENGTH=256`；服务端主线程调用 | 保留 `voteId` `"mode"` / `"map"` 一律拒绝；取消/重置必回调 `VoteResult.cancelled(voteId)` |
| `ModeMapVoteApi` | `start`/`cancel`/`isRunning`/`getSnapshot`/`lastFailure`；阶段 `IDLE \| MODE_VOTING \| MAP_VOTING \| SWITCHING_MAP \| STARTING_MODE` | 内部消费 `ModeMapVoteConfig#snapshot()` 冻结副本 |
| `ItemReclaimHelper` | `CUSTOM_DATA` 3 键：`habitrain_grant`、`habitrain_grant_owner`、`habitrain_grant_instance`；扫全背包/装备/副手/合成栏/打开容器/指针/`ExtraSlots`/64m 地面 | 优先用三参 `tagGrantedItem(stack, player, task)` 绑定玩家与 `instanceId`；无 owner 旧标签绝不从共享容器/地面回收 |
| `MatchRestStateApi` | `isResting(@Nullable ServerPlayer)`、`isAvailable()` | `player == null` → `false`；桥接未装配 → `false`；桥接已装配但抛异常 → fail-closed `true`。安全敏感路径须先核对 `isAvailable()` |
| `MenuGateApi` (`api.menu`) | `isBlocked(player[, server])`、`isEnabled()`、`isAllowed(player)` | 专用服未装配或异常时 `isBlocked` fail-closed 返回 `true`；**严禁**用 `!isAllowed(player)` 做拦截判据，永远调用 `isBlocked(...)` |
| `EffectOwnershipApi`（2.4 新增） | `claim`、`release`、`releaseIfClaimed`、`releaseAndRemoveIfOwned`、`isClaimedBy`、`getSources`、`forceClean`、`isAvailable` | 用于多来源药水效果归属协同（由 `EffectOwnershipTracker` 支撑），释放时仅当无人继续声明才移除效果，防止误剥他源效果 |
| `MenuGateClientApi` (`api.client.menu`) | `@Environment(CLIENT)`：`isScreenAllowed()`、`isServerDedicated()` | 仅用于客户端 UI 展示，**不是**安全边界；异常返回 `false` |
| `InventoryMenuClientApi`（2.5 新增，`api.client.menu`） | `@Environment(CLIENT)`：`Entry(id, label, action, visible)`、`registerHubEntry`/`unregisterHubEntry`/`hubEntries`、`registerInGameEntry`/`unregisterInGameEntry`/`inGameEntries` | 供下游模组（如 `habitrain_lottery` 衣柜）向候车大厅票券菜单与局内印章册动态注入入口，杜绝 Core 反向依赖下游 |

---

## 6. Wrong vs Correct

#### Wrong
```java
// 错误 1：用产物版本号判断能力
if (CoreApi.modVersion().compareTo("2.1.1") >= 0) { ... }

// 错误 2：用 !isAllowed 做门控拦截
if (!MenuGateApi.isAllowed(player)) return;

// 错误 3：用 isFulfilled 发奖，或用短 ID 启动模式
if (taskInstance.isFulfilled()) grantReward(player);
GameModeRegistry.start(mode.getId(), level);
```

#### Correct
```java
// 正确 1：按能力键探测，安全敏感路径实时复核装配状态
if (CoreApi.supports("match.rest") && MatchRestStateApi.isAvailable() && MatchRestStateApi.isResting(player)) {
    return;
}

// 正确 2：永远以 isBlocked 作为门控判据
if (MenuGateApi.isBlocked(player, server)) return;

// 正确 3：isSucceeded + 原子认领；start 传完整注册键 modId:modeId
if (taskInstance.isSucceeded() && taskInstance.claimCompletion()) grantReward(player);
GameModeRegistry.start("habitrain_core:sre:murder", level);
```

### 双服数据同步扩展

Core 2.6 公开 `PlayerSyncProvider` 和能力键 `player.sync`。数据所有者用 Fabric 的 `habitrain_core:player_sync` 入口提供唯一分组。后台 `discover` 仅查看世界目录并返回 UUID 和修改毫秒数，`reset` 只为有明确重置语义的偏好生成记录。服务端主线程负责离线检查、读取和提交，适配器须拦截未完成的事务、拒绝损坏的账本并清理缓存。跨文件提交需要可恢复的日志。历史对局按比赛 UUID 去重。禁止将远端字符串作为本地文件名或同步全服配置、权限与待执行的结算队列。

Core 2.7 新增 `PlayerSyncApi.snapshot(server)`。先用 `CoreApi.supports("player.sync.status")` 检查装配。仅返回当前专服的只读状态、配置模式、周期、分组开关与当前配置下上次完成的交换结果。无活动实例、集成服或实例错配时返回空，关闭同步返回 OFF。重试保留上次结果，配置切换清空。Western Cowboy 的 WebBridge 在握手后按连接提供 `playerSync.status` 查询与协商心跳，详见 [网站接入](../../../../mods/train-double-kghua/docs/player-sync/README.md)。展示接口不得开放配置写入、立即同步、玩家副本及认证材料。
