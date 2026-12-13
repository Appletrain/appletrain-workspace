# Appletrain｜L1 与 L2 性能优化交付与回退记录（S1～S6）

> **更新日期**：2026-12-13 · **当前状态**：S1～S6 代码优化、自动化功能回归、L1→L4 全量整合构建及 91 模组实机测试客户端同条件性能对照与 JFR 补采已全部完成；进度表全部 **16 / 16 项已验收**。
> **关联文档**：[性能分析与六阶段计划](./l1-l2-performance.md) · [进度与对照表](./l1-l2-progress.xlsx)

---

## 1. 版本基线、产物校验与回退点

### 1.1 代码基线与产物

| 分层 | 仓库路径 | Mod ID & 版本 | 基线提交（回退点） | 本轮工作树状态 | 发行产物（`dist/`） | SHA-256 |
| --- | --- | --- | :---: | --- | --- | --- |
| L1 | `mods/star-rail-express` | `starrailexpress` `5.0.0` | `4c43eef` | 35 改 + 23 新（含测试） | `dist/star_rail_express-5.0.0.jar` | `c425cf1701ffa6129a62a0a8e7ab87881932c6f9c5a8cce3a64f81cdb39c0672` |
| L2 | `mods/habitrain-core` | `habitrain_core` `2.1.2` | `a372598` | 38 改 + 16 新（含测试） | `dist/habitrain_core-2.1.2.jar` | `c966add2f967b25f73445a2729d911677839e452d36a31581b59ab7a5125ff58` |

> **工具链环境**：Minecraft `1.21.1`（Official Mojang Mappings）、Java `21`（OpenJDK 21）、Fabric Loom `1.17.13`、Fabric Loader `0.19.3` / `0.18.2+`、Fabric API `0.116.13+1.21.1`。
> **多仓边界核验**：本轮（S1～S6）仅修改 `mods/star-rail-express` 与 `mods/habitrain-core` 两个仓库及顶层 `docs/`，其余 13 个 `mods/*` 子仓库零代码改动。

### 1.2 回退操作指南

- **整包快速回退至评审基线**：
  1. L1：`git -C mods/star-rail-express checkout -- .` 并清理本次新增未追踪文件（可先 `git stash -u` 备份），随后运行 `cd mods/star-rail-express && ./gradlew build publishToMavenLocal --no-daemon`。
  2. L2：`git -C mods/habitrain-core checkout -- .` 并清理本次新增未追踪文件（可先 `git stash -u` 备份），随后运行 `cd mods/habitrain-core && ./gradlew build publishToMavenLocal --no-daemon`。
  3. 重新执行工作区根 `./build-all.sh`（Windows：`.\build-all.ps1`）与 `python3 scripts/verify-dist.py` 刷新 `dist/`。
- **按阶段/方向独立回退边界**：
  - **S1-02（任务扫描）**：`MapContentVersion`、`MapScanner`、`MapScannerManager`、`CustomTaskBlockScanner`、`CustomTaskBlockDiskCache`、`MapScannerMixin`（注意 L1/L2 同步回退，避免版本接口漂移）。
  - **S1-03（统计快照）**：仅 L1 `PlayerStats`、`PlayerStatsManager`。
  - **S1-04（ACTIVE 去重）**：仅 L1 `GameUtils`。
  - **S1-05 / S4-01（回放触顶停传与常态开销）**：仅 L2 `VisualTape`、`VisualFrames`、`MatchVisualRecorder`、`MatchReplayRecorder`、`MatchVoiceRecorder`、`WorldEntityRecorder`、`ReplayMapCapture`、`ReplayVisualClient`。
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

## 2. S1～S6 实施总览与 S6-01 专项明细

