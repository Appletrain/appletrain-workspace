# Architecture & Lifecycle (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/java/com/habitrain/core/{HabiTrainCore,LifecycleEventsRegistrar,LifecycleCleanup,ModTickHandler}.java`、`task/GameLifecycleHandler.java`、`src/main/resources/fabric.mod.json`、`src/test/java/com/habitrain/core/{LifecycleCleanupTest,game/GameLifecycleG1Test}.java`。

---

## 1. 包职责划分（`com.habitrain.core`）

| 包 | 职责 |
| --- | --- |
| `api/` | 位于 `src/api/java/com/habitrain/core/api/` 的公开稳定契约（API `2.5` / Role API `3.0`），受 `ApiLayerDependencyGuardTest` 保护，见 [../api/index.md](../api/index.md) |
| `internal/` | 内部特权边界：`CoreLifecycleScope`、`CoreSpiRegistrar`、`FailurePolicy`、`ServerFileTasks`（16 容量单线程后台文件队列） |
| `game/sre/` | SRE 模式桥接（`mode/`）、16 个内置职业与 14 个 CCA（`role/`）、七美德修饰符（`modifier/`）、地图/维修（`map/`）、对局/MVP（`match/`）、回放录制/归档/热冷分层与 `HBRC v1`（`replay/`）、淘汰休息区（`rest/`）、环境/天气（`environment/`）、语音群组（`voice/`）、服务端 Mixin（`mixin/`） |
| `role/` | 角色扩展 v3 运行时：`extension/`、`snapshot/`、`catalog/`、`behavior/`、`action/`、`capability/`、`state/`、`change/`、`config/`、`diag/`、`force/`、`book/`、`client/` |
| `scene/` | 移动外景与结算展板：`server/`、`network/`、`replay/`、`client/`、`block/`、`item/`、`compat/` |
| `task/` | 自定义任务引擎：`TaskManager`、`TaskPoolBuilder`、`GameLifecycleHandler`、背包搜索与 `SlownessReapplyManager` |
| `vote/` | 通用投票 `OptionVoteManager`、两阶段模式/地图投票 `ModeMapVoteOrchestrator`、`MapVoteProfileStore`、`MapFileMonitor` |
| `config/` | 主配置 `ConfigManager`/`ConfigStore`、门控 `MenuGateService`、草稿补丁 `ConfigPatch`、`ShaderRuleRevalidation` |
| `network/` | `CustomPacketPayload` + `StreamCodec` 定义（显式 UTF-8）、`C2SRateLimiter`、`ConfigSubmissionService`、`network/replay/` |
| `client/` | 物理客户端专属代码（客户端 Mixin、配置中心、车票背包、动效启动/三幕进服、无人机/人偶裁缝），严禁被 common/server 直接加载 |
| `mixin/` | 受管包外的 `HabiMixinPlugin`，以及 `mixin/rest/` 下的玩家状态与玩家信息包改写 |
| `persist/` / `misc/` | `AtomicJsonFiles`（分段锁 + fsync + `.bak` 原子写盘）、`EffectOwnershipTracker`/`EffectOwnershipBridgeImpl`、`FakePlayerGuards` |

> 历史提示：早期文档中的 `betel/`、`game/blackout/` 与 `assets/habitrain_taskapi/` 均已从源码移除；唯一资源根是 `src/main/resources/assets/habitrain_core/`（另加仓库根目录 `assets/starrailexpress/` 上游语言覆写）。

---

## 2. Fabric Entrypoints 与 `HabiTrainCore#onInitialize()` 五阶段顺序

`fabric.mod.json` 声明 7 类入口（9 个类），包括 `main`（`HabiTrainCore`）、`client`（`HabiTrainCoreClient`）、`modmenu`（`ModMenuIntegration`）、`cardinal-components`（`HabiComponents`，14 个组件）、`voicechat`（`SlothVoicePlugin`、`RoleVoiceCapabilityPlugin`、`ReplayVoicePlugin`）、`sre:role_bootstrap`（`CoreRoleExtensionProvider`）和 `sre:role_client_bootstrap`（`CoreRoleController`）。

