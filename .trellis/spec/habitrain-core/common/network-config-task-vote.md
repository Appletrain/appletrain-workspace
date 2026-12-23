# Network, Config, Task & Vote Contracts (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/java/com/habitrain/core/{NetworkRegistrar,C2SReceiverRegistrar,CommandRegistrar,BuiltinTaskRegistrar}.java`、`network/**`、`config/**`、`task/**`、`game/sre/task/**`、`vote/**`、`docs/配置提交协议.md`、`src/test/java/com/habitrain/core/{CommandTreeRegressionTest,network/*,config/*,task/*,vote/*}.java`。

---

## 1. 网络层与 C2S 校验矩阵

### 1.1 全部 105 项 `PayloadTypeRegistry` 注册（41 C2S + 64 S2C）
- **`NetworkRegistrar.init()`（82 项）**：
  - 回放与展板设置：`ReplayPackets`（17）、`ReplayBoardSettingsPackets`（4）。
  - 配置/光影/门控/维修/休息区/转场/自定义方块：`FullConfigSyncPayload`、`TaskConfigPayload`（兼容旧读）、`ConfigUpdatePayload`、`ConfigResultPayload`、`ShaderConfigPayload`、`ShaderReportRequestPayload`、`ShaderInfoPayload`、`MenuGatePayload`、`RepairModeSyncPayload`、`EliminatedRestPromptPayload`、`GameEndTransitionPayload`、`CustomTaskBlockPayload`、`TemperanceStateSyncPayload` 等。
  - 任务：`ActiveTaskPayload`。
  - 投票与开局加载：`OptionVote*`、`MapVote*`（8 项）。
  - 角色状态与行为：`RoleAction{C2S,S2C}Payload`、`RoleStateSyncPayload`、`RoleManifestPayload`、`RoleConfigUpdatePayload`、`RoleSnapshotPayload`、`RoleHandshakeReportPayload`（7 项）。
  - 角色玩法：`AppleShopBuyPayload`、`Sloth*`、`LustActionPayload`、`Drone*`（10 项）。
  - 移动场景（`scene/network/*`）：21 项（8 C2S + 13 S2C）。
- **模块化外部注册（21 项）**：
  - `ReplayArchiveService.register()`：`ReplayArchivePackets`（12 项，含冷归档配置/状态/放行）+ `VisualPackets`（5 项，含跨维度离开的 S2C `visual_pause`）。
  - `DollTailorService.init()`：`DollTailorActionPayload`、`DollTailorStatePayload`、`DollProtectionPayload`（3 项）。
  - `IdiotService.init()`：`IdiotEffectPayload`（1 项）。

### 1.2 `C2SReceiverRegistrar` 线程、限流与权限校验铁律
- **主线程强断言**：所有 C2S 接收器统一经 `runOnServer(context.server(), ...)` / `context.server().execute(...)` 切回服务端主线程并断言 `server.isSameThread()`。
- **限流器**：`C2SRateLimiter.tryAcquire(playerId, channel, cooldownMs)`（`System.nanoTime()`，`DISCONNECT` / `SERVER_STOPPING` 清理；同时通过 `C2SValidationGuards` 对外提供共享门控助手）。
- **核心通道门控矩阵**：

| 通道 | 限流 | 权限 / 前置校验 |
| --- | --- | --- |
| `ConfigUpdatePayload` | 250ms | **先验 OP2 再解析 JSON** → `JsonInputLimits` → `scope` + `MenuGateService` → `protocol=1` + `canSend(ConfigResultPayload)` → UUID `requestId` 8 项幂等窗口 → `baseRevision` 乐观锁 |
| `MapVotePreviewUploadPayload` | 2000ms | `OP2` + `mapId` 在已知地图列表中（属 `BACKPACK_MAP_VOTE` 边界，**不查** `MenuGate`）→ 后台写盘后回主线程复核在线/OP2/配置未变 |
| `RoleConfigUpdatePayload` | 2000ms | **`OP4 + MenuGateService`**（与命令端完全一致） |
| `RoleActionC2SPayload` | 50ms | 超频立即回 `RoleActionResult.RATE`，随后进入 `RoleActionServiceImpl` 12 步链 |
| `RoleHandshakeReportPayload` | 首包免 / 重复 50ms | `RoleHandshakeGate.INSTANCE.record` |
| `ShaderInfoPayload` | 重报期 250ms / 常态 1000ms | `ShaderRuleRevalidation.report`（格式非法直接断开连接） |
| `OptionVoteCastPayload` | 100ms | 在线、同维、非维修员、非旁观、参与对局、选项合法且未被维修锁 |
| `SceneAssetBuildRequest/StagingReport/StagingDecision/ToolMapSelect` | 2000 / 250 / 250 / 100ms | 全部强制校验 **`OP2 && !MenuGateApi.isBlocked(player, server)`** |
| 玩法包（`AppleShop`/`Sloth`/`Lust`/`Drone*`） | 15ms..200ms | 校验对局状态、角色归属与存活（`DroneInput` 15ms、`EXIT_FPV` 25ms） |