| 阶段 | 任务 | 分层 | 核心实施内容摘要 |
| --- | --- | :---: | --- |
| S1 | S1-02 ～ S1-05 | L1 + L2 | 任务点空集重扫消除与 v2 版本磁盘缓存；统计同版本 JSON 单次序列化与错峰；移除 ACTIVE 重复同步；回放单流/整局触顶停传与同局防重启。 |
| S2 | S2-01 | L1 + L2 | 跨区块边界区段复用、64 MiB LRU 模板缓存与在用租约、5 ms 共享主线程预算分时烘焙/恢复/复位、限量异步预取与 L2 投票进度清理。 |
| S3 | S3-01 ～ S3-03 | L1 + L2 | 交互方块三值区间查询规划与同 Tick 世界计数复用；6 路每 10 Tick 效果全服广播合并为变化/续期/追踪补发单遍同步；角色回调累计耗时与 p50/p95/p99 分位数及同 Tick 换角一致性。 |
| S4 | S4-01 ～ S4-02 | L1 + L2 | 回放分块无拷贝 `ChunkedByteSink` 与分项字节遥测、零分配帧校验、角色/手持物缓存、分段原始数组语音位置历史；L1 不可变快照有序异步原子落盘与停服排空、L2 音效预算探测与事件排序后台化。 |
| S5 | S5-01 ～ S5-03 | L1 + L2 | 乘员舱单按变化/按 Tick 增量刷新与权限收回即时清视图；客户端血迹实体索引与镜面区块差分同步/错峰校验；移动场景上传预算防过冲、4 槽 LRU 透明排序缓存、Arvo 视锥裁剪与完整遥测。 |
| **S6** | **S6-01** | **L1 + L2** | **高频临时对象消除 + 全链路跨局/断线/卸载引用残留治理（详见下节）**。 |
| **S6** | **S6-02** | **L1 + L4** | **L1→L4 整合构建、双端单测与联合 GameTest 回归、门禁核验及交付/回退/压测执行手册收口**。 |

### S6-01 分配优化与跨局清理改动明细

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

## 3. 自动化功能回归与全量整合构建结果

### 3.1 L1 与 L2 自动化测试结果

| 套件 | 执行命令 | 结果 | 新增 S6 覆盖重点 |
| --- | --- | --- | --- |
| L1 单元测试 | `cd mods/star-rail-express && ./gradlew build publishToMavenLocal --no-daemon --offline` | **185 / 185 通过（0 失败）** | `S6AllocationAndRetentionTest`（6 项：任务/环境/效果同步零分配 ASM 守卫、客户端主线程断线清理守卫、场景任务缓存等价、10 局效果跟踪与场景任务无残留） |
| L2 单元测试 | `cd mods/habitrain-core && ./gradlew build jar publishToMavenLocal --no-daemon --offline` | **2,088 项（2,083 通过、5 跳过、0 失败）**（含 `apiRuntimeRegressionTest` 33、`greedPouchTest` 3、`replacementRoleBootstrapTest` 4） | `S6SceneAllocationAndRetentionTest`（3 项：无 TTL 零遍历早退、定时过期/迁移/排序/载荷复用、10 局场景实例无残留及 6 项 ASM 零分配守卫）、`S6ReplayAndClientTenRoundRetentionTest`（4 项：10 局语音剥离零 `ServerLevel` 引用、视觉 `stop` 异常清理、10 局舱单重置、10 局 `RuntimeHookGates` 失效）、`ReplayVisualClientCapTest` 扩展（1 项：10 局客户端对局结束兜底停传） |
| L1 独立服务端 GameTest | `cd mods/star-rail-express && ./gradlew runServer -PlifecycleGameTest --no-daemon --offline --max-workers=1 --console=plain` | **69 / 69 通过（5.886 s）** | `S6MultiRoundRetentionGameTest`：真实 Minecraft 1.21.1 服务端连续 10 局，验证任务完成与并行任务撤回等价、黑暗/场景任务/伪装映射断线与 `OnGameEnd` 零残留、模板缓存 0 滞留租约且在预算内、异步回放落盘排空 |
| L1 + L2 联合服务端 GameTest | `cd mods/star-rail-express && ./gradlew runServer -PlifecycleGameTest -Pcca_version=6.1.3 -I ../habitrain-core/verification/lifecycle/core.init.gradle --no-daemon --offline --max-workers=1 --console=plain` | **82 / 82 通过（6.703 s）** | 覆盖 L1 全部 69 项 + L2 12 项 `CoreVoteProbe` + `S6MultiRoundRetentionGameTest` 全绿 |

