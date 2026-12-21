# Appletrain｜L1 与 L2 性能优化交付与回退记录（S1～S6）

> **2026-12-13 审核修复**　6 个服务端问题和 1 个第一人称回放问题均已修复。第 3 节列出正式回归入口，第 4 节区分本轮长采样与修复前的短样本。**14 / 16 项已验收**，S5-01 的 Tab 帧时间和 S5-03 的移动场景渲染仍待验证。
>
> **关联文档**　[性能分析与六阶段计划](./l1-l2-performance.md) · [进度与对照表](./l1-l2-progress.xlsx)

---

## 1. 版本基线、产物校验与回退点

### 1.1 代码基线与产物

| 分层 | 仓库路径 | Mod ID & 版本 | 基线提交（回退点） | 修复所在工作树 | 发行产物（`dist/`） | SHA-256 |
| --- | --- | --- | :---: | --- | --- | --- |
| L1 | `mods/star-rail-express` | `starrailexpress` `5.0.0` | `4c43eef` | `8e00d60` + 未提交修复 | `dist/star_rail_express-5.0.0.jar` | `447aca5691bfa866f38f08def39bd9af4f873868b80dc50a69083210f540ca4d` |
| L2 | `mods/habitrain-core` | `habitrain_core` `2.1.2` | `a372598` | `50e0606` + 未提交修复 | `dist/habitrain_core-2.1.2.jar` | `43f7b917bcee97d7881a73e6461ff6adbcaa726fac21e1cc755d6373b481ada8` |

> Minecraft `1.21.1`（Official Mojang Mappings），OpenJDK 21，Fabric Loom `1.17.13`，Fabric API `0.116.13+1.21.1`。本轮只改动 L1、L2 的实现、回归入口及对应的工作区文档与规范。两个模组沿用原版本号，发包时按摘要区分。

### 1.2 隔离重建回退包

在工作区根目录使用 Bash。先将指定提交导出到全新的目录，再按 L1 → L2 顺序构建。使用单独的 Maven 仓库和 `dist/`，保留当前工作树、未跟踪文件及联调用的 Maven 包。执行前需准备好 Java 21、共享依赖和离线缓存。

```bash
set -euo pipefail
root="$PWD"
mkdir -p build
out="$(mktemp -d "$root/build/rollback.XXXXXXXX")"
mkdir -p "$out/dist" "$out/maven"
for mod in star-rail-express habitrain-core; do
  case "$mod" in
    star-rail-express) rev=4c43eef ;;
    habitrain-core) rev=a372598 ;;
  esac
  dest="$out/mods/$mod"
  mkdir -p "$dest"
  git -C "mods/$mod" archive "$rev" | tar -xf - -C "$dest"
  (cd "$dest" && ./gradlew build publishToMavenLocal --no-daemon --offline --max-workers=2 \
    "-PappletrainSharedLibs=$root/shared-libs" "-Dmaven.repo.local=$out/maven" \
    "-PappletrainDistDir=$out/dist")
done
printf '%s\n' "$out/dist"
```

Windows PowerShell 可用 `git archive --output=<临时归档文件> <提交>` 后执行 `tar -xf`，避免二进制数据经过文本管道。改用 `.\gradlew.bat` 并保留独立的输出目录和 Maven 参数。

| 已隔离构建的基线包 | SHA-256 |
| --- | --- |
| `star_rail_express-5.0.0.jar` | `2678cb0f2d72755236fdb12ec7f9721f014b503405256376f6aee8778bf3652b` |
| `habitrain_core-2.1.2.jar` | `0272ca729f039ebfb4baa5530286a3fb95447f041ce66affdb3b669ec81cd182` |

两个摘要与上次性能对照的基线包一致。本次只验证隔离重建和测试副本加载。实际回退时先备份现有包和存档，在预发布副本内成对替换 L1/L2，按上游顺序复核下游依赖、开局、回放及客户端兼容性，保留原包供恢复。需要撤销源码提交时，在各自协作分支单独评审反向提交。

- **按阶段/方向独立回退边界**：
  - **S1-02（任务扫描）**：`MapContentVersion`、`MapResetManager`、`SetBlockMapEditMixin`、`FillMapEditMixin`、`CloneMapEditMixin` 及其注册、`SwitchMapCommand`、`GameUtilsCommand`、`MapScanner`、`MapScannerManager`、`CustomTaskBlockScanner`、`CustomTaskBlockDiskCache`、`MapScannerMixin`（注意 L1/L2 同步回退，避免版本接口漂移）。
  - **S1-03（统计快照）**：仅 L1 `PlayerStats`、`PlayerStatsManager`。
  - **S1-04（ACTIVE 去重）**：仅 L1 `GameUtils`。
  - **S1-05 / S4-01（回放触顶停传与常态开销）**：仅 L2 `VisualPackets`、`VisualTape`、`VisualFrames`、`MatchVisualRecorder`、`MatchReplayRecorder`、`MatchVoiceRecorder`、`WorldEntityRecorder`、`ReplayMapCapture`、`ReplayVisualClient`。
  - **S2-01（分时重置与模板缓存）**：L1 `ChunkSectionPaletteResetEngine`、`ResetTickBudget`、`ResetChunkLoadWindow`、`ServerTaskInfoClasses`、`MapManager`、`MapManagerCommand` + L2 `MapVoteLoadCoordinator`、`SRETrueStartGameMixin`。
  - **S3-01（交互方块）**：仅 L1 `EntityInteractionBlockEntity`、`EntityInteractionQueryPlanner`。
  - **S3-02（效果同步）**：仅 L1 `SyncedEffectTracker`、`SyncedPlayerEffectService` 及 6 处效果同步封装类。
  - **S3-03（角色回调）**：L1 `SREGameWorldComponent`、`SREMurderGameMode`、`SREAbilityPlayerComponent` + L2 `HookPerfEntry`、`ManagedHookEntry`、`RoleEventDispatcher`、`RuntimeHookGates`、`LustComponent`、`CrimeScapegoatComponent`、`GluttonyComponent`。
  - **S4-02（结算落盘）**：L1 `GameReplayData`、`GameReplayManager`、`ReplayStorage`、`SREEventRegister` + L2 `GlobalMatchSoundRecorder`、`MatchReplayRecorder`、`ReplayBoardService`、`ReplayArchiveService`。
  - **S5-01（Tab 乘员舱单）**：仅 L2 Client `PassengerManifestCachePolicy`、`PassengerManifestController`、`ApplePassengerManifestView`、`ApplePassengerManifestScreen`、`TicketInventoryLayer`。
  - **S5-02（血迹与镜面）**：仅 L1 Client `BloodEntityIndex`、`BloodMain`、`BloodParticle`、`MirrorBlockIndex`、`MirrorClientLevelMixin`、`MirrorReflection`、`MirrorReflectionManager`、`MirrorPlane`、`MirrorBlockEntity`、`ClientSessionCleanup`、`starrailexpress.mixins.json`。
  - **S5-03（移动场景渲染）**：仅 L2 Client `SceneRenderTelemetry`、`SceneTranslucentSortCache`、`SceneBuildScheduler`、`SceneMeshBuilder`、`SceneMeshSet`、`SceneRenderRuntime`、`SceneShaders`。
  - **S6-01（分配/GC 与跨局残留治理）**：L1 `SREPlayerTaskComponent`、`SceneTaskManager`、`SREGameWorldComponent`、`SyncedPlayerEffectService`、`ServerTaskInfoClasses`、`MirrorReflectionManager`、`MirrorReflection`、`BloodMain`、`ClientSessionCleanup`、`SREEventRegister` + L2 `SceneInstanceService`、`SceneRuntimeCoordinator`、`SreSceneContextResolver`、`RuntimeHookGates`、`LustComponent`、`CustomTaskBlockScanner`、`MatchReplayRecorder`、`MatchVoiceRecorder`、`MatchVisualRecorder`、`ApplePassengerManifestView`、`ReplayVisualClient`、`ClientLifecycleHandler`、`SceneRenderRuntime`。

