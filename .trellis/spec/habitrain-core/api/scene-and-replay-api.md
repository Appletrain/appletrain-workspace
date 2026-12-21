# Scene, Match & Replay Public API (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/api/java/com/habitrain/core/api/scene/**`、`api/match/**`、`api/client/{scene,replay}/**`、`src/test/java/com/habitrain/core/api/scene/{SceneInstanceSpecTest,asset/SceneReadBudgetTest}.java`、`src/test/java/com/habitrain/core/api/match/MatchEventsIsolationTest.java`、`src/test/java/com/habitrain/core/api/CoreApi24RollbackAndOwnershipTest.java`。

---

## 1. 移动场景公开 API（`com.habitrain.core.api.scene.*`）

### 1.1 三大公开门面与线程边界

| 门面 | 适用端 | 核心职责与约束 |
| --- | --- | --- |
| `SceneApi.instance()` | 公共 / 服务端 | v2/v3 完整门面：全局开关、资产键助手、无上限运行期实例 `spawn`/`upsert`/`modify`/`despawn*`（30+ 实时调参）、地图启停、配置读写、资产发布与捕获、监听与诊断。写操作必须服务端主线程（`publishAsset` 解码落盘允许后台线程，广播自动回派主线程）；API 实例纯内存不落盘，停服清空 |
| `SceneMotionApi.instance()` | 公共 / 服务端 | v1 精简兼容门面；`getAssetDescriptor(...)` 未找到统一返回 `SceneAssetDescriptor.EMPTY`（不返 `null`） |
| `SceneClientApi.instance()` | 物理客户端（`@Environment(CLIENT)`） | 只读客户端实例视图（返回 `SceneInstanceView`，不暴露内部 `SceneInstance`）与 `requestResync()`（服务端 1 秒冷却） |

### 1.2 `SceneLimits` 单一容量真相源（`api/scene/SceneLimits.java`）

所有服务端采集、编解码、网络传输与客户端重建**必须**引用 `SceneLimits` 常量，禁止各模块硬编码副本：

- **空间上限**：`MAX_AXIS_CHUNKS = 36`、`MAX_AXIS_LENGTH = 576`、`MAX_NON_EMPTY_SECTIONS = MAX_DECODE_SECTIONS = MAX_MESH_SECTIONS = 8_192`、`MAX_NON_AIR_BLOCKS = 4_000_000L`、`MAX_GLOBAL_PALETTE_ENTRIES = 1 << 20`。
- **体积与解压预算**：`MAX_TRANSFER_BYTES = MAX_COMPRESSED_BYTES = 64 MiB`、`MAX_UNCOMPRESSED_BYTES = 128 MiB`、`MAX_DECODE_MEMORY_BYTES = 512 MiB`、`MAX_DECODE_OBJECTS = 4_000_000L`、`MAX_CHUNKS_IN_FLIGHT_PER_PLAYER = 8`。
- **方块载荷上限**：`MAX_BLOCK_PAYLOAD_BYTES = 256 KiB`、`MAX_TOTAL_PAYLOAD_BYTES = 32 MiB`、`MAX_BLOCK_PAYLOAD_ENTRIES = 65_536`、`MAX_VERTICES_PER_BLOCK = 4096`、`MAX_MATERIALS_PER_BLOCK = 64`、`MAX_PAYLOAD_STRING_LENGTH = 1024`、`MAX_PAYLOAD_NBT_DEPTH = 3`、`MAX_PAYLOAD_ARRAY_LENGTH = 1024`。

### 1.3 核心值对象、校验规则与事件语义

- **`SceneMotionSettings` & `SceneBackgroundKey`**：
  - `CURRENT_SCHEMA_VERSION = 4`、`DEFAULT_MAP_KEY = "__default__"`、`LOBBY_MAP_KEY = "__lobby__"`、`MAX_BACKGROUNDS_PER_MAP = 5`（1 主 + 至多 4 附加，仅约束配置通道；`SceneApi` 运行期实例无此上限）。
  - `SceneBackgroundKey`：`DEFAULT_ID = "__default__"`，分隔符 `"::habiscene::"`，背景 ID 归一化限 48 字符 `[a-z0-9_.-]`。