### 1.3 `S1RoleWireBoundaryTest` 线缆解码硬红线
1. **分配前长度与可读字节双重校验**：`RoleActionC2SPayload.CODEC.decode` 必须在 `new byte[length]` **之前**校验 `length < 0 || length > DECODE_MAX_BYTES || length > buf.readableBytes()`，违规抛 `DecoderException`（防止截断超大包 OOM）。
2. **多字节 UTF-8 双向对称预算**：`RoleConfigUpdatePayload.CODEC`（`MAX_JSON_LENGTH = 65_536` 字符，`MAX_JSON_BYTES = 196_608` 字节）编码前查 UTF-8 字节数（超限抛 `EncoderException`），解码前查 VarInt `<= MAX_JSON_BYTES && <= readableBytes()` 再 `readUtf(65_536)`。

### 1.4 服务端根命令清单（`CommandTreeRegressionTest` 守卫）
| 根命令 | 权限 | 关键约束与子命令 |
| --- | --- | --- |
| `/habi_group [range]` | OP2（仅 `voicechat` 加载时注册） | 默认 128，`1..512`；独立顶层命令避免与 `/instantgroup` 冲突 |
| `/habi_api` | 根 OP2；子分支细化 | `list`、`vote`、`mappool`、`repair`（地图补全走 `ServerFileTasks` 异步快照）；`menugate` 强制 **`isServerConsole`**（OP4 + 原始 `CommandSource` 为 `MinecraftServer` 或 `RconConsoleSource`，屏蔽 `/execute as` 与命令方块）；`scene` 走 `canUseSceneAdminCommands`（OP2 + 控制台或过 `MenuGateApi`）；`replay_cold` 走 `canWriteRoleApiConfig`（OP4 + 控制台或过 `MenuGateService`） |
| `/habitrain roleapi` | 根 OP2；写配置 OP4+MenuGate | 13 项只读诊断（`providers`、`list`、`inspect`、`trace`、`aliases`、`snapshot`、`hooks`、`actions`、`capabilities`、`perf`、`archive`、`state`、`manifest`）与 `config status|set|winner` |
| `/rest` | 仅玩家（无 OP 要求） | 切换淘汰休息区（注册于 `EliminatedRestAreaService.init()`） |

---

## 2. 服务端权威配置与草稿提交协议 v1

### 2.1 四份独立配置文件
- **`config/habitrain_core.json`（`ConfigManager` / `ConfigStore`）**：服务端主配置；`revisionLock` 保护单调 `serverRevision` 与同步缓存；写盘经 `AtomicJsonFiles`（分段锁 → 唯一 `.tmp` → fsync → 原文件校验通过才轮换 `.bak` → `ATOMIC_MOVE`）。主文件损坏时隔离 `.corrupt-<ts>`，经 `ConfigFieldRecovery` 在有效 `.bak` 上按字段恢复且**绝不覆盖唯一好备份**。
- **`config/habitrain_menu_gate.json`（`MenuGateService`）**：专用服默认 `enabled=true`（单机/LAN 跳过）；写盘失败回滚内存变更；双 UUID 存在时仅按 UUID 判权。
- **`config/habitrain_role_v2.json`（`RoleExtensionConfigService`）**：原子替换并递增 `revision` 驱动 `RoleCatalogImpl` 缓存失效；叠加门控 `global → provider → entry` + `conflictWinners`。
- **`config/habitrain_core-client.json`（`ClientVisualPreferences`）**：纯客户端本机偏好，绝不混入服务端权威配置。