---

## 2. 审核修复与实施范围

### 2.1 已纳入回归的审核场景

| 审核发现 | 本轮处理与保留的优化 | 正式验证 |
| --- | --- | --- |
| S3-03　淘汰者执行 `/rest` 后仍可能阻止结算 | 保留单次遍历、提前退出和修饰符缓存。胜负与 `VIGILANTE` 收入复用 `GameUtils` 的淘汰和存活判断，保留 Core 注入 | `CoreRestAreaGameTest` 在同一世界执行 `/rest`，检查提交给 `allowGameEnd` 的结果为 `KILLERS` |
| S3-01　旁观者触发红石 | 对照原版 `EntitySelector.NO_SPECTATORS`，保留零人和单人快速路径 | `S3GameplayAndNetworkGameTest.spectatorCannotTriggerPassThrough` |
| S3-01　重入区段后首位获奖者错误 | 保留预检、缩小包围盒和本次评估内的计数复用。多候选沿用原版区段顺序。含概率条件时保留全范围逐人求值 | `firstRewardFollowsVanillaSectionReentryOrder` 检查实际金币归属，原有联动测试增加随机条件候选数断言 |
| S1-02 / S2-01　旧任务把旧索引写到新版本 | 重置期间检查地图、区域和失效代次，发布前复核内容版本。原开局仍拥有相同地图时交给新任务，清理旧租约。换图或已取消时禁止迟到发布 | `MapEditRegressionGameTest` 覆盖持有旧租约和末次写入后改图，复核重试所有权、索引与全扫一致性 |
| S1-02　原版命令修改模板后仍命中旧缓存 | `/setblock`、`/fill`、`/clone` 通知受影响区域失效，批量修改按命令和维度合并。重置引擎本身的写入不触发通知 | 同一套件测试同名重载、批量填充与克隆的版本增量 |
| S2-01　局部重置遗漏新通风口 | 复位点与任务点共享世界、维度、地图名、模板、实际粘贴范围与版本。旧格式或不匹配时拒绝复用。手动局部重置缺少复位点时重扫，保持局部操作范围 | 同一套件检查新通风口、手动与开局任务的不同重试权限、粘贴坐标变化时中止开局 |
| S1-05 / S4-01　同局跨维度返回后录制无法恢复 | 增加仅含本局 UUID 的 `visual_pause`。离开时先提交末帧，再区分暂停与永久停传。触顶或结束继续阻止本局重启 | `VisualUploadCapTest`、`ReplayVisualClientCapTest` 和联合图形客户端 `VisualDimensionProbe` |

旧 `visual_session` 编码保持不变。服务端对不支持 `visual_pause` 的旧客户端回退到停止上传，跨维度同局恢复需要双端更新。图形探针在新测试档内实际传送玩家，通过录制器的 `join/leave` 发送 Fabric 包，检查主世界录制、下界暂停、返回恢复与结束停传。它没有校验整局归档或回放导出画质。

### 2.2 S1～S6 实施总览

| 阶段 | 任务 | 分层 | 核心实施内容摘要 |
| --- | --- | :---: | --- |
| S1 | S1-02 ～ S1-05 | L1 + L2 | 任务点空集重扫消除与 v2 版本磁盘缓存；统计同版本 JSON 单次序列化与错峰；移除 ACTIVE 重复同步；回放单流/整局触顶停传与同局防重启。 |
| S2 | S2-01 | L1 + L2 | 跨区块边界区段复用、64 MiB LRU 模板缓存与在用租约、5 ms 共享主线程预算分时烘焙/恢复/复位、限量异步预取与 L2 投票进度清理。 |
| S3 | S3-01 ～ S3-03 | L1 + L2 | 交互方块三值区间查询规划与同 Tick 世界计数复用；6 路每 10 Tick 效果全服广播合并为变化/续期/追踪补发单遍同步；角色回调累计耗时与 p50/p95/p99 分位数及同 Tick 换角一致性。 |
| S4 | S4-01 ～ S4-02 | L1 + L2 | 回放分块无拷贝 `ChunkedByteSink` 与分项字节遥测、零分配帧校验、角色/手持物缓存、分段原始数组语音位置历史；L1 不可变快照有序异步原子落盘与停服排空、L2 音效预算探测与事件排序后台化。 |
| S5 | S5-01 ～ S5-03 | L1 + L2 | 乘员舱单按变化/按 Tick 增量刷新与权限收回即时清视图；客户端血迹实体索引与镜面区块差分同步/错峰校验；移动场景上传预算防过冲、4 槽 LRU 透明排序缓存、Arvo 视锥裁剪与完整遥测。 |
| **S6** | **S6-01** | **L1 + L2** | **高频临时对象消除 + 全链路跨局/断线/卸载引用残留治理（详见下节）**。 |
| **S6** | **S6-02** | **L1 + L4** | **整合构建、双端单测、联合 GameTest、门禁核验、交付记录与回退演练**。 |