- **`SceneInstanceSpec` & `SceneProfileBuilder`**（测试 `SceneInstanceSpecTest`）：
  - 常量：`AUTO_START_GAME_TIME = -1L`、`MAX_TIME_SCALE = 16.0`、`MAX_ID_LENGTH = 128`。
  - `validationError()` 校验失败**不抛异常**，`spawn`/`upsert` 返回 `SceneSpawnStatus.INVALID_SPEC`：`timeScale ∈ [0, 16]`（禁负值）；`visibleToAll=false` 时 `visibleTo` 非空且 `<= 4096`；`tags <= 32` 且每项 `<= 128`。`profile()` 返回防御拷贝。
  - **Builder 差异**：`SceneProfileBuilder.create()` 默认 `enabled=true`，而 `SceneProfileBuilder.from(existing)` 保留原 `enabled`；`bounds(min..max)` 接收闭区间，内部 `SceneBounds` 为半开区间 `[min, maxExclusive)`。
- **`SceneInstanceAnchor`**：`WORLD` / `player(uuid, ox, oy, oz)`（`null` 退化 `WORLD`）/ `entity(id, ox, oy, oz)`（`< 0` 退化 `WORLD`）；仅客户端每帧解析。
- **`SceneListener#onInstanceRemoved(view, reason)`**：`reason` 严格只有 4 值：`"despawn"`、`"expired"`、`"dimension_changed"`、`"reset"`；**无 `"replaced"`**（同 ID 覆盖触发 `onInstanceUpdated`）。

### 1.4 资产编解码、防炸弹预算与兼容适配器

- **`SceneAssetCodec`**（`api/scene/asset/SceneAssetCodec.java`）：魔数 `0x4853434E`（`"HSCN"`），`FORMAT_VERSION = FORMAT_VERSION_V3 = 3`（读 v1/v2/v3，默认写 v3：位压缩调色板 + 全局调色板 + 独立光照块）。`SceneReadBudget` 强制在分配任何数组**之前**调用 `charge()` / `sections(n)`；`SceneWriteLimit` 在进 GZIP 前统计未压缩字节。
- **`SceneAssetDelta`**：魔数 `0x4853444C`（`"HSDL"`），`PATCH_VERSION = 1`；`encodeVerifiedTarget` 强制核对 metadata、长度与目标 SHA-256。
- **`SceneAssetDescriptor`**：`EMPTY` 哨兵；`isValidSha256` 严格校验 64 位十六进制字符（拦截路径穿越字符）。
- **兼容适配器双注册表**：
  - `SceneBlockCaptureAdapterRegistry`（Common 安全）与 `SceneBlockMeshAdapterRegistry`（`api.client.scene.compat`，`@Environment(CLIENT)`）：要求 `dataVersion() > 0` 且 `adapterId` 全局唯一，重复注册抛 `IllegalArgumentException`。
  - `SceneBlockMeshAdapter#supports(...)` 仅为按 `adapterId + dataVersion` 精确命中后的**二次校验**，不是多适配器选择器。

---

## 2. 对局阶段、结算与回滚事件（`com.habitrain.core.api.match.*`）

- **`MatchPhase` & `MatchStateApi`**：
  - 枚举：`INACTIVE | STARTING | INITIATING | ACTIVE | STOPPING | UNKNOWN`。
  - `hasLeftLobby()` 定义为 `this != INACTIVE`：**`UNKNOWN` 属 fail-closed 返回 `true`**（读取失败宁可当作对局中禁止大厅操作）。
  - `MatchStateApi.modeId(level)` 在大厅或读不到时均返回 `""`，**绝不可**用 `modeId().isEmpty()` 判断是否在大厅。
