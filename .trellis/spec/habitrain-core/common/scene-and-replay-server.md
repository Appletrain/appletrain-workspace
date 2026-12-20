# Scene & Replay Server Architecture (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/java/com/habitrain/core/scene/{network,server,item,block,compat,replay}/**`、`game/sre/replay/**`、`network/replay/**`、`docs/大厅移动背景.md`、`src/test/java/com/habitrain/core/scene/**`、`src/test/java/com/habitrain/core/game/sre/replay/**`。

---

## 1. 移动场景网络协议与服务端传输（`scene/network/`, `scene/server/`）

### 1.1 `SceneProtocol` v3 与确定性分片状态机
- **`SceneProtocol.VERSION = 3`**（v1 基础分片；v2 新增 `transferId`/`requestId` 与 `SceneAssetChunkStatusS2C`；v3 新增增量补丁协商）。
  - **硬约束**：`VERSION` **仅作能力声明，绝不做版本拒绝门控**，保障新旧双端混连兼容。
- **分片与状态包**：
  - `SceneAssetChunkRequestC2S`（`CHUNK_SIZE = 65_536`）/ `SceneAssetChunkS2C`（`MAX_CHUNK_BYTES = 131_072`，回显 `transferId`/`requestId` + `crc32`）。
  - `SceneAssetChunkStatusS2C`：所有未满足请求均有确定性状态，**不存在静默丢弃路径**；使用显式 `wireId`（禁止 enum ordinal）：`BUSY(0)`、`REJECTED(1)`、`NOT_AUTHORIZED(2)`、`OUT_OF_RANGE(3)`、`STALE(4)`。仅 `REJECTED / NOT_AUTHORIZED / OUT_OF_RANGE` 为 `isTerminalFailure()`；`BUSY / STALE` 退避且不消耗重试预算。
  - 增量协商：`SceneAssetDeltaProbeC2S` / `SceneAssetDeltaOfferS2C`，补丁 `deltas/<patchSha>.hpatch` 复用同一分片下载管线。

### 1.2 `SceneTransferService` 并发、限速、Epoch 与双授权不变量
- **限速常数**：`LOADING = 5 MiB/s`、`MATCH = 1 MiB/s`、`GLOBAL = 16 MiB/s`、`BUSY_RETRY_AFTER_MS = 250ms`、`MAX_IN_FLIGHT_CHUNKS_PER_PLAYER = 8`（客户端默认窗 4 的 2 倍）。
- **双执行器隔离**：`HabiTrain-SceneTransfer-Pacer`（`ScheduledExecutorService`）负责令牌延时调度；`HabiTrain-SceneTransfer-IO`（单线程，有界队列 256，ThreadLocal `SceneFileReader(32)` LRU）永不 sleep。
- **`SceneBandwidthGovernor`**：保证单玩家分片保序，同时允许其他玩家填补带宽空隙。
- **Session Epoch 防串号**：`inFlightLock` 内维护 `playerEpochs` 与 `serviceEpoch`，断线重连或停服后迟到的 I/O 完成绝不误减新会话槽位或复活执行器。
- **授权对称性**：`authorizeAsset` 同时授权资产与对应 delta patch；API 实例授权在收请求与发分片两处二次复核可见性、维度与 `globalEnabled`。

### 1.3 大厅策略、采集暂存、预加载与专用服隔离
- **`SceneRuntimeCoordinator` & `SceneLobbyPolicy`**：仅在 `!matchActive && settings.enabled`、维度匹配 `__lobby__` 且至少启用 1 个背景/音效/抖动时生效，**绝不继承 `__default__`**；`onMatchPreparing` / `onMatchStarted` 立即停止大厅场景。
- **`SceneCaptureService` & `SceneStagingService`**：主线程每 tick 最多 `4` sections 或 `2ms`，`CaptureTicketWindow` 上限 `16`，缺区块最多等 `200t`；后台单线程压缩 v3（`.hscene`，默认写 v3 位压缩调色板）与 delta 后交内存态暂存（10min 过期，需客户端严格诊断通过 + 显式发布）。
- **`ScenePreloadCoordinator`**：投票期按 `LOADING(5 MiB/s)` 预取，`enterMatch()` 降未完成玩家至 `MATCH(1 MiB/s)`；就绪判定必须等待显式 `SceneAssetReadyC2S`。
- **专用服类加载隔离**（`SceneDedicatedServerClassLoadingTest`）：`scene/`、`scene/compat/` 公共类绝不引用任何客户端类；`habitrain_core:builtin_static_model` 故意返回 `supports=false` 防未入白名单 BlockEntity 绕过严格发布。