### 2.3 S6-01 分配优化与跨局清理改动明细

1. **L1 高频临时对象消除**：
   - `SREPlayerTaskComponent`：`serverTick()` 延迟分配 `removals` / `dismissed` 并在空任务时跳过迭代；`BeAloneTask` 改用原生 6 边界比较消除每 Tick `AABB.inflate`；`ExerciseTask` / `BatheTask` 增加 `timer > 0` 早退并复用任务实例级 `MutableBlockPos`；`SceneTriggeredTask` 构造期缓存 `Task` 枚举；`notifyNearbyTaskComplete` 改用 `distanceToSqr`。
   - `SceneTaskManager`：`tickAlone()` 直接遍历 `level.players()` 做原生 AABB 相交检测，消除 `getEntitiesOfClass` + `AABB.inflate` + `ArrayList` + Lambda；`tickStove()` 合并重复 `getBlockState`。
   - `SREGameWorldComponent`：新增组件实例级 `envPosCursor`（`BlockPos.MutableBlockPos`），在 `checkPlayerDarknessInternal`、`checkPlayerIsInDeepWaterNoSafeTime`、`checkPlayerIsSwimingNoSafeTime` 与 `checkPlayerBannedBlocksInternal`（经 `findNearestSupportBelowInto`）复用游标，消除每存活玩家每 Tick 的 `Vec3`/`BlockPos`/`.immutable()` 分配。
   - `SyncedPlayerEffectService`：在服务端主线程复用 `TICK_SCRATCH_AMPS`、`TICK_ONLINE_IDS` 与 `ReusableTickEmitter`（每次 `reconcilePlayer` 结束后于 `finally` 清空实体与观察者集合引用），消除每受影响玩家每 Tick 的 `int[]`、`Collection[]` 与匿名 `PacketEmitter` 分配。
2. **L1 跨局/断线/客户端线程安全清理加固**：
   - `MirrorReflectionManager` & `BloodMain`：将 `ClientPlayConnectionEvents.DISCONNECT` 回调统一切回客户端主线程（`isSameThread`/`execute`），`MirrorReflectionManager` 补充 `END_CLIENT_TICK` 中 `client.level == null` 兜底释放（防止原版 `Minecraft.disconnect` 的 `dropAllTasks` 丢弃排队任务），并在 `ClientSessionCleanup.onDisconnect()` 补接 `MirrorReflectionManager.resetSession()` 与 `BloodMain.onDisconnect()`（重置 `enabled = false`）；`BloodMain` 仅在启用时响应 `ENTITY_LOAD`。
   - `MirrorReflection.close()`：使用 `try/finally` 包裹 `restoreBlocks()` 并清空 `seenEntities`，防止方块恢复异常导致实体副本残留。
   - `SREEventRegister` & `ServerTaskInfoClasses`：在 `DISCONNECT` / `SERVER_STOPPED` 清理 `SceneTaskManager`，在 `DISCONNECT` / `OnGameEnd` 清理 `perPlayerDarknessTime`，在 `FullTrainResetTask.onCleanup()` 清空 `sectionSnapshots` 与 `collectedResetPoints`。
3. **L2 高频临时对象消除**：
   - `SceneInstanceService`：维护仅含 TTL 实例的 `expiringInstances`（无过期实例时 `expireInstances` O(1) 零分配早退）；使用有界只读 `String <-> ResourceKey<Level>` 缓存调用 `server.getLevel(key)`，彻底消除每 Tick `new HashMap<>()` + `getAllLevels()` + `location().toString()`（且不持有 `ServerLevel` 引用）；`lastDimensionByPlayer` 改用驻留的 `ResourceKey<Level>` 键消除每 20 Tick 漂移检查字符串分配；`byDimension`/`byOwner`/`byTag` 先过滤再排序并复用静态 `INSTANCE_ORDER`；`broadcastUpsert` 在循环外共享不可变 `SceneInstancesS2C` 载荷并按需构造撤销包。
   - `SceneRuntimeCoordinator` & `SreSceneContextResolver`：缓存 `ResourceKey<Level> -> String`，在大厅活跃非整秒 Tick 走零分配 `isMatchActiveOrPreparing(level)` 探测，跳过 `SceneContext` 与维度字符串重复分配。
   - `RuntimeHookGates`：缓存 `ResourceLocation -> RoleKey` 与规范化映射（`invalidate()` 全清），空玩家列表跳过集合分配，`holders()` 增加单元素 `List.of(p)` 快速路径并消除二次 `List.copyOf` 拷贝。
   - `LustComponent`：无魅惑玩家时 `getCharmed()` 零分配返回 `Set.of()`；`refreshViews()` 复用单个方法局部 `HashSet<UUID>`。
   - `CustomTaskBlockScanner`、`MatchReplayRecorder`、`MatchVisualRecorder`：`Session.tick()` 去除每 Tick `new ArrayList<>(dimensions.values())`；回放主录与视觉录各自新增对局作用域 `IdentityHashMap<MobEffect, String>` 缓存消除效果 `ResourceLocation.toString()` 重复分配。
   - `SceneRenderRuntime`：`tickDynamicInstances()` 无动态实例时零分配早退，有实例时读取只读 `instance.profileRaw()`（消除每 Tick `SceneProfile` 深拷贝）并按需分配 `desired` 映射；`resolveAnchorPosition()` 复用实例级 `double[3]` 游标消除每帧数组分配。