- **`MatchEvents`**（测试 `MatchEventsIsolationTest`）：
  - 提供 `STARTED` 与 `ROUND_ENDED` 两个 Fabric `Event`，无注销入口，**只能在 `onInitialize()` 注册一次**。
  - 异常隔离遵循 `FailurePolicy`：普通异常与 `AssertionError` 被捕获记录、不阻断后续监听器；`VirtualMachineError | ThreadDeath | LinkageError` 必须继续抛出。
  - **发奖判据红线**：`GameModeRegistry.start/stop` 也会触发 `STARTED` / `ROUND_ENDED`，但此时 `MatchSettlement` 的 `participants`/`winners` 为空且 `winKind == MatchWinKind.NONE`；下游发奖必须核验 `participants` 非空且 `winKind != NONE`，否则仅作逐局状态复位。
- **`MatchRollbackEvents`**（API 2.4 新增，能力键 `match.rollback`）：
  - 提供 `SNAPSHOT`、`RESTORE`、`DISCARD` 三个 Fabric 事件，同样遵循异常隔离与致命 `Error` 重抛规则，供下游或扩展模组在时间回溯/状态回滚时协同拍快照与还原。`MatchEventBridge.registerCheckpointBridge()` 自动将 L1 `MatchCheckpointEvents`（`CAPTURED` / `RESTORED` / `DISCARDED`）桥接至此事件总线，使所有接入 `MatchCheckpointApi` 的时刻与技能（含亡命时刻、希望时刻）自动协同下游账本。
- **`MatchSettlement` / `MatchWinFaction` / `MatchWinKind`**：
  - `MatchSettlement` 不可变防御拷贝 `participants`/`winners`/`factions`；`factionOf(@Nullable UUID)` 缺省回落 `PASSENGER`，区分未参与者必须调用 `factionOfOrEmpty(UUID)`。
  - `MatchWinFaction`：`PASSENGER | KILLER | NEUTRAL`；`MatchWinKind`：`NONE | INNOCENT | KILLER | CUSTOM | NO_PLAYER | OTHER`（大小写归一统一使用 `Locale.ROOT`）。

---

## 3. 回放公开 DTO 与客户端桥接（`api.match.replay.*` & `api.client.replay.*`）

- **不可变回放 record 族**（`api/match/replay/`，全部防御拷贝并保留旧参构造兼容）：
  - `LastMatchReplay`：`MAX_PLAYERS=128`、`MAX_DRONES=64`、`MAX_EVENTS=768`、`MAX_SPANS=384`、`MAX_TICKS=1_728_000`（24h）；`Position` 按 `1/16` 格 `short` 量化；`Sample` 含 v1 flags + v2 `ACT_*`/`STATUS_*` 位掩码；`Node` 含单调 `eventId`（v1 为 `-1`）。
  - `ReplayMapManifest`：`MAX_SECTIONS=6144`，强制 64 位小写 hex `hash`、section 坐标越界与去重校验、`supportsBounds` 联动 `SceneLimits`。
  - `ReplayBlockDelta`（`MAX_DELTAS=8192`, `MAX_STATE_LENGTH=512`）、`ReplayEntityTrack`（`MAX_TRACKS=512`, `MAX_SAMPLES_PER_TRACK=1200`）、`ReplaySkillEvent`（`MAX_SKILL_EVENTS=1024`）、`ReplayGameSoundData`、`ReplayKillSounds`、`ReplayTimeline`（`INTRO=50, REVIEW=70, HONORS=170`，最多 7 个慢放窗 `SLOW=0.35`）、`ReplayProjection`。
- **`MatchReplayClientApi`**（`api/client/replay/MatchReplayClientApi.java`，`@Environment(CLIENT)`）：
  - `DEFAULT_NEARBY_RANGE = 16.0`；保持 2.0.37 二进制兼容的 `install(ScreenFactory)` / `open(parent, matchId, export)`，并扩展 `installNearbyTableBridge`、`open(..., focusPlayer)`、`nearbyTable*`、`nearbyTableSnapshot()`（返回纯 JDK `Map` 供下游无硬耦合反射消费）、`controlNearbyTable`、`openNearbyTableExport`/`Preview`。