### 2.2 草稿提交协议 v1（`docs/配置提交协议.md`、`ConfigPatch`、`ConfigSubmissionService`）
- **预算与校验**：`ConfigPatch.PROTOCOL = 1`；C2S 上限 `30_000` UTF-8 字节，S2C 上限 `1_000_000` 字节；`JsonInputLimits` 限深度 `64` / 节点 `100_000`；`ConfigValidation` 限深度 `32`、禁 `NaN/Infinity`、金币严格 32 位整数、权重 `>= 0`；`patch.set` 用 JSON Pointer、`patch.remove` 删/恢复继承（禁删 `sceneMotion.profiles.__default__`）。
- **幂等、乐观锁与写盘先行**：
  - 按连接保留最近 **8** 条 UUID `requestId` 幂等结果；`baseRevision != manager.revision()` 返回 `CONFLICT`（客户端保留草稿）。
  - **先写盘成功再替换权威 `repository`**，再按 `changedModules` 刷新子系统；刷新失败记入 `pendingRefresh` 供下次重试并返回 `SAVED` + 失败说明。
  - 4 个 `ConfigUpdateScope`：`FULL_MOD_MENU` / `ADMIN_SCENE_TOOL`（专用服需 `OP2 + MenuGate`），`BACKPACK_TASKS` / `BACKPACK_MAP_VOTE`（仅需 `OP2`）。
- **光影规则重评（`ShaderRuleRevalidation`）**：关闭白名单也持续缓存最近报告；规则变更下发带 `revision` 的 `ShaderReportRequestPayload`，忽略旧版迟到包，15s 未上报踢出。

---

## 3. 任务与投票子系统契约

### 3.1 任务子系统（`task/*`、`game/sre/task/*`、`BuiltinTaskRegistrar`）
- **任务派发**　Core 在启动时向 `SREPlayerTaskComponent` 安装 `CoreTaskGeneration`。主任务和并行任务先判断怠惰强制睡眠，普通派发由 `TaskWeightCalculator` 与 `DlcTaskPoolBuilder` 合并候选，统一经 `TaskSelector.weightedSelect` 抽取。两类权重都经过 `QuestEvents.MODIFY_TASK_WEIGHT`，原版镜像只计一次。重置时取消已跟踪任务，玩家 tick 继续走 `PerPlayerTaskTicker`。
- **原版任务单一真相表（`SreTaskMirrors`）**：22 个原版 SRE 任务以 `poolEligible(false)` 登记，派发排除、UI 分组与比例计数全从此派生。
- **3 个内置 DLC 任务**：`habitrain_core:pet_cat`（`yuushya` 9 种猫方块）、`habitrain_core:search_backpack`（`decocraft:backpack_red` + 单次 `BackpackQuestState` + `onReclaim`）、`habitrain_core:look_my_eyes`（7s 互相凝视、3 格内、排旁观/隐身/休息区 + `hasLineOfSight`）。
- **`TaskPoolBuilder`**：按 `(modeId, mapName, categoryId, sortedBuiltinIds)` 缓存；`CUSTOM` 分类不绕过模式白名单；空池不跨模式兜底；强校验 `GameMode#filterAvailableTasks` 返回值为原候选子集。
- **`TaskManager`**：`settleTask` 先 `instance.claimCompletion()` 防重入，再按 `(uuid, instance)` 身份精准摘槽后回调；局终离线玩家任务写入世界存储 `pendingReclaim`，下次 `JOIN` 经 `flushPendingReclaim` 补做 `onRemove` 与 `ItemReclaimHelper.reclaimForTask`；`DISCONNECT` 仅 `unbindOwner` 不删任务槽。
- **`CustomTaskBlockScanner`**：`CoreTaskGeneration.mapLoaded` 接收地图加载结果，`taskBlocksReady` 在扫描或读缓存完成后调用 `ensureCurrent`。先异步查磁盘缓存（`disk-v2`），未命中主线程限额 `2ms / 8 sections/tick` 扫描并管理区块票据，结束后异步构建快照广播。
- **`SlownessReapplyManager`**：每 tick 续期缓慢并通过 `EffectOwnershipTracker` / `EffectOwnershipApi` 记归属，仅全部来源释放且当前等级不高于自身时移除。