4. **L2 跨局/卸载/异常安全清理加固**：
   - `MatchReplayRecorder`：`reset()` 用嵌套 `try/finally` 保护并取消 `round.map` 异步任务，确保异常不遗留 `current`/`pendingFinish`/语音与音效录制器；新增 `ServerWorldEvents.UNLOAD` 监听释放卸载维度的 `current`/`pendingFinish`。
   - `MatchVoiceRecorder`：`ActiveRound.level` 改为非 final 并在 `stopCapture()` / `detachRound()` 调用 `releaseServerRefs()`，确保后台编码队列中的 `DetachedRound` 绝不滞留 `ServerLevel` 及服务端缓存引用。
   - `MatchVisualRecorder`：`stop()` 用 `try/finally` 保证 `nettyScratch.release()` 与全表清空必执行；`leave()` 无条件清理 `pendingFrames` 与 `activeViews`。
   - `ApplePassengerManifestView`：`resetSessionState()` 补清 `activeFilter`、`searchQuery`、`highlightedPlayerUuid`、`geometry`、`pendingTooltipLines`、`popoverTagBounds`、`knownEliminatedState` 与 `eliminationStampAtMs`。
   - `ReplayVisualClient` & `ClientLifecycleHandler`：新增 `ScratchBuffer.trim(4096)` 裁剪高水位缓冲；新增 `onClientGameFinished()` 与 `resetSession()` 分别接入对局结束兜底停传（保留 `stoppedRound` 防同局重启）与断线/切世界全清。
   - `SceneRenderRuntime.reset()`：同步复位 `lastCompatibilityReport`、`publishPolicy` 与 `visibleBatchPool`。

---

## 3. 自动化回归与整合验证

### 3.1 正式测试入口

| 套件 | 本轮结果 | 说明 |
| --- | --- | --- |
| L1 单元测试 | **185 / 185 通过** | 含分配和跨局残留检查 |
| L2 四组测试 | **2,091 项，2,086 通过，5 跳过，0 失败** | 常规 2,051 项，API 运行时 33 项，贪婪口袋 3 项，替换角色引导 4 项。新增 3 个测试，含末帧待写时触顶与离开同时发生 |
| L1 服务端 GameTest | **77 / 77 通过，6.437 s** | 原 69 项，新增 6 项改图、2 项交互 |
| L1 + L2 联合 GameTest | **91 / 91 通过，6.336 s** | 含上述 77 项、13 项 Core 投票测试和 1 项休息区测试。原 82 项全部保留 |
| L1 换档客户端 | **PASS** | `build/lifecycle-client/world-cycle.txt` |
| 联合图形客户端 | **PASS** | 跨维度回放会话及九轮投票，报告为 `build/lifecycle-core-client/vote-cycle.txt` |

另在独立测试世界把审核时原有的 6 个服务端复现用例加回联合套件，**97 / 97 通过，6.986 s**。其中 6 项与正式测试覆盖有重叠，不计入正式套件数量。修复后休息区胜负为 `KILLERS`，旁观者无红石输出，原版首位玩家获得 10 金币。命令改图后模板未命中旧缓存，旧任务之后的缓存和全扫结果同为 10，新旧两个通风口都已关闭。跨维度问题由正式会话测试和图形客户端覆盖。

从工作区根目录执行。常规 `build` 不启动 GameTest 或图形客户端。以下入口不依赖审核时的临时用例。图形测试要求桌面环境和客户端资产，联合测试加载 Core 的开发包。Windows 对应使用 `.\gradlew.bat`。详见 [联合测试说明](../../mods/habitrain-core/verification/lifecycle/README.md)。

```bash
cd mods/star-rail-express
./gradlew build publishToMavenLocal test --rerun --no-daemon --offline
cd ../habitrain-core
./gradlew build jar publishToMavenLocal test --rerun greedPouchTest --rerun replacementRoleBootstrapTest --rerun apiRuntimeRegressionTest --rerun --no-daemon --offline
cd ../star-rail-express
./gradlew runServer -PlifecycleGameTest --no-daemon --offline --max-workers=1
./gradlew runServer -PlifecycleGameTest -Pcca_version=6.1.3 -I ../habitrain-core/verification/lifecycle/core.init.gradle --no-daemon --offline --max-workers=1
./gradlew runClient -PlifecycleClientTest --no-daemon --offline --max-workers=1
./gradlew runClient -PlifecycleClientTest -Pcca_version=6.1.3 -I ../habitrain-core/verification/lifecycle/core.init.gradle --no-daemon --offline --max-workers=1
```

- L2 跳过 `SceneAssetBenchmarkTest` 和 `SceneDeltaBenchmarkTest` 各 1 项、`ReplayVideoExportOptionsTest` 2 项及 `ReplayVideoAudioMuxTest` 1 项。图形回归使用无声设备，WSL 下限制 `max.bg.threads=1`，没有验证实际音频输出。
- 联合测试的 32 区段诊断中，冷重置分 3 Tick，最大 5.236 ms。热重置用 1 Tick，最大 1.855 ms。缓存峰值为 539.2 KiB。这是单次重置诊断。
- 最初将耗时基准和功能测试放在同一新世界时，`partialResetLoadsUnloadedChunksIncrementallyWithoutSyncBurst` 等待 100 个加速测试 Tick 后出现两次同步兜底，当时混跑 76/77（含 1 个基准用例）。同目录原配置复跑 77/77，随后另增局部重置测试。标准独立及联合套件均通过。保留原断言和生产超时，耗时基准已隔离。冷世界下仍需关注异步区块生成时延。

### 3.2 L1 → L4 构建和门禁

