# Build, Publish & Testing (`star-rail-express`)

> 源码依据：`mods/star-rail-express/build.gradle`、`settings.gradle`、`gradle.properties`、`.github/workflows/build.yml`、`src/test/java/`。

---

## 1. 工具链、依赖与 `shared-libs/` 解析

- **坐标与版本**：`org.agmas:star_rail_express:5.0.0`（`rootProject.name = 'star_rail_express'`）。
- **工具链**：Fabric Loom `1.17.13`、Java `21`、Minecraft `1.21.1`（Official Mojang Mappings）、Fabric Loader `0.19.3`、Fabric API `0.116.13+1.21.1`、`org.gradle.jvmargs=-Xmx4G`、`configuration-cache=false`、`caching=true`、`parallel=true`。
- **内嵌 JiJ（`include`）**：`mixinsquared-fabric:0.3.7-beta.1`、`tinypinyin:2.0.3`。
- **第三方外部 JAR（`resolveVendorJar`）**：按 `-PappletrainSharedLibs` → `$APPLETRAIN_SHARED_LIBS` → `libs/` → `../../shared-libs/` 解析 5 个 JAR：`ratatouille-1.4.3-1.21.1.jar`、`wathe-1.3.2.jar`、`sre-lib-1.0.3.jar`、`fabric-carpet-1.21-1.4.147+v240613.jar`、`exposure-fabric-1.21.1-1.9.11.jar`。
- **注意**：`gradle.properties` 中遗留的 `midnightlib_version`、`yacl_version`、`janksonVersion`、`ratatouille_version` 均未被 `build.gradle` 引用（Ratatouille 文件名在 `build.gradle` 中显式指定）。

---

## 2. 构建、双成品发布与 CI

```bash
cd mods/star-rail-express
./gradlew build publishToMavenLocal --no-daemon
```

- **Maven 双制品发布（`mavenJava`）**：
  - 同时发布重映射成品 JAR + `sourcesJar` **以及**未重映射的 named `:dev` classifier JAR（`artifact(tasks.named("jar")) { classifier = "dev" }`）。
  - 凡修改 L1 代码且需本地联调 L2–L4，**必须**执行 `publishToMavenLocal`，确保 `habitrain-core`、`habitrain-skins`、`paths-role` 消费的 `:dev` 与 `habitrain-lottery` 消费的主 JAR 同步更新。
- **成品归集与校验和**：
  - `copyDistJar`（挂载 `assemble`）：复制 `remapJar` 到 `-PappletrainDistDir` → `../../dist`（若存在）→ `build/release`。
  - `generateSha256`（`build.finalizedBy`）：输出 `<jar>.sha256` 并滚动维护最近 20 条哈希至 `hashes/hash-list.txt`（上限 `max-hashes-caches=20`）。
- **CI（`.github/workflows/build.yml`）**：JDK 21 Temurin，从 `Appletrain/appletrain-workspace` 下载 `vendor-libs-v1` 到 `libs/`，运行 `./gradlew build --no-daemon -Ponline`，`push` 至 `main` 时发布到 `Appletrain/star-rail-express` GitHub Packages。

---

## 3. 10 个单测与字节码回归套件（`src/test/java`，JUnit 5）

| 测试类 | 守卫范围 |
| --- | --- |
| `Overhaul500VerificationTest` | 5.0.0 架构不变量：单次令牌、限流、`SparseRoleSlotKey` 注册、无损画板、`ShopPriceTable` 确定性 SHA-256、已删 MySQL/旧冗余类缺席确认 |
| `SREDlcCodeReviewRegressionTest` | JSON 无 BOM 校验、`fabric.mod.json` 与 Mixin 双端隔离、ASM 专用服无客户端描述符检查、C2S 解码边界、`modPacketVersion == "5.0.0"` |
| `RoleAuditFixesRegressionTest` | 语言文件 BOM/占位符、Voodoo 同步、已删 CCA 缺席、稀疏槽位预加载、公告文本查表 |
| `RoleReviewWaveFixesRegressionTest` | `SRERole` 占位/杀手缓存、`RoleSkill.unregister` 清理、血迹距离、专用服/日志字节码与强杀 Mixin 一致性 |
| `CollisionPerformanceOptimizationTest` | ASM 校验热点碰撞/规则类零 `Stream#anyMatch`、尸体不推动、`TrackedRuleList` 缓存与空间 AABB 等价性 |
| `CreativeGunShootingRegressionTest` | 创造模式开枪防护字节码回归 |
| `SniperReloadContractTest` | 特警狙击枪装弹按键绑定（`key.starrailexpress.sniper_reload` / `R`）、客户端→服务端 `120` tick 冷却契约与 `zh_cn`/`en_us`/`zh_tw` 翻译一致 |
| `org/agmas/noellesroles/events/OnRoleSkillUseCompatTest` | 4.x `org.agmas.noellesroles.events.OnRoleSkillUse` 接口二进制签名与 5.0 事件转发 |
| `org/agmas/noellesroles/client/ClientDisguiseSkinSyncTest` | 伪装皮肤优先级（`role/psycho > jeb > insane/split/morphling`） |
| `org/agmas/noellesroles/game/roles/innocence/singer/SingerMusicTest` | 歌手音乐包编解码与距离衰减 |

