# C 阶段独立技术复核

2026-12-20，独立子代理 Audit 复核 C01 至 C04。复核对象为主执行者的 C2 技术副本和后续修订。20 项只作为隔离试验范围。下文仅记录观察与技术判断，未执行客户端、真人对局或发布，也未代替角色作者审批玩法差异。

## 版本与复现

工作区基线提交与 [A、B 独立复核](review-AB.md) 相同。根仓 `22be31f0`、L1 `346966e3`、Core `b7de8f28`、Lottery `c5821c1f` 均按工作树副本核对。修复前版本以本表文件指纹为准。下列路径均相对 `build/sre-20261220/`。原始日志、开发包与带故障注入的测试副本仅在本机保存。

| 修复前的输入 | SHA-256 |
| --- | --- |
| C2 L1 发行包 | `703e957f3bd31b0852906d104fdc2ae7d3e5c97cf3430afd29afb68200f23aa6` |
| C2 Core 发行包 | `93fa8cd03271263b2f700b99df1e0a2ef0f763f675137d62fe01f7831d8109d1` |
| 联装用 Core 开发包 | `81c21a0f6018c3819feb306db03146c00b2ad84aa87c794722de648864fd295a` |
| L1 `GameUtils.java` | `b9468ee7c03b847fff90a1620d64fec9c6108b8ce32ec13a20cdd93393bff263` |
| L1 `EndEvaluation.java` | `c0b0d3ec396d67c85f13cb01735431a9c8eeac855fbf6e8e36b39d64ee0c18f1` |
| L1 `WinnerIds.java` | `4e42f9b47372e6a885213d2ffa779171f11093ea26e939f7c667b0876490db59` |
| Core `MatchSettlementFactory.java` | `6320a4dabcc235ba642d102ff6853320852de83e953c176c9a1d0603c25c0742` |
| 独立探针 `AuditEndProbe.java` 第二版 | `f682cbc468232a8b6cb05baf479d912b1231f6e27485eff28140833f7c9bda8d` |
| 旧回放读取探针 `AuditReplay.java` | `c1463a40ee8d3cd1dee2e71fb71cb35d726d6d820924a94a682ff17b9a400a1c` |

使用 Java 21.0.12、Gradle 9.6.1、Loom 1.17.13、Minecraft 1.21.1、Mojang 映射。复制独立的 `audit/gradle-c` 和 `audit/maven-c`，串行运行，Gradle 堆上限 1400 MiB。在 `audit/cold/mods/star-rail-express` 仅改变 GameTest 输入，给 `data/<ns>/sre_roles` 放入 `alpha:watch`、`beta:watch`、`alpha:blood` 三个普通角色。测试玩家由专服 `LifecycleGameTest.TestPlayer` 创建。联装脚本仅加载 Core 开发包及动画依赖。以下两条命令在已设置隔离缓存、Maven 和 dist 的副本中执行。

```bash
./gradlew runServer -PlifecycleGameTest --no-daemon --offline --max-workers=1
./gradlew runServer -PlifecycleGameTest -Pcca_version=6.1.3 -I ../../../c-core.init.gradle --no-daemon --offline --max-workers=1
```

## 主执行者的检查

| 项目 | 核验结果 |
| --- | --- |
| V1 | `logs/c2-sre.log`、`logs/c2-core-build.log`、`logs/c2-lottery-build.log` 中的构建、公开包验证和本地发布成功。L1 有 `verifyRoleApi`，Core 有 `verifyRoleExample`。 |
| V2 | `logs/c2-alone.xml` 100 项、`logs/c2-core.xml` 117 项，均零失败、零跳过。 |
| V3 | `logs/c3-lottery.xml` 的异步区块加载出现 1 次超时回退。后续 `logs/c4-lottery.xml` 的 100 项均成功、无跳过。实际保存记录见 `logs/c4-lottery.log`。 |

## 修复前的独立反例