| 层级 | 模组 | 构建与验证结果 | 备注 |
| :---: | --- | --- | --- |
| L1 | `star-rail-express` | `build publishToMavenLocal` **PASS** | 185/185 单测，发布主 JAR + `:dev` |
| L2 | `habitrain-core` | `build publishToMavenLocal` **PASS** | 2,091 项测试（5 跳过，0 失败） |
| L3 | `habi-role-port` | `build publishToMavenLocal` **PASS** | 含 `test` + `validateResources` |
| L3 | `habitrain-lottery` | `build publishToMavenLocal` **PASS** | 含 `test` + `verifyIndependentSkins` |
| L4 | `fengliang` | `build` **PASS** | 含 `test` + `validateResources` |
| L4 | `habitrain-skins` | `build publishToMavenLocal` **PASS** | 含 `test` + `verifySkinAssets` |
| L4 | `paths-role` | `build` **PASS** | 含 `test`（含双端字节码审计） |
| L4 | `pifu-mod` | `compileJava` + `remapJar` + `assemble` **PASS** | `:verifyPifu` 脚本依赖 Windows `powershell`，Linux 环境跳过；产物已在 `dist/` 对账通过 |
| L4 | `qihai` | `build` **PASS** | 单独 `build` 通过。本地发布需补充任务依赖，见下文 |
| L4 | `tulpa-addon` | `build` **PASS** | `compileJava` + `remapJar` + `copyReleaseJar` |
| L4 | `vanilla-override` | `build` **PASS** | 含 `test` |
| L4 | `xiaoyu` | `build` **PASS** | 63/64 校验通过（1 跳过，0 失败） |

- `python3 scripts/verify-dist.py` 对账通过。12 个可构建模组匹配，3 个 `build=false` 跳过。2 条提醒分别是 `train-double-kghua` 的依赖声明与构建开关待核对，以及 `dist/` 里还有额外的 Bing 包。
- `python3 scripts/check-upgrade-hotspots.py` 硬性检查通过。3 条提醒包括上述构建开关与 `fengliang`、`pifu-mod` 的 `defaultRequire=0`。
- `qihai` 同时执行构建和发布时，Gradle 检出元数据任务读取 `stripModDepends` 产物却未声明依赖。单独构建通过，发布时用临时初始化脚本让 `generateMetadataFileForMavenJavaPublication` 依赖 `stripModDepends`。未改动下游源码。
- `javap -v` 核对发行包内三处命令 Mixin 的目标为 `method_13620`、`method_13354`、`method_13090`，克隆写入映射为 `class_3218.method_8652`。检查 Core 包含 `VisualPackets$Pause`，测试类未进入发行包。

---

## 4. 性能复测与证据

### 4.1 同机、同图长采样

40 人综合高峰的平均 MSPT 和 P95 在三轮中均低于基线最低值。20 人局内数据未显示稳定提速。Tab 列表不再重复重建，但两种模式的平均 FPS 中位数均下降。S1-01 已完成多人基线采集，S6-02 已交付整合测试和回退记录。两项的验收只表示相关数据与材料齐全。

| 人数与工况 | 平均 MSPT | P95 MSPT | P99 MSPT | 最大单 Tick | 超过 50 ms 的 Tick 数 | 平均 TPS |
| --- | --- | --- | --- | --- | --- | --- |
| 20 人稳定局内 | 3.414 → 3.579（+4.8%） | 8.440 → 8.542（+1.2%） | 10.996 → 10.898（-0.9%） | 527.860 → 572.604 | 3 → 3 | 20.00 → 20.00 |
| 40 人综合高峰 | 6.651 → 5.913（-11.1%） | 9.327 → 8.696（-6.8%） | 12.383 → 11.057（-10.7%） | 1010.924 → 779.956 | 3 → 3 | 20.00 → 20.00 |

上表按基线 → 修复版排列。耗时单位为 ms，括号表示相对基线的变化，负值表示耗时下降。平均和分位数取三轮各自指标的中位数，最大值和超时次数覆盖同一版本同一工况全部 18,000 Tick。TPS 用实测 Tick 数除以墙钟时长，显示到小数点后两位。

- **20 人**　P95 分轮为 8.705、8.440、8.439 → 9.510、8.475、8.542 ms，P99 为 10.996、11.307、10.042 → 14.845、10.803、10.898 ms。首轮 P99 上升，平均与 P95 的中位数也略升。两版每轮均有一次超过 50 ms 的 Tick。以第 6,000 Tick 日志时间按 20 TPS 倒推，六次尖峰前后 2 秒内的 JFR 都采到了集成服 `saveEverything` 调用栈，约每 5 分钟出现一次。采样只能说明时间上相关，不能把整段耗时都归因于保存。局内客户端 P99 帧间隔中位数为 51.627 → 58.096 ms，1% Low 为 17.500 → 16.230 FPS。三轮常规结算最大 Tick 的中位数为 180.333 → 217.778 ms。
- **40 人**　P95 分轮为 9.327、10.364、9.182 → 8.532、9.018、8.696 ms，P99 为 12.383、13.336、11.590 → 10.481、11.954、11.057 ms。三轮 P99 均低于各自的基线，取值范围有交叠。每版每轮各有一次超过 50 ms 的 Tick，六次附近都采到自动保存调用栈。整组最慢 Tick 下降，但分轮最大值的中位数从 587.153 升至 743.097 ms。两版都存在明显停顿，平均 TPS 不能反映这类尖峰。
- **计算口径**　从 Fabric 服务端 Tick 开始到探针的结束回调入口计时。分位数取升序数组零基下标 `floor(N × p)`。原探针的 `avgTps` 是按 Tick 耗时截断估算的值，另附 `wallTps` 用于复核实际时长。进度表对三轮用最小至最大范围作描述性比较。范围重叠时用下拉项“差异不显著”表示无法确认稳定改善，未做统计显著性检验。单次耗时诊断不单列通过结论。

**环境与可复核材料**　沿用基线提交和第 1.1 节修复包。从同一份 `AuditWorld`、配置与统计初值创建四个独立副本，各自启动一个 JVM。两版仅替换 L1/L2 的发行包。其余 28 个顶层 JAR 的 SHA-256 均相同。91 模组含 Carpet 和测试探针，Fabric Loader 0.18.2，Minecraft 1.21.1，OpenJDK 21.0.12，`-Xmx4G`，JFR `profile`，WSL2，Intel Core i7-14650HX，24 线程。Indigo 默认渲染器，视距 6，模拟距离 5，关闭 VSync，最高 260 FPS，关闭实际音频输出。客户端按脚本驱动，另有 19 / 39 名 Carpet 假人。