## 4. 投票与换档回归（单客户端、集成服共用 JVM）

- **触发范围**：修改 `ClientVoteCache`、客户端地图列表、连接生命周期、`SERVER_STOPPED` 或回放看板清理时，除了 JUnit 和服务端 GameTest，还需真实切换存档。
- **入口**：在 `mods/star-rail-express` 运行 `./gradlew runClient -PlifecycleClientTest --no-daemon --max-workers=1`，Windows 用 `.\gradlew.bat`。需有图形显示和客户端资源；缓存齐全可加 `--offline`。测试目录为 `build/lifecycle-client/`，每轮创建独立测试档，不指向玩家存档。
- **连接契约**：`ClientPlayConnectionEvents.JOIN` 与失去连接后首个 `START_CLIENT_TICK` 在客户端主线程重置 `ClientVoteCache` 和 `MapConfig`。不要从客户端重置集成服 `ServerMapConfig` 或 `VoteManager`。`DISCONNECT` 可能在 Netty 线程触发，单靠 `client.execute` 排队清理不可靠，原版 `Minecraft.disconnect` 有 `dropAllTasks()` 路径。

| 情景 | 正确行为 | 需拦截的回归 |
| --- | --- | --- |
| 同一投票计票、暂停或恢复 | 保留选项、下标、`hasVoted`；增量包允许 `hasOptions=false` | 每次收包都清空，用户可以重复提交或丢失选择 |
| 正常结束、超时或断线未收到结束包 | `clear()` 可重复调用，清空已提交标记、选项、标题、计票与规则 | 仅清 `active` 和下标，下一服禁止改票时无法投票 |
| 同进程 A → B → A | 各档能提交一票，旧任务、回调、看板动画不延续，重开 A 保留 A 的看板配置 | B 读到 A 的地图或旧票；清运行状态时误删存档数据或扩展模式注册 |

`ClientVoteCacheTest` 检查未收到结束包时的重复清理；`src/clienttest/` 的 `WorldCycleTest` 驱动界面、收发投票和集成服存档。须同时满足 Gradle 成功且 `build/lifecycle-client/world-cycle.txt` 为 `PASS`，提前退出或超时均失败。该测试不替代 Core 加载遮罩或远程联机验证。

## 5. 对局生命周期、任务回滚与结算重入

- **触发与入口**：修改 `GameUtils.startGame`、`trueStartGame`、`initializeGame`、`finalizeGame`、内部 `GameSession` 或两条任务队列时，需检查 Core 的 `SRETrueStartGameMixin`、`SRERepairModeProtectMixin` 和 `MatchEventBridge`。保留 `trueStartGame` 取消返回、`initializeGame` 第一个 `ServerPlayer.setGameMode` 和 `finalizeGame` 内的统计调用点。
- **归属**：服务端单局，按 `ServerLevel` 实例与请求对象身份校验，不能只比较维度 ID、模式和时长。`GameStatus.ACTIVE` 先于部分启动回调；只有回调链返回后 `isGameStarted` 才标记完成。选角仍可对外显示 `ACTIVE`。
- **状态转换**：`GameLifecycleManager` 持有内部 `GameSession`。`SELECTING` 在职业和词条分配完成后才转 `ACTIVE`；中途回调可能重开同一模式，要在回调返回后重新核对原会话。`STOPPING` 可以进入 `SETTLING` 一次，直接结算也可从选角或正式对局进入。`SETTLING` 和 `CLEANING` 均拒绝重入，在清场结束后释放。没有内存会话的外部 `ACTIVE` 仍可正常结算。