### 3.2 投票子系统（`vote/*`）
- **`OptionVoteManager`**（按维度隔离，每维最多 1 场）：`start` 先校验参数；`cast` 不立即广播，由 1Hz `tickSecond` 统一同步最新 `stateVersion`；`resolve` 前 `pruneIneligibleVotes`；`cancel`/`reset` 必回调 `VoteResult.cancelled`。
- **`ModeMapVoteOrchestrator`**：`IDLE → MODE_VOTING → MAP_VOTING → SWITCHING_MAP → STARTING_MODE`，受 `ServerMatchContext.GATE` 排他保护；仅 `usesSreLoadCoordinator` 为真时启用 `MapVoteLoadCoordinator` 遮罩（防止纯自定义模式卡 0% 黑屏）。
- **`MapVoteProfileStore` & `MapFileMonitor`**：档案存 `<world>/train_maps/map_vote/`，PNG 上传校验 knownMap、`<= 128 KiB`、魔数 + IHDR `<= 1024x1024`；`MapFileMonitor` 每 5s 后台扫描带 `EPOCH` 防过期回写与二次广播循环。

### 3.3 原生投票开局收尾

`MatchLifecycleHooks` 订阅 `GameLifecycleEvents.ALLOW_START`、`START_CONFIRMED` 和 `START_FAILED`，分别处理预约、确认和异常回滚。`MapVoteLoadCoordinator.beginLoad` 绑定 `SingleMatchGate.Snapshot`。`trueStartGame` 返回成功只确认进入 `STARTING`，不等于初始化完成。`MatchEventBridge.beginNativeFinalization` 在进入 `SETTLING` 前捕获本轮预约和 `GameUtils.isGameStarted`；只允许服务器、局号、维度一致的持有者清名单和调用 `finishNativeRound(level, aborted)`。阶段变化不换局，移除加载须匹配原对象，释放预约放在 `finally`。

| 路径 | 判定与验收 |
| --- | --- |
| 确认前被拒 | 走 `onGameStartConfirmed(level, false)`，不发确认；只有显式 Core 模式才调用模式停止逻辑。 |
| 确认后回滚 | 入口仍在 `STARTING` 且未完成初始化，未收到 `OnGameEnd`。每次独立触发 `CLEANUP(false)`，撤销预加载和扫描任务，等待中的连接各收一次中止；无正常结算或迟到转场。非投票局不发投票包。 |
| 成功或正常速结 | 正常启动等环境就绪才转场；首个 Core tick 前正常结束也只结算一次，静默取消尚未发出的转场。`onAfterRecordWinStats` 派发后仍须保留结束信号直到收尾。 |
| 结算异常 | 初始化完成后，即便 `OnGameEnd` 之前抛错也不是启动中止。保留原异常，清理失败作为 suppressed，不重复派发已处理的结算。 |

**易错点**：不能只看锁回到 `LOBBY`、是否曾到 `ACTIVE`、`CLEANUP(false)` 或按维度去重；初始化后段仍能失败，同一维度可以连续回滚。用 `apiRuntimeRegressionTest` 检查换局隔离，再按 [联合测试说明](../../../../mods/habitrain-core/verification/lifecycle/README.md) 跑 `corevoteprobe.*`，核对等待与迟到连接的发包次数。默认 SRE 测试不加载 Core。

**投票结果与读图失败**　`OptionVoteManager.resolve` 先广播地图结果，后执行 `ModeMapVoteOrchestrator.onMapResolved`。客户端收到结果就开始等待。`loadMap` 失败时还没有 `MapVoteLoadCoordinator`，此时由投票会话发送 `MapVoteLaunchAbortPayload`。`clearSession` 必须成功移除原会话、已有获胜地图、当前预约与原 `VOTING` 快照完全相同。这里只检查服务器和局号会在移交 `LOADING` 后误发中止。先释放投票预约再通知。未决票取消不发开局中止。用 `CoreVoteProbe.voteResolvedMapAbortsOnce` 检查包数，再用 `CoreVoteClientProbe` 检查客户端退出等待和连续重试。

## 双服同步控制面板

专服读取 `config/habitrain_player_sync.json`，默认 OFF。Mod Menu 其他设置中的 `PlayerSyncScreen` 通过 `PlayerSyncPackets.Request/Result` 发起 READ、SAVE、RUN。服务端验证在线连接、OP4、完整菜单授权、限流及配置版本，连接地址和 PKCS12 证书只从本机读取。工作线程通过 TLS 1.3 交换版本目录并传递更新。停服和配置切换取消旧代任务。详见 [双服部署、数据范围与冲突处理](../../../../mods/habitrain-core/docker/player-sync/README.md)。