每种人数、每个版本各开 3 局。每局进入 ACTIVE 后预热 600 Tick，再采 6,000 Tick。20 人固定 3 名杀手，40 人固定 5 名，其余为平民。随机修饰符仍会波动。高峰场景包含 50 个混合交互方块、双持续效果、每 100 Tick 一次全员统计标脏和视觉录制。先前试跑因仅转动视角未计为活动，在预热后第 5,400 Tick 触发挂机淘汰，已剔除。正式探针每阶段开始和每 600 Tick 模拟一次活动，逐 Tick 校验人数与 ACTIVE 状态。原客户端与玩家档均未改写。

[逐轮指标、顶层 JAR 清单、JFR 摘要和校验值](./l1-l2-measurements.json) 与 [进度表](./l1-l2-progress.xlsx) 同步。本机复核包 `build/l1-l2-verification.zip` 含测试探针源码、运行脚本、四份原始 JSON、逐 Tick / 逐帧纳秒值和自动化报告。四份 JFR 位于本机 `build/l1-l2-jfr/`，均为忽略的构建产物。解压后用 `python3 verify.py` 复算指标并核对自动化报告。分窗口结果与 JFR 摘要随文档保留。

### 4.2 Tab 与交互方块

| 40 人 Tab | 每秒重建次数 | 平均 FPS | P99 帧间隔（ms） | 1% Low（FPS） | 三轮帧间隔样本总数 |
| --- | --- | --- | --- | --- | --- |
| 速览 | 20.650 → 0.000 | 20.660 → 20.170 | 62.477 → 59.268 | 15.190 → 15.360 | 3,706 → 3,604 |
| 交互 | 21.150 → 0.000 | 21.150 → 20.440 | 58.013 → 58.905 | 16.200 → 15.860 | 3,762 → 3,641 |

同一局内交替打开速览和交互界面 3 次。每次预热 100 Tick，采 1,200 Tick，约 60 秒。取 HUD 渲染回调连续帧间隔，1% Low 用最慢 1% 帧的平均耗时换算。除样本总数外均为三轮中位数。两种界面的稳定期均未重建列表，淘汰接管和复活收回通过。速览 P99 中位数下降，交互界面略升，两个模式的 P99 三轮范围都重叠。两种模式的平均 FPS 中位数均下降，其中速览三轮都低于基线最低值。原报告的 30.4% 帧时间改善未能稳定复现。

91 模组下 40 人的 100 Tick 交互专项中，每 Tick 的范围查询从 445.8 次降到 39.0 次（-91.3%），主线程交互耗时从 1.580 ms 降到 0.525 ms（-66.8%）。修复版通过预检跳过 2,000 次无效搜索，另有 2,000 次搜索缩小了范围。多候选保留原版顺序，查询数高于修复前旧记录的 10 次/Tick。

| L1 独立条件评估 | 平均耗时 | P95 | P99 |
| --- | --- | --- | --- |
| 20 名模拟玩家 | 47.870 → 7.059 | 79.984 → 8.636 | 102.201 → 14.333 |
| 40 名模拟玩家 | 128.328 → 13.958 | 144.010 → 21.561 | 218.076 → 24.904 |

单位为微秒/批，取三轮中位数。每版每档每轮预热 1,000 批再测 6,000 批。每批 20 个无点击方块、20 个穿过条件、10 个存活人数条件，无触发动作，固定游戏时钟。此项只测条件评估。按第 1.2 节生成基线后在同一 Bash 会话执行，两个版本加载相同的[隔离基准](../../mods/star-rail-express/src/gametest/benchmark/interaction.init.gradle)。

```bash
bench="$root/mods/star-rail-express/src/gametest/benchmark"
for tree in "$out" "$root"; do
  (cd "$tree/mods/star-rail-express" && ./gradlew runServer -PlifecycleGameTest \
    -I "$bench/interaction.init.gradle" "-PinteractionBenchDir=$bench" \
    "-PappletrainSharedLibs=$root/shared-libs" --offline --no-daemon --max-workers=1)
done
```

### 4.3 其他复测结果

| 方向 | 基线 → 修复版 | 口径与限制 |
| --- | --- | --- |
| S1 扫描、统计、同步 | 空图冷扫 2 → 1，热扫 2 → 0，同名编辑后重扫 0 → 1。序列化 41 → 20 次，进入 ACTIVE 同步每轮 7 → 6 | 20 个统计文件落盘，改图后找到 5 个任务点 |
| S1 / S4 回放 | 单流触顶后 7,165 → 0 B/s，修复版下局恢复 6,588 帧。40 人轨迹结构 15.855 → 1.232 MiB | 触顶后 2 秒上传，轨迹按 24,000 Tick 模拟。另一次 200 Tick 视觉记录写入 11.659 → 15.803 KiB/s，写入量上升 |
| S2 重置 | 冷 / 热最大 Tick 分别为 68.009 → 17.643 / 20.324 → 18.368 ms。轮换 6 图缓存峰值 0.893 → 0.149 MiB | 单次 32 区段。到 ACTIVE 的冷 / 热时长分别为 3.573 → 4.213 / 1.062 → 1.204 s。内容、进度和重试通过 |
| S3 效果与角色 | 效果下行估算 73,646.8 → 124.2 B/s，角色联合计时 0.279 → 0.230 ms/Tick | 分别取 100 / 200 Tick。移除包及时送达，角色单次样本不作长期推断 |
| S4 连续结算 | 两局最大 Tick 为 135.511 → 102.064 ms | 每局 400 个 L1 事件和 120 个 L2 事件。探针读取各自副本。独立文件观察也确认从 A 的 134 个自定义标记切换为 B 的 134 个，未见旧局回写 |
| S5 镜面与移动场景 | 镜面场景 P99 为 60.263 → 56.516 ms。多背景 P99 为 52.984 → 67.077 ms | 拆镜后残留为 0。后者为 3 × 512 区段，单次 120 Tick 诊断 |
| S6 高峰分配 | 服务端线程 44.848 → 22.511（-49.8%） MiB/s，全 JVM 66.500 → 42.892（-35.5%） MiB/s | 包含高峰三局的准备和结算。十局连续测试另计，修复版首末局 GC 后存活堆 579.47 → 580.60 MiB |
| S6 GC 与开局 | 全流程 / 高峰 JFR 的 GC 最长暂停 P99 分别为 31.118 → 26.324 / 15.248 → 32.722 ms。十局开局最大 Tick 为 37.820 → 18.853 ms | 每个 JVM 独立统计 `jdk.GarbageCollection.longestPause`，含启动，剔除显式 `System.gc` 与无暂停事件 |