Core 2.2.0 已移除 `HabiUpstreamUiMixinCanceller` 和对应的 `mixinsquared` 入口。客户端由 `HabiTrainCoreClient` 调用 `ClientUiFeatureFlags.setBuiltinIntroOverlayEnabled(false)` 关闭 SRE 默认介绍层。专用服不初始化客户端入口。

`HabiTrainCore#onInitialize()` 的先后顺序为硬依赖，**禁止随意重排**：

1. **配置与 SPI 装配**：
   - `ConfigManager.getInstance().load()` → `CoreLifecycleScope.run(CoreSpiRegistrar::register)`（必须在任何 `GameModeRegistry`/`TaskRegistry`/`RoleExtensionApi` 之前）→ `RoleVoiceAdapterBinding.markCoreReady()`（补齐早于主入口加载的 voicechat 插件）→ `MenuGateService.load()` → `RoleExtensionConfigService.INSTANCE.load()` → `KnifeDurabilityToggleService.register()`。
2. **游戏模式注册（早于 `SERVER_STARTED` 冻结）**：
   - 注册 `habitrain_core:sre:murder`（`SREMurderMode`）及代理桥接。
3. **角色扩展 v3 平台装配（严格早于 `HabiRoles.init()`）**：
   - `RoleExtensionRegistry.init()` → `RoleExtensionServiceImpl.install()`（角色目录与技能目标守卫）→ `MatchLifecycleHooks.register()` → `SREPlayerTaskComponent.installGenerationPolicy(new CoreTaskGeneration())` → `CoreLifecycleScope.run(() -> roleService.bootstrap())` → 绑定 `RoleRuntimeOverlayApplier`、`RoleHookRegistry`、`RoleEventDispatcher`、`RoleChatCapabilityHooks`、`RoleStateServiceImpl`（`CcaRoleStateStore` + **ROLE-RT-13** `RecipientProvider`）、`RoleChangeServiceImpl`、`RoleActionServiceImpl`（sender + `RoleHandshakeGate`）。
4. **内置角色、词条与任务桥接**：
   - `HabiRoles.init()` → `HabiModifiers.init()`（必须在 `HabiRoles.init()` 后，因 `lust_charmed` 关联 `SevenSins.LUST`）→ `RoleCommerceHooks.register()` → `RoleWeaponHooks.register()` → `TaskManager.getInstance().setGameStateProvider(SREGameStateProvider.INSTANCE)`。
5. **网络 / 命令 / 生命周期 / 服务 / 音效注册**：
   - `NetworkRegistrar.init()` → `CommandRegistrar.init()` → `LifecycleEventsRegistrar.init()` → `MvpScoreTracker` / `MatchEventBridge` / `EnvironmentController` / `RepairModeManager` / `ReplayTelemetry` / `ReplayBoardService` / `ReplayArchiveService` / `CustomTaskBlockScanner` → `C2SReceiverRegistrar.init()` → `EliminatedRestAreaService.init()` → `SlownessReapplyManager` → `BuiltinTaskRegistrar` → `ModTickHandler.register()` → Scene 服务（`SceneRuntimeCoordinator`、`SceneInstanceService`、`BuiltinSceneAdapters.registerCommon()`）与 `HabiAdminItems` → 4 个自定义音效（`look_my_eyes`、`backpack_search`、`mike_code_edit`、`swift_wind_psycho`）→ `BackpackQuestState` / `BackpackSearchHandler`。

---

## 3. `LifecycleEventsRegistrar` 与 `LifecycleCleanup` 契约

### 3.1 `SERVER_STARTED`
1. 启动后台池与门控：`ServerFileTasks.start(server)`、`ServerVoicePermissions.start()`、`ServerMatchContext.GATE.reset()`、`Scene{Transfer,Capture,Staging}Service.start()`。
2. 增量加载配置（按 `path + mtime + size` 跳过未变文件）：`ConfigManager.loadIfChanged()`、`MenuGateService.loadIfChanged()`、`RoleExtensionConfigService.INSTANCE.loadIfChanged()` → `ConfigManager.setServer(server)` → 绑定 `RuntimeRoleServer` 与 `TaskManager` 世界存储。
3. 冻结注册表：`CoreLifecycleScope.run(() -> { TaskRegistry.freeze(); GameModeRegistry.freeze(); })`，随后 `RoleExtensionLifecycleHandler.rebuildAfterConfigLoad()` 冻结 5 个角色注册表、编译条目、根据当前回合状态发布 lobby 或 pending 快照。
4. 发现地图并**单次**保存（避免二次 save 覆写 `.bak`）：`SREIntegration.discoverServerMaps` → `ConfigManager.syncAndPruneMaps` → `ConfigManager.save()`。
5. 绑定 `SceneAssetStore`（自动升级兼容指纹）& 预加载 `SceneDeltaStore` 索引 → `EnvironmentController.applyLobby(overworld)` → `stopStuckBlackoutSreRounds(server)`（清理崩溃残留的退役 `sre:blackout` 状态防阻塞投票）。