### 3.2 全量整合构建（L1 → L4）与工作区门禁

| 层级 | 模组 | 构建与验证结果 | 备注 |
| :---: | --- | --- | --- |
| L1 | `star-rail-express` | `build publishToMavenLocal` **PASS** | 185/185 单测，发布主 JAR + `:dev` |
| L2 | `habitrain-core` | `build publishToMavenLocal` **PASS** | 2,088 项单测（0 失败） |
| L3 | `habi-role-port` | `build publishToMavenLocal` **PASS** | 含 `test` + `validateResources` |
| L3 | `habitrain-lottery` | `build publishToMavenLocal` **PASS** | 含 `test` + `verifyIndependentSkins` |
| L4 | `fengliang` | `build` **PASS** | 含 `test` + `validateResources` |
| L4 | `habitrain-skins` | `build publishToMavenLocal` **PASS** | 含 `test` + `verifySkinAssets` |
| L4 | `paths-role` | `build` **PASS** | 含 `test`（含双端字节码审计） |
| L4 | `pifu-mod` | `compileJava` + `remapJar` + `assemble` **PASS** | `:verifyPifu` 脚本依赖 Windows `powershell`，Linux 环境跳过；产物已在 `dist/` 对账通过 |
| L4 | `qihai` | `build` **PASS** | 含 `stripModDepends` + `test` |
| L4 | `tulpa-addon` | `build` **PASS** | `compileJava` + `remapJar` + `copyReleaseJar` |
| L4 | `vanilla-override` | `build` **PASS** | 含 `test` |
| L4 | `xiaoyu` | `build` **PASS** | 63/64 校验通过（1 跳过，0 失败） |

- **门禁 #4（`python3 scripts/verify-dist.py`）**：`[PASS] dist/ verified: 12 buildable active mods matched, 3 build=false skipped`（`bing`、`cheese-role-pack`、`train-double-kghua` 按 Manifest 声明跳过）。
- **门禁 #5（`python3 scripts/check-upgrade-hotspots.py`）**：`[PASS] Upgrade hotspot hard gates passed.`
- **生产 Mixin 重映射核验**：经 `javap -v` 校验 `dist/star_rail_express-5.0.0.jar` 内 `MirrorClientLevelMixin` 已正确重映射至 `Lnet/minecraft/class_638;`（`ClientLevel`）与 `method_16109`（`setBlocksDirty`）。
- **进程清理核验**：构建与 GameTest 结束后 `ps` 确认零残留 Java / Gradle 守护进程。

---

## 4. 实机性能基准对照实测与全量验收结果

> **固定测试环境与变量**：
> - **对比版本**：基线（L1 `4c43eef` + L2 `a372598`）vs 优化版（`dist/star_rail_express-5.0.0.jar` + `dist/habitrain_core-2.1.2.jar`，SHA-256 见第 1.1 节），其余 89 个模组（共 91 模组完整整合包）与世界初始状态完全一致。
> - **硬件与 JVM**：Intel Core i7-14650HX（24 线程）、13 GiB 内存、NVIDIA GeForce RTX 4060 Laptop GPU（8 GiB）、Linux x86_64（WSL2）、OpenJDK `21.0.12`、`-Xmx4G -XX:StartFlightRecording=settings=profile`。
> - **客户端与人群口径**：集成测试客户端 `1` 名真人客户端 + `19 / 39` 名 Carpet 假人（20 人与 40 人两档），关闭 VSync（`enableVsync:false`、`maxFps:260`）、视距 `6`、模拟距离 `5`、Indigo 默认渲染器（未安装 Iris 光影）。每次运行前后均独立克隆干净世界并还原原始客户端配置与模组目录。

### 4.1 S1～S6 核心对照实测汇总