| 情景 | 必须满足的断言 | 回归用例 |
| --- | --- | --- |
| 新局复用相同参数 | 旧重置或确认回调不改变新局任务、名单和倒计时 | `GameStartRollbackTest`、`LifecycleGameTest.cancelEachStartTask` |
| 初始化期间向两队列插入任务后抛错 | 传播原异常。立即重开并推进 tick，旧局回调 0 次，预存任务与新局任务各执行 1 次 | `LifecycleGameTest.failedInitializationDropsOnlyItsOwnTasks` |
| 模式回调内主动停止 | 恢复玩家模式和 `INACTIVE`，不继续旧初始化，也不执行新增任务 | `LifecycleGameTest.stoppingFromModeInitializationCannotReactivateTheRound` |
| 初始化与模式重置连续抛错 | 原异常保留，重置异常可从 `getSuppressed()` 查询。恢复计时器与玩家模式，清空职业和赢家，释放启动锁并可重开 | `InitializationGameTest.rollbackSurvivesModeCleanupFailure` |
| 普通模式确认、分配职业或词条时重开同模式 | 原事件停止分发，原循环不再写职业、词条或清空新局强制名单 | `InitializationGameTest.restartDuringConfirmation`、`restartDuringRoleAssignment`、`restartDuringModifierAssignment` |
| 特殊模式首人分配时中止 | 烫手的山芋、超级亡命徒、邪恶战争和赌徒均只触发首人分配 | `InitializationGameTest.specialModesStopAfterFirstAssignment` |
| 异世界、递归调用或重复调用 | 不消费其他世界的名单，所属世界只初始化 1 次 | `LifecycleGameTest.onlyTheOwningWorldCanInitializeOnce` |
| 双人选角分配期间重开同模式 | 旧提交只分配首人，不覆盖新局占位职业、回放和参赛统计；新局正常完成 | `LifecycleGameTest.draftCallbacksCannotCommitIntoTheNextRound` |
| 分配监听器抛错 | 不计占位参赛和胜负，异常原样传播，释放选角状态后可重开 | `LifecycleGameTest.failedDraftCommitReleasesSession` |
| 重复停止、结束事件内再次结算 | 停止、结束事件、统计和模式收尾各 1 次；独立服必须单独验证，不能依赖 Core 的同维度防重入 | `LifecycleGameTest.settlementCannotReenterOrRepeatStop` |
| 回放展示抛错、事件与清场连续抛错 | 已执行统计不重试，未开始的统计不补发，错误按顺序保留，恢复 `INACTIVE` | `LifecycleGameTest.failedReplayCannotRepeatSettlement`、`LifecycleGameTest.failedEndStillCleansAndPreservesTheFirstError` |
| 同参数连续开局 | 活动期及遗留赛后任务不能进入下一局，保留本局之外已有的工作 | `LifecycleGameTest.callbacksCannotOutliveTheirRound` |
| 结束监听器和模式重复请求默认统计，模式补改赢家 | 先写个人行，模式返回后只提交一次。统计、成长、已保存的回放和战绩模型使用最终胜负 | `LifecycleGameTest.patchedWinnersDriveStats` |
| 关闭统计、旁观、未完成选角 | 有判定的落败者为 `false`，旁观者缺值，未完成选角无判定 | `LifecycleGameTest.unrankedResultsExcludeSpectatorsAndAbortedRounds` |

**任务归属**　直接 `clear()` 会误删手工任务，按队列长度截断也无法处理 `addFirst`。同步初始化以两队列入口的对象身份为界，失败只移除新增任务，成功释放快照。`ServerTaskInfo` 构造时捕获 `GameSession.Tasks`，SRE `Scheduler.schedule` 跟踪句柄。结算前取消活动任务，结算及清场产生的延时任务保留到下一次准备或停服。直接提交到 Wathe 和第三方异步任务不在范围内。

**回调归属**　服务端在分配开始时捕获 `GameLifecycleManager.assignmentGuard(Level)`，每个监听器执行前以及模式继续写入前检查 `getAsBoolean()`。重开后重新获取守卫会绑定新局，无法识别旧调用。只检查外层循环也会漏掉当前事件的后续监听器。初始化回滚先将会话标记为 `CANCELLED`，用 `Cleanup.run` 隔离模式重置、组件同步和逐人恢复，最后在 `finally` 释放原会话。

**结果契约**　保留 `GameUtils.finalizeGame` 中的 `GameMode.recordWinStats`、`RoleMethodDispatcher.onEndGame` 及 `MatchRecordService.recordFinishedMatch` 调用点。`RoundSettlementService.commit` 在前两者之间读取补判后的个人行，冻结 `Map<UUID, Boolean>`。`GameReplayData.setPlayerResults` 先于 `finalizeReplay`，战绩从回放取值。旧回放缺字段返回空表，`MatchRecord.MatchPlayer.won` 缺值为 `null`。禁止把缺值记为失败。`RoundLifecycleContractTest` 守卫顺序及 Core、小鱼依赖的调用点。