### 3.2 `SERVER_STOPPING`
- 外层 `try/catch (Throwable)` 配合 `FailurePolicy.rethrowIfFatal` 隔离非致命异常，防止跳过后续其他 Mod 的停服落盘监听器。
- 使用 `LifecycleCleanup`（`LifecycleCleanupTest` 守卫）：约 50 项清理每项独立 `try/catch`，**即便遇 `Error` 仍先完成其余强制清理**，汇总 `suppressed` 后重抛首个 fatal `Error`。
- **必须先停异步池再清静态态**：先 `shutdown` + `awaitStopped`（`ServerFileTasks`、`SceneCapture/Staging/Transfer`）→ 复位 `ServerMatchContext.GATE` & `ServerVoicePermissions.stop()` → 保存脏配置 → 清 `ConfigManager.setServer(null)` & `GameUtils.isStartingGame = false` → 停止全部维度活跃 `GameMode` / 投票 / 加载协调器 → 清全部静态状态（含 `EffectOwnershipTracker`、`RoleAssignmentProtectionApi`、角色快照/归档/握手、`C2SRateLimiter`、`ConfigSubmissionService`、`ShaderRuleRevalidation`）与 `CoreLifecycleScope.run(clearActiveModes / resetLifecycle)` → 解绑 `RuntimeRoleServer`。

### 3.3 `JOIN` 严格下发顺序（依赖顺序不可颠倒）
- 维修模式在 Fabric 默认 JOIN 前后分别注册 `habitrain_core:repair_revoke`、`habitrain_core:repair_restore`。前者收回创造权限并释放旧锁，后者只在安全大厅归还库存。下列默认阶段内的顺序照常执行。
- 入口先用 `FakePlayerGuards` 跳过假玩家。
1. `ShaderRuleRevalidation.onPlayerJoin` → 初始化 `LAST_VIEW(camera, dim)` → `HabiComponents.clearLeftoverRoundStateOnJoin(player)`（按 `HabiRoundSession.currentRoundId` 清理旧残局或保留同局可重连组件）。
2. 语音分组（先查 `VoiceChatPresence.isLoaded()` + 捕 `Throwable`）：无对局走 `queueLobbyGroupJoin`，进行中且旁观/淘汰/休息区走 `TrainVoicePlugin.addPlayer`。
3. 配置与任务：`CustomTaskBlockPayload` → `FullConfigSyncPayload` → `resyncActiveTaskOnJoin`（含 `DlcTaskTracker`、`flushPendingReclaim`；非 running 或维度不符时显式下发 `ActiveTaskPayload.clearForPlayer`）→ `MenuGatePayload` → `TemperanceVirtue` 同步 → `KnifeDurabilityToggleService.applyToPlayer` → `GameModeRegistry.resolveActiveForPlayer` 触发 `onPlayerJoin`。
4. **角色快照握手顺序**：**`RoleSnapshotPayload.sendTo` 必须先于 `RoleManifestPayload`**（客户端握手报告依赖 snapshot 哈希）；若 `round != null && pending != null`，向新进玩家单发当前对局 manifest 而不覆盖全服缓存；随后 `RoleStateServiceImpl.sendCurrentStateTo(uuid)` 推权限过滤后的原子全量快照。
5. 地图/投票/场景：`MapFileMonitor.buildMapIntroPayload` + `MapVoteProfileStore` 分片 → `ModeMapVoteOrchestrator.onPlayerJoin` → `MapVoteLoadCoordinator.onPlayerJoin` → `SceneRuntimeCoordinator.onPlayerJoin`。

#### 维修记录与异常