| 任务 | 测试场景与人数 | 核心指标 | 基线（优化前） | 优化后（S1～S6） | 变化 / 改善 | 回归与功能核验 |
| --- | --- | --- | ---: | ---: | :---: | --- |
| `S1-01` | 经典模式 20 人 · 3 轮×400 Tick（中位数） | 平均 MSPT / P99 MSPT / 平均 TPS | `3.688 ms` / `10.555 ms` / `20.0` | `3.586 ms` / `10.288 ms` / `20.0` | `-2.8%` / `-2.5%` / 满 `20 TPS` | 三轮分轮原始值（R1/R2/R3）及 JFR 已入表 |
| `S1-02` | 空图冷启动 / 热命中 / 同名改图（20 人） | 全量扫描次数（冷 / 热 / 改图后） | `2` / `2` / `0`（漏扫） | `1` / `0` / `1`（任务点 `4→5`） | `-50%` / `-100%` / 失效修复 | L2 切换至 `v2:<sha256>:2`（最长分片 `319 µs`） |
| `S1-03` | 20 人统计全员标脏 + 7s 存盘/同步 + `syncTo` | 人均序列化（总量 / 主机含 `syncTo`） | `2.05`（`41` / `3`） | `1.00`（`20` / `1`） | `-51.2%`（主机 `-66.7%`） | `20/20` 磁盘 JSON 文件完整落盘 |
| `S1-04` | 20 人 3 轮进入 ACTIVE | `initializeGame` 世界状态同步次数 | `[7, 7, 7]` | `[6, 6, 6]` | `-14.3%`（ACTIVE 重复广播 `2→1`） | 存活/旁观/中途加入可见性一致 |
| `S1-05` | 20 人真实视觉录制 20 Hz 转视角触顶后 | 触顶后 2s 新增视觉上传量 | `1,843 B/s`（`38` 帧） | `0 B/s`（`0` 帧） | **`-100.0%`** | 第 3 局自动恢复录制（`460` 帧） |
| `S2-01` | 32 区段大地图冷启 / 热启 / 切 6 图（20 人） | 冷启最大 Tick / 热启最大 Tick / 切图缓存峰值 | `54.866 ms` / `25.605 ms` / `0.893 MiB` | `17.330 ms` / `16.803 ms` / `0.149 MiB` | **`-68.4%`** / **`-34.4%`** / **`-83.3%`** | `startGame` `31.46→8.43 ms`；热启总时长 `1.07→1.39 s`；偏移/进度单调/取消重试全过 |
| `S3-01` | 50 混合交互方块 × 40 人（100 Tick） | 实体范围查询数 / 交互主线程耗时 | `441.6 次/Tick` / `1.314 ms/Tick` | `10.0 次/Tick` / `0.435 ms/Tick` | **`-97.7%`** / **`-66.9%`** | 预检跳过 `2,000`、缩范围 `2,000`、复用全局计数 `87,107` |
| `S3-02` | 40 人持续双自定义效果（100 Tick 稳态） | 效果包速率 / 下行字节速率 | `11,544.4 包/s` / `72,308.8 B/s` | `18.0 包/s` / `114.0 B/s` | **`-99.84%`** / **`-99.84%`** | `SyncedPlayerEffectService` 稳态 `0 包 / 0 B`；移除即发 `3,200` 包 |
| `S3-03` | 40 人对局角色回调与世界循环（200 Tick） | 联合回调累计耗时 | `0.262 ms/Tick` | `0.273 ms/Tick` | 差异 `<0.011 ms`（极低负载噪声内） | `/habitrain roleapi perf` 累计+分位数与同 Tick 换角一致性通过 |
| `S4-01` | 40 人×20 分钟语音轨迹 + 200 Tick 视觉录制 | 轨迹留存实堆增量（结构字节） / 视觉均值 | `16.069 MiB`（`15.855 MiB`） / `11.079 KiB/s` | `6.104 MiB`（`1.232 MiB`） / `12.436 KiB/s` | **`-62.0%`**（结构 **`-92.2%`**） / 无损精度 | `RetentionMetrics` `4.041 MiB`；视觉分项 HUD 差分节省 `103.1 KiB` |
| `S4-02` | 40 人连续两局重负载结算（各 400 L1+120 L2 事件） | 连续结算最大 Tick（`finalizeGame` 耗时） | `130.587 ms`（`124.814 ms`） | `124.112 ms`（`118.515 ms`） | `-5.0%` | 19 次 JSON 序列化（`0.15–9.56 ms`）与原子写盘（`0.37–1.74 ms`）100% 离线异步，第二局无覆盖 |
| `S5-01` | 40 人 Tab 速览 / 交互界面（各 5s 实机渲染） | 重建频次（速览 / 交互） / 速览 P99 帧时间 | `17.60` / `20.01 次/s` / `93.174 ms` | `0.00` / `0.00 次/s` / `64.818 ms` | **`-100%`** / **`-30.4%`** | 速览 1% Low `10.73→15.43 FPS`（`+43.8%`）；`PerfStats` 缓存命中 `335/336`；复活即时收回权限 |
| `S5-02` | 40 人 + 12 镜面（3 面）+ 30 尸体 + `BloodMain` | 1% Low FPS / P99 帧时间 / 血迹实体检查 | `17.37 FPS` / `56.341 ms` / `282 个/Tick` | `19.38 FPS` / `51.337 ms` / `97 个/Tick` | **`+11.6%`** / **`-8.9%`** / **`-65.6%`** | `BloodEntityIndex` 稳态 `seedScanCount=0`；`mirrorAvgTick -16.7%`；拆镜残留 `0` |
| `S5-03` | 3×512 区段分批多背景移动场景（20.33 MiB VRAM） | 网格上传峰值 / 渲染 P99 帧时间 / 1% Low | `19.207 ms/帧` / `44.099 ms` / `22.53 FPS` | `19.046 ms/帧` / `41.972 ms` / `23.77 FPS` | `-0.8%` / **`-4.8%`** / **`+5.5%`** | 空间裁剪 `6/10` 批（`19.41 MiB`），4 槽 LRU 透明排序命中 `614/631`（`97.3%`，末帧 `24.9 µs`），多缓冲让出末帧 `3.239 ms` |
| `S6-01` | 40 人综合峰值 + 全链路 JFR + 连续十局 | 服务端分配速率（全 JVM） / JFR 自然 GC P99 | `47.385`（`84.575`）`MiB/s` / `38.595 ms` | `31.134`（`67.845`）`MiB/s` / `26.882 ms` | **`-34.3%`**（`-19.8%`） / **`-30.3%`** | 峰值自然 GC 次数 `19→13`（P99 `16→14 ms`）；JFR 服务端总分配 `-441.7 MiB`（`String -23.1%`、`Vec3 -9.1%`）；十局存活堆 `574.11→575.45 MiB`（Δ `+1.34 MiB` 平缓无泄漏） |
| `S6-02` | 91 模组 40 人综合峰值（3 轮×200 Tick = 600 Tick） | 峰值平均 / P95 / P99 MSPT / 平均 TPS | `5.720` / `8.290` / `13.057 ms` / `20.0` | `4.677` / `6.906` / `10.503 ms` / `20.0` | **`-18.2%`** / **`-16.7%`** / **`-19.6%`** / 满 `20 TPS` | 三轮分轮全部改善（R1 `13.47→12.10`、R2 `10.59→9.07`、R3 `13.06→10.50 ms`）；十局开局最大 Tick 峰值 `46.31→14.44 ms`（`-68.8%`） |