`audit/logs/c-audit1.xml` 为初次 6 项中的 4 项失败。第二版改用真实回放文件，增加三个角色检查和一次异步存储检查，显式使用 CLASSIC。L1 单装 `audit/logs/c-audit2.xml` 和 Core 联装 `audit/logs/c-audit3.xml` 各 10 项、6 项失败、无跳过，失败集合一致。文件 SHA-256 分别为 `6fc4c9bdf8f9cc2682e17dbb4feadf0dbd58624af8c71d67f4c4a3c46e542b6a` 和 `2194a3b61e923625e15bb46bff421b261315d61d64df57c02ffabf38a88d616e`。同名日志的 `[AuditC]` 行保存原始观测。

| 用例 | 复核结果及反例 |
| --- | --- |
| C01-1 | 纵火犯为唯一存活者，连续求值三次所得候选相同，含完整角色 ID、颜色和获胜玩家 UUID。停局、出站包增量、胜场增量均为零。否决一次后可合法重试。推理者无其他任务目标时，`solvedTask` 从假变真，测试玩家出站队列增量为零。阿蒙预置一个成熟宿主后求值，`Finale` 从假变真，`Matured` 从 1 到 0，测试玩家出站队列多了 6 个包。宿主由反射注入，仅验证求值阶段。 |
| C01-2 | 主套件 `cuckooVetoIsFinal` 在同一局出现普通阵营结束条件和合格布谷鸟时选择后者，否决时只收到完整角色 ID，重试后个人胜者经 NBT 重读一致。尚缺经过确认的各模式优先级表及按该表的独立历史回放对照。 |
| C02-1 | 旧 `RoleUtils.customWinnerWin` 的同形监听器获得 `allow:alpha:blood`，保持 ACTIVE、NONE。旧完整开发包可见的 `GameUtils.stopWithWinner` 在 `AllowGameEnd` 内执行后返回 CUSTOM，却只收到 `allow:null`，进入 STOPPING 并写 CUSTOM。旧发布器执行 0 次。该反例与公开角色 API 边界分开记录。 |
| C02-2 | 主套件 `recursiveStopsAndThrowingGate` 覆盖 ALLOW_STOP 与 BEFORE_STOP 重入、前置异常后合法重试、重复 stop 和 finalize。观察序列为 allow、before、end、stats。调用层测试未覆盖实际命令解析。 |
| C03-1 | `alpha:watch` 与 `beta:watch` 同场，指定 `alpha:watch`。角色组件重读、落盘回放、`MatchRecord` 构造与 JSON 往返均保留前者获胜、后者失败。旧标题生成的翻译键为 `announcement.star.win.alpha:watch`。 |
| C03-2 | 唯一旧名 `blood` 在组件 NBT 中还原为 `alpha:blood`，但 `MatchRecord.fromJson` 和 `GameReplayManager.loadReplay` 保留短名。模拟 `PortWinEvents` 仅比较路径的旧同胜谓词，收到完整 ID 时跟随者少记一胜。歧义旧名 `watch` 已有警告，却仍送入旧谓词，跟随者实增一胜。联装下观察到谓词调用两次。这里只复现相同判断逻辑，未加载完整角色移植包。 |
| C04-1 | 主套件死亡与超时同 tick 取 TIME，重复停局与重复结算各产生一组结束事件。`patchedWinnersDriveStats` 对照了同局胜场、角色胜场、重读回放和记录。`RoundLifecycleContractTest` 保留从结束事件、战绩计算、提交、清角色到回放、记账的调用顺序。并发死亡与超时场景仍需把真实 Lottery 发奖数量和业务键放到同一局中核对。 |
| C04-2 | 既有结束钩子、回放、`beforeBuild` 和任务清理异常测试通过。独立后端在下一局已 ACTIVE 时分别完成 `save(false)` 和异常 future，每次原局只提交一次、胜场增量 1、新局仍 ACTIVE。失败定位另核日志，原版 false 静默，异常只有通用警告，均无记录 ID。 |

## 兼容性复核重点