不要在 `OnGameEnd` 前释放会话，或把 `recordWinStats` 搬进 lambda。前者让独立服能重复结算，后者会改变 Core 的字节码注入目标。应在 `GameUtils.finalizeGame(ServerLevel)` 内保持原调用点，清场只做剩余清理，不重放事件、统计或战绩。

在 `mods/star-rail-express` 运行 `./gradlew runServer -PlifecycleGameTest --no-daemon --offline --max-workers=1`，再按 `mods/habitrain-core/verification/lifecycle/README.md` 复跑带 Core 的套件，分别核对 `build/lifecycle-world/reports/lifecycle.xml` 与 `build/lifecycle-core-world/reports/core-lifecycle.xml`。普通 `build` 不包含这两组 GameTest。

**战绩落盘**　SRE 默认 `MatchRecordStore.isAvailable()` 返回 `false`。按依赖顺序生成 Core、奖池的开发包后，在上述 Core 联合命令末尾追加 `-I src/gametest/lottery.init.gradle`，将测试世界和报告隔离到 `build/lifecycle-lottery-world/`。它为本次测试设置 `sre.testLotteryRecords=true`。`LifecycleGameTest.patchedWinnersDriveStats` 使用 `listWindowAsync` 查询索引、`loadAsync` 读回文件，要求本次随机 UUID 组合只出现一次，个人胜负与补判结果一致。检查 `reports/lottery-lifecycle.xml`。单独执行 `MatchRecord.fromJson(record.toJson())` 只能覆盖编解码。

## 6. 地图编辑与玩法等价回归

**范围和接口**　分时复制、局部复位和任务点索引共享地图内容版本。玩家编辑与原版 `/setblock`、`/fill`、`/clone` 通过 `MapContentVersion.markAreaBlockEdited` 或 `markAreaEdited` 通知失效。批量命令按受影响的维度合并通知，重置引擎自己的写入不算改图。

| 输入或时序 | 要求 | 回归入口 |
| --- | --- | --- |
| 同名同版本，世界、维度、模板场地和实际粘贴范围一致 | `MapResetManager` 只接纳与 `MapScannerManager.buildContext` 相等的缓存，热启动可复用 | `MapEditRegressionGameTest`、`MapResetPerformanceGameTest` |
| 旧版仅含复位点、版本变化、坐标变化或文件损坏 | 清空旧点，正常开局回退到完整复制。联合扫描时先执行会递增代次的任务扫描，再保存复位点 | 变更粘贴位置、增加通风口后检查新旧点均已复位 |
| 已持有模板或刚完成最后一次写入时发生编辑 | 每次推进前检查当前地图、范围和编辑代次，发布前复核内容版本。相同地图的开局任务交给一次新的完整重置，切图或已取消的请求不得迟到开局 | 断言旧租约不写入，重试后索引与全扫一致，开局所有权唯一 |
| 旁观、区段重入、概率条件、同 Tick 动作 | 候选遵循 `EntitySelector.NO_SPECTATORS`。多个候选用原版实体查询顺序，概率条件保留逐人随机数消耗 | `S3GameplayAndNetworkGameTest` |
| 淘汰者在主世界执行 `/rest` | 胜负与 `VIGILANTE` 被动收入沿用 `GameUtils.isPlayerEliminated`，存活检查走 `GameUtils.isPlayerAliveAndSurvival`，保留 Core 注入 | 联合测试 `CoreRestAreaGameTest` 断言剩余杀手获胜 |

**易错点**　模板租约只保证引用可用。若拿当前地图版本标记旧模板的扫描结果，后续完整重置也可能读到错误的空索引。复位点、模板、任务扫描须在相同的编辑边界失效。

**交互耗时抽测**　在 L1 单独执行 `./gradlew runServer -PlifecycleGameTest -I src/gametest/benchmark/interaction.init.gradle --no-daemon --offline --max-workers=1`。该入口只装载一个基准用例，目录为 `build/interaction-benchmark/`。比较旧版时用 `-I` 和 `-PinteractionBenchDir` 指向同一份脚本和基准目录。每个 `[S3-BATCH]` 样本覆盖 50 个方块的条件评估，不能代替常规 GameTest 或整服 Tick 采样。