**分配与 GC**　高峰录制中，服务端线程分配速率下降 49.8%，有暂停的非显式 GC 从 327 次减少到 169 次，最长暂停的 P99 却从 15.248 升到 32.722 ms。全流程录制中的 P99 下降。两组各只有一对 JVM 录制，不能认定 GC 尾延迟稳定改善。

**网络计量**　视觉上传量取渲染线程创建 `VisualPackets.Frame` 时相机、HUD、轮廓三个数组的大小。效果包在服务端发送入口计数，包含 Carpet 假人通道，按字段估算未压缩字节数。两者均不含传输层开销。录像写入量单独取服务端 `VisualTape` 的逻辑字节增量。

**开局与结算**　除单次冷、热重置外，20 人三局从启动到 ACTIVE 的用时中位数为 3.462 → 3.828 s，开局最大 Tick 的中位数为 73.551 → 44.523 ms。开局单 Tick 峰值下降，总耗时增加。连续两局重负载结算的最大 Tick 下降，20 人常规结算的最大 Tick 中位数上升，这两类场景不能合并下结论。

**客户端诊断**　血迹专项中，基线每 Tick 遍历的实体列表平均长 279.27，修复版索引末 Tick 检查 93 个实体，预热后全量初始化次数为 0。前者是窗口平均，后者是末 Tick 读数，未据此计算降幅。探针为计数会遍历 `entitiesForRendering()` 的返回值，血迹与镜面耗时也含这部分开销。

S5-03 多背景场景的单帧上传峰值为 20.456 → 20.276 ms，实际采到 140 → 121 帧。修复版末帧绘制 4 / 10 批。该窗口的 P99 帧间隔上升，无法凭单次短样本确定原因。另一组普通场景仅 28 → 26 帧，两组分开记录。S5-01 需复核两种 Tab 的帧时间，S5-03 还需长窗口复测与光影、透明层画面检查。


### 4.4 修复前历史数据

以下保留原始 91 模组对照记录。优化版为 L1 `8e00d60`（SHA-256 `c425cf1701ffa6129a62a0a8e7ab87881932c6f9c5a8cce3a64f81cdb39c0672`）与 L2 `50e0606`（`c966add2f967b25f73445a2729d911677839e452d36a31581b59ab7a5125ff58`）。这组数据仅用于追溯原验收结论。修复版见本节前面的长采样。

- 原 20 人每轮 400 Tick，约 20 秒。三轮 P95 中位数 **8.131 → 8.691 ms，增加 6.9%**，首轮 P99 为 9.391 → 12.156 ms。
- 原 40 人每轮 200 Tick，约 10 秒。P99 三轮中位数 **13.057 → 10.503 ms，下降 19.6%**。平均与 P95 是合并窗口指标，两者不可混用。
- 原 Tab 速览与交互各 5 秒，交互界面仅 99 / 103 帧。以上短样本不单独用于判断长期收益。