> 完整原始分轮数据（40 行对照指标）、各阶段验收状态与推进记录已回填至 [l1-l2-progress.xlsx](./l1-l2-progress.xlsx)；测试客户端已还原至测试前原始模组与配置且 `ps` 确认零残留 Java / Gradle 进程。

---

## 5. 架构取舍、限制与残余风险

1. **实测环境边界与发现的后续热点**：
   - **人群与渲染口径边界**：本轮 S1～S6 对照全部在本地 91 模组集成测试客户端（`1` 真人客户端 + `19/39` Carpet 假人、Indigo 默认渲染器）完成，尚未覆盖公网多真人并发带宽抖动与 Iris 光影管线；实机光影目视验收留作发版前抽检项。
   - **S2-01 分时预算取舍**：5 ms 共享主线程预算将 32 区段大地图冷/热启最大 Tick 分别压低 `68.4%` 与 `34.4%`（消除 `>50 ms` 掉 TPS 尖峰），代价是端到端确认到可操作总时长增加约 `0.32–0.44 s`，属预期平滑消峰权衡。
   - **S4-02 剩余结算耗时归因**：`ReplayStorage` 已将 100% 的 `game_replay.json` 序列化（`0.15–9.56 ms`）与原子写盘（`0.37–1.74 ms`）移出主线程；`finalizeGame` 剩余约 `115 ms` 来自 40 人对局状态重置与 L3/L4 赛后回调，可作为后续专项剖析对象。
   - **S5-03 单大缓冲原子上传下界**：单个 `MeshData` 无法再切分，当前 GL 驱动下最大单个分批缓冲原子上传耗时约 `19 ms`，故单帧峰值降幅有限（`-0.8%`），而多缓冲连续帧已成功按 EWMA 预算让出至 `3.24 ms/帧` 并触发 `6/10` 批裁剪与 `97.3%` 透明排序缓存命中。
   - **JFR 揭示的新一轮 L4 热点**：优化后 `ChunkSectionPaletteResetEngine.applySubBoxDiff` 与 `MatchVoiceRecorder.recordTick` 已退出服务端 JFR 前十热点；当前排前的服务端模组热点已转移至 L4（如 `habitrain_skins` `SkinStateCoordinator.fingerprint` 与 `qihai` 训练场/角色检测），为下一阶段跨层优化提供明确输入。