---

## 2. 对局回放录制、归档与 `HBRC v1` 热冷分层外传

### 2.1 服务端录制与预算红线（`game/sre/replay/`）
- **原生录制入口**　`ReplayTelemetry.register()` 订阅 `ReplayTelemetryEvents`、`WeaponCombatEvents` 和 `ProjectileImpactEvents`，将已确认的技能、武器和投射物事件交给现有录制链。`MatchRecordStorageSpi.BEFORE_STORE` 优先返回本局录制 ID，缺少录制时记录未录制状态并保留上游回退 ID。地图写入、原版声音包和冷传端口仍有独立的 Mixin，见[现存清单](./mixins-and-sre-compat.md)。
- **`MatchReplayRecorder`**：
  - 仅录制 `SREGameModes.MURDER` 局（排除维修员与 `DISCOVERY_CIVILIAN`）；采集轨迹、无人机、事件、区间、方块差分、实体与技能事件。
  - **公开时间线不变量**：仅镜像 `!event.hidden()` 的上游 `ReplayTimelineEvent`，且**绝不**镜像 `PLAYER_KILL` 尝试事件。
  - 赛后保留 `PendingFinish` 20t（1000ms）尾音；停服前必须先 `flushPendingBeforeStop()` 再关闭归档。
- **语音录制（`ReplayVoicePlugin` + `MatchVoiceRecorder` + `ReplayVoiceData`）**：
  - `ReplayVoicePlugin`（`PLUGIN_ID = "habitrain_core_replay_voice"`）以 `Integer.MIN_VALUE` 优先级监听 `MicrophonePacketEvent`（排在上游 SRE 插件后），遵守 `SlothComponent`、`MimeKillerComponent`、`DroneOperatorService` 与 `ServerVoicePermissions`；解码 48kHz Opus 降采样 24kHz，VAD 切段 + 4-bit IMA ADPCM（`HRVC v2`），按频道分类（`RADIO/KILLER_PRIVATE/GROUP/WHISPER/NORMAL_OPEN`）。
  - 语音上限：`64 MiB/局` 读取上限（写预算 `48 MiB`）；`detachRound()` O(1) 剥离后后台编码。
- **服务端权威音效（`GlobalMatchSoundRecorder`）**：捕获全图音效，ThreadLocal 防重录；含 `"train.horn"` / `"piano_win"` / `"blackout"` / `"psycho"` 的音效（含 `habitrain_core:swift_wind_psycho`）强制归类为全局全图录制。
- **视觉录像（`MatchVisualRecorder` + `VisualTape`）**：魔数 `"HVT1"`，单流上限 `16 MiB`、单局上限 `64 MiB`；同 tick 广播仅编码 1 次供全部收件人共享；剥离手持容器/书本/方块实体 NBT。

#### 第一人称上传会话

**范围和接口**　`MatchVisualRecorder.leave` 处理离开录制维度。原有 `VisualPackets.Session(UUID round, boolean active)` 编码保持不变。新增 `VisualPackets.Pause(UUID round)` 仅传输一个 UUID，由客户端主线程处理。

| 场景 | 服务端行为 | 客户端断言 |
| --- | --- | --- |
| 正常进入和返回 | 对可写且未关闭的玩家发送 `Session(true)` | 开始采集，重新建立画面状态 |
| 暂时离开 | 先写入待处理帧和 `END_VIEW`。支持新通道时发 `Pause`，旧客户端回退到停止 | 仅匹配当前局的暂停生效，清空采集缓冲，允许新客户端同局恢复 |
| 触顶或结束 | 触顶时只发一次 `Session(false)`，服务端拒绝已关闭流重入 | 暂停期间收到结束同样封锁本局。迟到的暂停不能解除封锁，也不能停止其他局 |
| 断线 | 清理旧连接状态 | 重连后重新服从服务端的可写性判定 |

**易错点及验证**　若把普通离开发成永久停止，玩家同局返回时会失去第一人称录像。运行 `VisualUploadCapTest` 和 `ReplayVisualClientCapTest` 验证普通重入、单流与整局上限、迟到包和下一局。联合客户端 `VisualDimensionProbe` 经真实维度传送调用录制器，验证主世界开始、下界暂停、主世界恢复、结束停传。