| 任务 | 测试场景与人数 | 核心指标 | 基线（优化前） | 优化后（S1～S6） | 变化 / 改善 | 回归与功能核验 |
| --- | --- | --- | ---: | ---: | :---: | --- |
| `S1-01` | 经典模式 20 人 · 3 轮×400 Tick（中位数） | 平均 MSPT / P99 MSPT / 平均 TPS | `3.688 ms` / `10.555 ms` / `20.0` | `3.586 ms` / `10.288 ms` / `20.0` | `-2.8%` / `-2.5%` / 满 `20 TPS` | P95 上升，详见上文 |
| `S1-02` | 空图冷启动 / 热命中 / 同名改图（20 人） | 全量扫描次数（冷 / 热 / 改图后） | `2` / `2` / `0`（漏扫） | `1` / `0` / `1`（任务点 `4→5`） | `-50%` / `-100%` / 失效修复 | L2 切换至 `v2:<sha256>:2`（最长分片 `319 µs`） |
| `S1-03` | 20 人统计全员标脏 + 7s 存盘/同步 + `syncTo` | 人均序列化（总量 / 主机含 `syncTo`） | `2.05`（`41` / `3`） | `1.00`（`20` / `1`） | `-51.2%`（主机 `-66.7%`） | `20/20` 磁盘 JSON 文件完整落盘 |
| `S1-04` | 20 人 3 轮进入 ACTIVE | `initializeGame` 世界状态同步次数 | `[7, 7, 7]` | `[6, 6, 6]` | `-14.3%`（ACTIVE 重复广播 `2→1`） | 存活/旁观/中途加入可见性一致 |
| `S1-05` | 20 人真实视觉录制 20 Hz 转视角触顶后 | 触顶后 2s 新增视觉上传量 | `1,843 B/s`（`38` 帧） | `0 B/s`（`0` 帧） | **`-100.0%`** | 第 3 局自动恢复录制（`460` 帧） |
| `S2-01` | 32 区段大地图冷启 / 热启 / 切 6 图（20 人） | 冷启最大 Tick / 热启最大 Tick / 切图缓存峰值 | `54.866 ms` / `25.605 ms` / `0.893 MiB` | `17.330 ms` / `16.803 ms` / `0.149 MiB` | **`-68.4%`** / **`-34.4%`** / **`-83.3%`** | `startGame` `31.46→8.43 ms`；热启总时长 `1.07→1.39 s`；偏移/进度单调/取消重试全过 |
| `S3-01` | 50 混合交互方块 × 40 人（100 Tick） | 实体范围查询数 / 交互主线程耗时 | `441.6 次/Tick` / `1.314 ms/Tick` | `10.0 次/Tick` / `0.435 ms/Tick` | **`-97.7%`** / **`-66.9%`** | 预检跳过 `2,000`、缩范围 `2,000`、复用全局计数 `87,107` |
| `S3-02` | 40 人持续双自定义效果（100 Tick 稳态） | 效果包速率 / 下行字节速率 | `11,544.4 包/s` / `72,308.8 B/s` | `18.0 包/s` / `114.0 B/s` | **`-99.84%`** / **`-99.84%`** | `SyncedPlayerEffectService` 稳态 `0 包 / 0 B`；移除即发 `3,200` 包 |
| `S3-03` | 40 人对局角色回调与世界循环（200 Tick） | 联合回调累计耗时 | `0.262 ms/Tick` | `0.273 ms/Tick` | 增加约 `0.011 ms` | `/habitrain roleapi perf` 累计+分位数与同 Tick 换角一致性通过 |
| `S4-01` | 40 人×20 分钟语音轨迹 + 200 Tick 视觉录制 | 轨迹留存实堆增量（结构字节） / 视觉均值 | `16.069 MiB`（`15.855 MiB`） / `11.079 KiB/s` | `6.104 MiB`（`1.232 MiB`） / `12.436 KiB/s` | **`-62.0%`**（结构 **`-92.2%`**） / 无损精度 | `RetentionMetrics` `4.041 MiB`；视觉分项 HUD 差分节省 `103.1 KiB` |
| `S4-02` | 40 人连续两局重负载结算（各 400 L1+120 L2 事件） | 连续结算最大 Tick（`finalizeGame` 耗时） | `130.587 ms`（`124.814 ms`） | `124.112 ms`（`118.515 ms`） | `-5.0%` | 19 次 JSON 序列化（`0.15–9.56 ms`）与原子写盘（`0.37–1.74 ms`）100% 离线异步，第二局无覆盖 |
| `S5-01` | 40 人 Tab 速览 / 交互界面（各 5s 实机渲染） | 重建频次（速览 / 交互） / 速览 P99 帧时间 | `17.60` / `20.01 次/s` / `93.174 ms` | `0.00` / `0.00 次/s` / `64.818 ms` | **`-100%`** / **`-30.4%`** | 速览 1% Low `10.73→15.43 FPS`（`+43.8%`）；`PerfStats` 缓存命中 `335/336`；复活即时收回权限 |
| `S5-02` | 40 人 + 12 镜面（3 面）+ 30 尸体 + `BloodMain` | 1% Low FPS / P99 帧时间 / 血迹实体检查 | `17.37 FPS` / `56.341 ms` / `282 个/Tick` | `19.38 FPS` / `51.337 ms` / `97 个/Tick` | **`+11.6%`** / **`-8.9%`** / **`-65.6%`** | `BloodEntityIndex` 稳态 `seedScanCount=0`；`mirrorAvgTick -16.7%`；拆镜残留 `0` |
| `S5-03` | 3×512 区段分批多背景移动场景（20.33 MiB VRAM） | 网格上传峰值 / 渲染 P99 帧时间 / 1% Low | `19.207 ms/帧` / `44.099 ms` / `22.53 FPS` | `19.046 ms/帧` / `41.972 ms` / `23.77 FPS` | `-0.8%` / **`-4.8%`** / **`+5.5%`** | 空间裁剪 `6/10` 批（`19.41 MiB`），4 槽 LRU 透明排序命中 `614/631`（`97.3%`，末帧 `24.9 µs`），多缓冲让出末帧 `3.239 ms` |
| `S6-01` | 40 人综合峰值 + 全链路 JFR + 连续十局 | 服务端分配速率（全 JVM） / JFR 自然 GC P99 | `47.385`（`84.575`）`MiB/s` / `38.595 ms` | `31.134`（`67.845`）`MiB/s` / `26.882 ms` | **`-34.3%`**（`-19.8%`） / **`-30.3%`** | 峰值自然 GC 次数 `19→13`（P99 `16→14 ms`）；JFR 服务端总分配 `-441.7 MiB`（`String -23.1%`、`Vec3 -9.1%`）；十局存活堆 `574.11→575.45 MiB`（Δ `+1.34 MiB`，仅覆盖十局） |
| `S6-02` | 91 模组 40 人综合峰值（3 轮×200 Tick = 600 Tick） | 峰值平均 / P95 / P99 MSPT / 平均 TPS | `5.720` / `8.290` / `13.057 ms` / `20.0` | `4.677` / `6.906` / `10.503 ms` / `20.0` | **`-18.2%`** / **`-16.7%`** / **`-19.6%`** / 满 `20 TPS` | 三轮分轮全部改善（R1 `13.47→12.10`、R2 `10.59→9.07`、R3 `13.06→10.50 ms`）；十局开局最大 Tick 峰值 `46.31→14.44 ms`（`-68.8%`） |

## 5. 取舍和验证边界

- 历史对照里，S2 分时预算让热启动从 1.068 s 增至 1.391 s。验收同时看最长 Tick 与可操作总时长。S4 结算还包含玩家重置和下游回调，异步写盘无法消除全部停顿。S5 单个网格缓冲的原子上传仍会造成帧尖峰。
- 热路径只复用单组件、单局或主线程内的缓冲。`PlayerStatsManager.get(UUID)` 保留按需创建条目的语义。`RuntimeHookGates` 保留逐 Tick 检查，避免遗漏外部角色变更。语音轨迹使用分段数组，超长局仍需关注 `RetentionMetrics`。场景轻量元数据随客户端会话重置。
- 91 模组测试使用本地集成服务器和模拟玩家，未覆盖公网多人延迟、Iris 光影、逐帧视觉验收及真实音频输出。十局堆变化不能排除更长时间的泄漏。
- `pifu-mod` 的 Windows PowerShell 审计未运行，在 Windows 可用 `.\gradlew.bat verifyPifu --no-daemon` 补验。`train-double-kghua`、`cheese-role-pack`、`bing` 按清单跳过，发版前需独立加载验证。