1. 旧谓词只能在完整 ID 能唯一还原成短名时调用。歧义旧档应保留原值、记录冲突候选，避免把短名交给旧同胜逻辑。老插件如 `habi-role-port` 的血仆同胜须补实包用例。qihai 的 `LastHopeWinBlockHandler` 兼容完整 ID 和原短名。
2. `GameEndTransitionCoordinator` 在原版仅为 CUSTOM 写入角色 ID，CUSTOM_COMPONENT 置空。`GameEndTransitionScreen` 和 `ReplayBoardTexts` 原版直接取短名。应以两个同路径角色和不同标题验证全链路，区分服务端记录归属与客户端呈现。
3. Core `MatchReplayRecorder` 将角色 ID 和胜者 ID 截至 128 个字符，`ReplayPackets` 的原有字段也限制为 128。建议验证超过上限的资源 ID，避免截成另一有效标识。若更改线格式，需要兼容表与配套升级。此次未做超长 ID 的实机回放。
4. 同步构造或异步保存失败均应可按记录 ID 或稳定局号定位。模拟后端仅核对调用与故障传播，尚未模拟实际 Lottery 的索引写入中断。本次未自动补发、删除原始记录或触碰线上账本。

## 修订后的独立复验

从工作树另取 L1 `src/main` 和 `src/api` 放入 `audit/cfix`，保留原 `audit/cold` 反例。新副本同时带有 D 阶段变更。本次只执行上述独立专服单装命令，未将主执行者的全量回归计入独立复验。第二版探针和角色输入保持一致。CLASSIC 的 `audit/logs/c-fix1.xml` 共 10 项、零失败、零跳过，异步回调对应的记录 ID 还与 `audit/logs/c-fix1.log` 中的告警逐一核对。

| 复验点 | 实测 |
| --- | --- |
| C01 求值 | 纵火犯原有对照继续通过。阿蒙的 Finale 仍为假，成熟宿主仍为 1，推理者的 solvedTask 仍为假，两组出站队列增量都为 0。阿蒙真实续局特效与对局平衡仍需单独验收。 |
| C02 否决 | 两个旧入口均只有 `allow:alpha:blood`，拒绝后仍为 ACTIVE，胜负为 NONE，旧发布器没有执行。 |
| C03 完整 ID 与旧档 | `alpha:watch` 仍单独获胜。回放标题键为 `announcement.star.win.alpha.watch`。唯一短名的组件、记录、回放均得到 `alpha:blood`，旧谓词收到一次 `blood`，跟随者增加一胜。歧义名保留原串且诊断列出两个候选，未调用旧谓词，双方均未标记获胜，跟随者胜场增量为 0。旧回放文件内容保持不变。 |
| C04 异步保存 | `false` 与抛异常都按各自提交的记录 ID 输出待对账告警。两种情形都是一次提交、胜场增量 1、下一局 ACTIVE。此处未验证同步 `beforeBuild`、构造或分配 ID 失败时的业务键定位。 |

| 复验指纹 | SHA-256 |
| --- | --- |
| L1 `GameUtils.java` | `e829e4ece8d39547cba8b79214a01cc2ee423e85c3c14554b5907b5ff6473983` |
| L1 `EndEvaluation.java` | `b946252cade5a18f9968c2228457ba30de8dd5a5c08da9824006c6ae6cc83f70` |
| L1 `WinnerIds.java` | `2d64a55ee876430d262c844559d3382c0feadeea8ce54875803a8413f0a12fca` |
| L1 `MatchRecordService.java` | `d360e627a7cc27851a88b400933b77e7b6bab0b43dd8127be2eecb271c2de849` |
| `audit/logs/c-fix1.xml` | `debac0ec55fe8530106958977280a10dc3ea7aa7d65e77cdc48b8924233c1222` |

### Core 修订源码复核

同日另核对 Core 工作树。修订后 `MatchSettlementFactory` 对没有显式胜者的旧记录走 L1 `legacyCoWinner`，`GameEndTransitionCoordinator` 在 CUSTOM 和 CUSTOM_COMPONENT 两种情形保留完整 ID。结算屏和回放板使用统一翻译键解析。`RoleWireIds.display` 对超过 128 字符的标识告警并省略，避免误显示为另一角色，旧线格式保持不变。超长标识不能在该显示字段完整往返。上述内容为源码审阅，本次未另构建新版 Core 或运行客户端界面。

技术复核可确认 L1 的六项修复及四项对照，独立测试进程已退出。配套新 Core 和 Lottery 的 V1 至 V3 需以主执行者后续新报告为准。正式范围、玩法优先级和阶段签认仍待处理。