### 2.2 归档存储、并发限流、语音授权隔离与 38 个回放包
- **热区布局（`ReplayArchive`）**：`<world>/habitrain/replay-archive/{rounds/<uuid>.round, maps/<sha>.map, voice/<uuid>.voice, quarantine/, limit-bytes.txt, record-voice.txt, .writer.lock}`；魔数 `HRP1`/`HRP2`（含视觉）；默认热区 `5 GiB`（`[1 MiB .. 1024 GiB]`）；坏文件移入 `quarantine/` 防 LRU 卡死；写入配额不足时依次剥离视觉流与语音以保底保留 3D 回放；启动通过 `loadLatest()` 恢复最新局至 `ReplayBoardService.latest`。
- **展板跨重启顺序**　`restoreLatestFromArchive` 装入的快照只用作启动时的回退。恢复世界的时钟可能早于旧局的 `playbackAnchorTick`。首次实时发布仍须校验服务器实例和递增的发布序号，仅对同一次启动产生的两份实时快照比较时刻。异步地图补齐只能更新同一局。验证时检查旧局已加载、两端能打开与新结算局号一致的回放、第二局能继续发布。GameTest 会创建新的世界时钟，旧二进制回退演练须等时钟自然超过旧局时刻，并记录等待条件。
- **隐私与会话授权（`ReplayVoiceDelivery` / `ReplayBoardService` / `ExportMatchSessions`）**：
  - `admin` = OP4 或单人房主（修改设置额外过 `MenuGateService`）；`ReplayVoiceDelivery.forRecipient()` 对管理员发原始语音，对非管理员逐句经 `ReplayVoiceAudibilityResolver` 裁切为本人当时合法可听片段。
  - 38 个回放网络包：`ReplayPackets`（17，含 `HRV2` gzip 尾块）、`ReplayArchivePackets`（12，含热配额 CAS 与冷归档同步/配置/放行）、`ReplayBoardSettingsPackets`（4，含乐观锁）、`VisualPackets`（5）。

### 2.3 热/冷分层归档与 `HBRC v1` 端口复用外传（`game/sre/replay/cold/`）
- **双池布局**：
  - 热区：`<world>/habitrain/replay-archive/{rounds,maps,voice}/`（默认 `5 GiB`，游戏内回放/展板/重启恢复仅读热区）。
  - 冷区：`<world>/habitrain/replay-archive/cold/{rounds,maps,voice,staging}/`（默认 `30 GiB`，上限 `4096 GiB`）；热区超限时按最旧 `(when, id)` 迁入冷区，冷区超限淘汰最旧未 `pin` 对局。
  - 策略文件：`cold-policy.json`（`ReplayColdPolicy` 原子落盘，仅存加盐 **SCRAM-SHA-256** 校验器 `salt/iterations/storedKey/serverKey`，绝不存明文密码）。
  - 管理命令：`/habi_api replay_cold status|enable|disable|set_password <pwd>|allow_once|revoke_once`（权限 `CommandRegistrar#canWriteRoleApiConfig`）。
- **线缆协议（`HBRC v1` + SCRAM-SHA-256）**：
  - 8 字节零冲突魔数头：`\xFFHBRC\x00\x01\n`（与 Vanilla 握手、Legacy Ping `0xFE`、HAProxy `PROXY`、AutoModpack `AMMH`/TLS `0x16` 零冲突）。
  - 帧格式：`[type: uint8][length: uint32 BE][payload]`，11 种消息（`0x01..0x0A`, `0x0F`）；支持**同 MC 端口复用**（`ReplayColdPortMultiplexMixin` → `ReplayColdProtocolSniffer`，不引用 `HabiTrainCore`，不依赖匿名外层合成字段）与**独立 Netty TCP 端口**（默认 `35401`）。
  - 门控：单 IP 连续失败 5 次/5 分钟锁 60 秒；遵守计划时间窗（默认 `03:00–06:00`）、在线人数上限与活跃对局暂停门控；低优先 `.tar.gz` 流式打包（默认单批 512 MiB，限速 20 MiB/s）；**仅在 `BATCH_ACK` 的 `batchId`、`batchToken` 与 `sha256` 全部恒定时间校验通过后才删除对应冷对局与孤儿冷地图**。
- **线程安全红线**：
  - **Wrong**：在 `ReplayColdTransferServer` 的 Netty 线程直接调用 `server.getPlayerList()` 或 `MatchStateApi.hasLeftLobby(level)`，或在 `ReplayColdPortMultiplexMixin` 中 `@Shadow` 匿名内部类合成字段。
  - **Correct**：在服务端主线程 `ReplayArchiveService.State#tick()` 刷新 `volatile` 缓存状态；通过 `ReplayColdTransferServer.activeServer()` 解耦匿名类合成字段。