2. **刻意未引入全局跨局对象池**：遵循方向 12 原则，所有复用缓冲均限定在单组件/单对局/单服务端主线程生命周期内，且在 `finally` 或 `stop()`/`reset()` 显式清空外部实体与世界引用，避免引入跨局对象泄漏或并发串扰。
3. **保守保留的兼容边界**：
   - `PlayerStatsManager.get(UUID)` 维持原按需创建条目语义（未更改公开方法契约，且 `saveLocalBlocking` 已有 `!localLoaded && !localDirty` 守卫防止未加载空条目落盘）。
   - `RuntimeHookGates.refreshActiveRoles()` 保留每 Tick 级联检查（仅缓存 `RoleKey` 与规范化结果及单元素快速路径），避免外部未递增 `CollisionRuntimeCache` 纪元的动态角色改动被跨 Tick 缓存掩盖。
   - `MatchVoiceRecorder.PlayerPosTrack` 已在 S4 采用 256 采样分段原始数组与 0.2 格静止去重，但未加硬分段截断上限；超长多小时对局的留存量需在实测时按 `RetentionMetrics` 复核。
   - `SceneRenderRuntime.manifestsByHash` / `compatibilityReportsByHash` 在对局结束不执行整库 `reset()` 时仅保留轻量元数据，断线或切世界时由 `reset()` 全清。
4. **环境与待补验证项**：
   - `mods/pifu-mod` 的 `:verifyPifu` 任务依赖 Windows `powershell`，在 Linux 上仅验证了 `compileJava` / `remapJar` / `assemble` 与 `dist/` 对账；如需校验 `:verifyPifu`，需在 Windows 跑 `.\gradlew.bat verifyPifu --no-daemon`。
   - `mods/star-rail-express` 的客户端换档集成测试（`runClient -PlifecycleClientTest`）与 Core 联合客户端投票探针（`CoreVoteClientProbe`）依赖图形显示与客户端资产，需在带桌面环境的机器上与实机光影/镜面/Tab 视觉验收一并执行。
   - `train-double-kghua`、`cheese-role-pack`、`bing` 三个在 `workspace.manifest.json` 中标为 `build: false` 的模组尚未纳入 `build-all` 自动化构建，整合包发版前需同步做上线加载冒烟。