进入维修前将原库存、效果、游戏模式与参与状态写入世界的 `data/habitrain_repair_pending_restores.dat`。仍用版本 1，旧记录可无 `ParticipationDimension` 和 `PriorParticipating`，新记录的两个可选字段必须同时存在。玩家原版标签 `habitrain_core:repair_active` 单独标记本次授权。文件不可读或标记失败时拒绝新授权。丢失快照时只收回有标记的授权，并保留故障文件以便核对。管理员的无标记创造模式不受此规则影响。

即使玩家表尚有旧实体，断线、再次断线和停服也必须等下一次真实 JOIN。计时器不领取待撤权记录。归还前检查所有维度的 STARTING、INITIATING、ACTIVE、STOPPING，以及玩家旁观、淘汰和休息状态。只能向记录的来源维度写回参与选择。写入失败保留内存记录，间隔 100 tick 重试。损坏文件、未知版本和重复 UUID 需要保留原件并人工核对。退出时撤销刷新间隙临时保留的飞行。

恢复记录与原版玩家存档分别写入。遇到进程在领取与玩家保存之间中断，必须先核对玩家存档和配套备份。回退旧包前应结束维修、清点所有待恢复记录和标签，旧包不会处理新增的来源字段和标记。

### 3.4 跨维、追踪、`DISCONNECT` 与 `ModTickHandler` / `GameLifecycleHandler`

断线从 `com.habitrain.core.internal.ServerDisconnect` 进入，先按连接或局内作用域区分清理，再在主线程检查旧登录与服务器代次。重连的首份角色快照在服务器玩家表可见后补发，旧实体不得替新实体消费快照。详见[对局契约](../../star-rail-express/common/round-contracts.md)。
- `AFTER_PLAYER_CHANGE_WORLD`：刷新 `LAST_VIEW`、重发 `CustomTaskBlockPayload` 与角色状态/词条同步、清空场景选区、重置跨维 `ScenePreloadCoordinator`。
- `EntityTrackingEvents.START/STOP_TRACKING`：仅当 `observer.isSpectator()` 且目标为 `Player` 时入队 `PENDING_ROLE_STATE`（避免存活玩家跨 64m 触发 O(N) 重推）；`END_SERVER_TICK` 发现退出旁观时必须重置 `LAST_VIEW` 并重推状态清客户端残留镜像。
- `DISCONNECT`：经 `LifecycleCleanup` 清理 20+ 按玩家索引的子系统（`SlothComponent`、`mode.onPlayerLeave`、待加入语音、`EffectOwnershipTracker`、`SlownessReapplyManager`、`RepairModeManager`、`OptionVoteManager`、`RoleForceApi`、`RoleActionServiceImpl`、`ServerVoicePermissions`/`RoleCapabilityServiceImpl`、`RoleHandshakeGate`、`LAST_VIEW`/`PENDING_ROLE_STATE`、`C2SRateLimiter`、`ConfigSubmissionService`、`ShaderRuleRevalidation`、`TaskManager.unbindOwner`（不删 `activeCustomTasks` 支持重连恢复）及 6 个 Scene 服务端服务）。
- `ModTickHandler`（`END_SERVER_TICK`）：先聚合**全局** `anyGameActive` 再**仅调用一次** `GameLifecycleHandler.tickGameEndCheck(isGameActive, server)`（防止多维度循环破坏下降沿）；`GameLifecycleHandler` 停服必调 `resetLifecycleState()` 置空 `lastServer` 防 `IntegratedServer` 内存泄漏。

---

## 4. 全局不可违背红线

1. **隐私边界 `ROLE-RT-13`**：`OWNER_AND_TRACKING` 收件人 `trackersOf(playerId)` 仅允许 `p != target && p.isSpectator() && playerId.equals(p.getCamera().getUUID())`；**严禁**改为 `PlayerLookup.tracking(target)`（会向 64m 内存活玩家透漏私有角色状态）。
2. **颜色与线缆编码**：颜色一律 `int ARGB`（严禁 `java.awt.Color`）；所有网络包统一采用 Fabric `CustomPacketPayload` + `StreamCodec`，字符串显式 UTF-8。
3. **注册冻结不可重开**：`TaskRegistry` / `GameModeRegistry` 与 5 个角色注册表在 `SERVER_STARTED` 冻结，运行期配置更新绝不可重新打开注册窗口。
