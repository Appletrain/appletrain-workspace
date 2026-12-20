# A、B 独立技术复核

复核人是独立子代理 Audit，执行日期为 2026-12-20。复核范围限于隔离环境中的技术证据。20 项候选范围仍待正式评审，玩法差异、真人验收、阶段决定与发布均需另行处理。

## 证据范围

从工作区根目录定位 `build/sre-20261220/`。下文 `audit/` 是本次独立副本，`logs/` 是主执行者提供的记录。副本和原始日志均留在本机，不能随交付包分发。所有独立构建使用 Java 21.0.12、Gradle 9.6.1、Loom 1.17.13、Mojang 1.21.1 映射、仓库 wrapper、`--no-daemon --offline --max-workers=1` 和独立 Maven 库 `audit/maven-audit`。未在本机启动客户端，也未接入测试服正在使用的实例。

| 来源 | 实际提交 | 基线登记的工作树摘要前 16 位 | 基线未提交路径数 |
| --- | --- | --- | --- |
| 根仓限定输入 | `22be31f08366223324fa14b0b30455ba6f7231a2` | `de6ea3de1a4e9135` | 17 |
| L1 | `346966e39e4ccda52cecf8c8a40afdece043b091` | `6f6da4a110808f89` | 51 |
| Core | `b7de8f28ca39a2a903a4a398ada5e6f238ccebf6` | `6a9489e830e1ff38` | 18 |
| timegap | `6f89d3512877252737cedcb5cae6fa302bfda77b` | `f411454d4ee06710` | 30 |

## A 阶段

| 编号及组合 | 独立复核结论 | 可复查的输入与结果 |
| --- | --- | --- |
| A01-1 · A-BASE20-1220 | 通过 | 重新运行 `build_order.py`，与实时 manifest、MODULES 逐项核对 20 个 ID、Fabric ID、版本、依赖及先后次序。重算 21 个仓的提交与基线文件摘要，复制并核对 13,269 个文件、15 个共享包和 1 个额外 wrapper。见 `audit/logs/prepare.log`、`base.json`、`wrappers.json`。 |
| A01-2 · A-BASE20-1220 | 通过 | 在专用还原副本改变同名依赖内容，`compare(lock, inputs(...))` 因 `shared` 不匹配拒绝。见 `audit/logs/fixture.log`。 |
| A02-1 · A-SCOPE20-1220 | 隔离试验通过 | 用真实清单、预设、wrapper 及供应包建立 21 个临时 Git 仓，只在该夹具设置模拟批准。命令 `python3 -B scripts/release.py lock` 与 `checkout` 成功，20 份真实基线产物的 `inventory` 和 `require_full` 均通过，双侧各 20 项。待审时两入口均拒绝，工作区批准值未改。 |
| A02-2 · A-SCOPE20-1220 | 指定反例通过 | 12 组双入口反例含待审、缺项、多项、等量替换、重复 Fabric ID、大小写目录冲突、重复源仓、改名、版本变化、来源变化、缺提供者、缺预设。额外拒绝公开子集、unknown、仅客户端提供者、缺客户端包及改名的试验 JAR 混入 dist。见 `audit/logs/scope.log`、`audit/inventory.json`。 |
| A03-1 · A-PILOT-1220 | 通过 | 在独立下游执行 `build roleV3BoundaryTest` 并注入 `scripts/compile-isolation.init.gradle`。工作区上游编译输入只有 L1 api、role-api 及 Core api。恢复后重建的 `probe-a-1.0.0.jar` 与主执行者 A04 摘要完全相同。见 `audit/logs/a03-1.log`、`audit/logs/a03-3.log`。 |
| A03-2 · A-PILOT-1220 | 通过 | 同一反例引入 `GameLifecycleManager`、`HabiTrainCore` 与 `GameUtils.resetServerState()`，三个引用均编译失败。单引入 `GameUtils` 类型可编译，因为 role-api 发布了其部分成员。只按包名判断会误报。见 `audit/logs/a03-2.log`、`audit/logs/a03-2b.log`。 |
| A04-1 · A-PILOT-1220 | 包结构及提供的注册输出一致 | 解包确认两个入口、服务端与客户端同 ID 资源、双语翻译、两个类，服务端入口无客户端类引用。主执行者提供的 CLASSIC 专服结果为 194 个角色、零 INVALID，`probe_a:watch` 为 ACTIVE。此处没有独立重复远端启动或核验 HUD。 |
| A04-2 · A-PILOT-1220 | 撤装后开局证据通过 | 撤装报告为 193 个角色、零 INVALID。测试机客户端的 CLASSIC 单人投票探针到达 ACTIVE 和 RUNNING，完成一次结算并返回大厅。19 份基础输入与撤装报告一致，详见下文。 |
| A05-1、A05-2 · A-BEFORE-1220 | 两轮均复现 | 见下方观察表。独立副本只引入三项 A05 GameTest 和歌手目录删首档变体，保留基线实现。两轮报告各有 94 个不重名用例，均仅下述三项失败，没有跳过。 |

A 阶段 V0 在 `audit/clean` 执行 `python3 -B scripts/check_l1_l2.py` 和 `python3 -B -m unittest discover -s scripts -p 'test_*.py'`，源边界通过，脚本 68 项全部通过。基线旧版本按 19 项校验仍失败，修正后的主执行者副本 `logs/verify20b.log` 可见 20 份产物、182 项声明及 20 份编译清单。

### A04-2 撤装投票补证

核对主执行者保留的 `remote/solo/a04-vote2/inputs.json` 和 `vote-cycle.txt`，客户端环境为 OpenJDK 21.0.13.1、CLASSIC。逐项比较 [pilot-registry.json](pilot-registry.json) 的 `classic-load` 与 `classic-remove`，加载清单只多 `a04.jar` 一项。客户端 22 份输入包含全部 19 份撤装基础输入，逐个摘要一致，另外三份为 GeckoLib、Mod Menu 和 `a4qa-vote.jar`。L1 与 Core 另同基线发行包比对，均一致。客户端清单中无样例文件名，也无相同摘要的改名文件。

独立解包并用 `javap -p -c` 检查实际探针。其客户端入口为 `CoreVoteClientProbe`，包内未找到 `probe_a` 引用。正常投票路径要求进入 ACTIVE 和 RUNNING，地图加载完成后执行 `finalizeGame`，按一次结算检查大厅并离开世界，结果文件为 `PASS`。详见 `audit/logs/a04-qa-audit.log` 和 `audit/logs/a04-qa.javap`。本项仅核对测试机提供的记录，未独立启动客户端。它覆盖撤装后的实际模拟开局，B03 两次换世界与真人多人验收需各自独立证据。

| 复核输入 | SHA-256 |
| --- | --- |
| `remote/solo/a04-vote2/inputs.json` | `8f486f69ab0ecedb71250aaf168740a2415d93cc027210b28424d85fdfe862d2` |
| `remote/solo/a04-vote2/vote-cycle.txt` | `2f9acb02faa121bb2a3621951f57b4c690655337edee2e5ac350be2b3be88ea8` |
| `a4qa-vote.jar` | `daf44cff74415180cd6b516c6c2b9c641acfc47364101e8cea9a772f71e2358b` |

### 复现与指纹

两次在 `audit/clean/mods/star-rail-express` 用 `./gradlew runServer -PlifecycleGameTest --no-daemon --offline --max-workers=1` 运行。存档 `level.dat` 中两次实际世界种子均为 0。测试框架生成的坐标及用例排序会变化，比较每个用例内部事件顺序。歌手回放直接检查 `onBuy` 行为，实付与限购还需 D 阶段单独验证。

| 场景 | 两轮相同观察 | 影响 |
| --- | --- | --- |
| noReset 第二次确认被拒 | `allow:false → allow:true`，启动标志仍真，会话仍在，队列 0 | B01 |
| 布谷鸟角色胜利被拒 | `allow:cuckoo → allow:null`，仍进入 STOPPING 并写 CUSTOM | C01、C02 |
| 删除歌手首档 | 4 档，500 价成功，实际第 4 首 | D01 |

| 文件 | SHA-256 |
| --- | --- |
| 基线 manifest | `0e916e979c24d750f6b67bb0a980f0410c5df1162d7dda2ff1a8c1455627ed4c` |
| `base.json` | `9a8c93b31154a56b1be62f4c4c5b234579a360aa34b39a8c4ba77cdbb5a3f872` |
| L1 基线主包 | `83dc41f25b1a2107ce4fa8739748e213ef762a047a1236fa0c770fecc3ac5751` |
| Core 基线主包 | `c7412512f9419dc39b18d0d5ff6ebd50a0a03e1e0c5885bc1a2241fe5c51ffab` |
| A03 观察员主包 | `e6b94ec4f3bb1f13c49417723c253bbc95207796b25a7036908d4bff2bfafd1a` |
| `audit/logs/a05-1.xml` | `9fc3bd6f1219ddce92e47bce66a39322c6c5330197ab51e0b27c84ac5f7ec21a` |
| `audit/logs/a05-2.xml` | `f4a38b1d705577a8450c76f489a5cc28760aa47c27e2a620225ed50095e64d3b` |

## B 阶段 · B-START-1220

主执行者提供的 `logs/b3-sre.log` 和 `logs/b3-core-build.log` 均完成构建、公开包校验和本地发布。L1 常规测试 345 项及无头 1 项均通过。Core 常规测试 2,175 项中 5 项跳过，另四组隔离测试 51 项通过。跳过项对应两个需场景样本的基准，以及三个需 FFmpeg 的视频测试，尚不能记录为零跳过。B4 GameTest 单装 95 项、Core 联装 112 项，各有 1 项已知的布谷鸟失败且没有跳过。原始 `b3-alone.xml` 曾额外记录异步区块用例失败，单独分批后 `b4-alone.xml` 与 `b4-core.xml` 中该用例通过。整套回归需在 C 修复后重新核验。

| 编号 | 复核证据及结论 |
| --- | --- |
| B01-1 | 两份 B4 报告均通过 `directConfirmationVeto`。第二次否决收到一次 `confirmed:false`，标志为假、会话为空、队列空，随后重开成功。 |
| B01-2 | 独立探针让旧请求超时，在相同世界、模式和时间的替代请求已排队后补送旧取消、异常取消及确认。替代请求仍能进 STARTING，两个请求合计两次结论，无关任务只执行一次。 |
| B02-1、B02-2 | `CoreVoteProbe.voteAndCommandRace` 和 `staleFailureAfterReplacement` 覆盖同 tick 投票与原生调用、重复失败、代次匹配及大厅队列。复核范围为服务端入口层，未验证文字命令解析或真人操作。 |
| B03-1 | 独立探针让玩家退服，下一局以相同 UUID 建立新连接。旧 Scheduler 和旧队列回调执行计数均为 0，真实商店余额仍为 9、无幸运效果，大厅任务 1 次。当前局对照回调执行 1 次，余额 8 且有幸运效果。 |
| B03-2 | 保留测试服务器客户端两次换世界证据。专服模拟重连无法替代集成服客户端验收。 |
| B04-1 | B4 的 `voteMaps`、`voteCancelTasks`、`failedStartsReleaseRoster` 与独立超时探针覆盖地图加载失败、重复取消和重开。额外的双异常回滚见下文。 |
| B04-2 | B4 的 `repeatedNativeStartsAfterFailure`、`voteAndCommandRace` 各跑十局，验证活动状态、门闩及结算计数。模拟入口没有经过完整的文字命令与投票 UI。 |

### 复核中发现的问题与原始证据

1. **初始化和任务清理同时抛错。** 在隔离副本设置 `initializeGame` 分配角色并排入一次任务后抛异常，该任务的 `onCleanup` 再抛异常。原始 `rollbackInitialization` 在恢复状态前直接调用 `GameLifecycleManager.cancel`，第二个异常跳过后续清理。观察到 `STARTING`、无当前会话、启动标志为假、原模式未恢复、角色表残留一项。见 `audit/logs/b-audit.xml` 和 `audit/b/mods/star-rail-express/src/gametest/java/io/wifi/starrailexpress/game/AuditStartProbe.java`。
2. **正式输入不能只依靠 clean。** `timegap` 的 `gradlew` 未跟踪，wrapper JAR 受 `*.jar` 忽略。独立技术夹具显式纳入 wrapper。正式锁定前必须核实 HEAD 可从空白副本恢复完整 wrapper。
3. **部署目录与 dist 的检查有差别。** 在服务端副本将 A03 试验包改名为 `renamed-lab.jar`。初版 `inventory` 拒绝它进入 dist，`deployment` 却接纳为 external。见 `audit/logs/scope.log`。正式候选还需按模组元数据阻断试验件。

### 复验结论

- 在 `audit/b` 副本仅把初始化回滚的取消调用纳入已有 `cleanup.run`，原始注入复现得到 `INACTIVE`、无当前会话、启动标志为假、原模式恢复、角色表为空。原始异常为主因，清理异常为受抑制异常，下一局能进入 STARTING。复核时实际 L1 源码也已采用同一处理。
- 在 `audit/b/mods/star-rail-express` 使用 A05 的服务端命令先跑三个独立探针，再增加 `-Pcca_version=6.1.3 -I ../habitrain-core/verification/lifecycle/core.init.gradle`，加入主执行者对应的 Core 开发包与 17 个 Core 用例。此处复验的是独立探针和 Core 验证集。全量回归以主执行者后续报告为准。
- 对忽略 wrapper 的情形另建临时 `timegap` 仓，跟踪两侧启动脚本、properties 和忽略规则，工作树状态干净。初版 `inputs(clean=True)` 生成锁，`checkout` 在复原路径才因 wrapper 缺失失败。见 `audit/logs/ignored-wrapper.log`。
- 独立复核可确认 A01、A02 指定隔离试验、A03、A04 注册和撤装开局、A05 故障复现和 B 的上述服务端场景。B03 客户端两次换世界仍须补证。A02 正式范围和 A05 玩法差异仍待审批。

| 审计文件 | 结果 | SHA-256 |
| --- | --- | --- |
| `audit/logs/b-audit.xml` | 3 项中双异常回滚失败 1 项 | `61efb717be376b8bd03c38f13f2f8ec40a636d185837225eb3fb4a3e511dd9ee` |
| `audit/logs/b-fix.xml` | 3 项全通过，无跳过 | `c6e040bb1c1856084400089ba0c923804c9b1de054a5a1b7f8acc53252dd670c` |
| `audit/logs/b-fix-core.xml` | 20 项全通过，无跳过 | `5714d77622a8e6d7cd3241d2d827cd4cccc534e49718d23bdd5a755c5f4181da` |
| Core 开发包 | 2.2.0 dev | `936d34e08ca1dd988bab7bc5c2945df05d4b6cf68fa51212ca76ef22b0e9a7be` |

### 独立补充检查

- 以 `javap -public` 对照基线开发包与 B 副本的命名空间类文件。GameUtils 82 个、GameLifecycleManager 6 个、ServerTaskInfo 6 个、GameLifecycleEvents 19 个原有公开成员均保留。新增两项事件为 `RESERVE_START` 与 `START_RESOLVED`，见 `audit/logs/abi.log`。这是开局入口的签名检查，其他 API 仍需各自的二进制验证。
- 前述开发 GameTest 初始读取默认 PRODUCTION_V5，未装 vanilla-override，日志提示缺失生产提供者和既有资源标签问题。额外将测试配置显式设置为 CLASSIC 后重跑，`audit/logs/b-classic.xml` 为 3/3，`audit/logs/b-classic-core.xml` 为 20/20，均无跳过，余额、重连、角色清理、超时与回调次数一致。两个结果均不能替代带生产提供者的正式预设验收。
- 主执行者随后提供的 `logs/c1-alone.xml` 共有 98 项，包含 B 开局回归与原布谷鸟反例，零失败、零跳过。该文件是 C 修复后的单装记录，历史 B4 结果保持不变。
- 对 A05 初始条件另跑一轮 CLASSIC，`audit/logs/a05-classic.xml` 的 94 项仍仅同三项失败，行为、队列、成交回调序号一致。未安装的生产提供者不能解释这三个失败。

### A02 修正后的独立复验

在 `audit/recheck/` 使用另一套临时仓与 20 个真实发行包重复执行。两份新脚本的 SHA-256 分别为 `release.py` 的 `dc3efa8d8b28d614aa04231d0ec26615577a73a632c6143b5352bc391a524004` 和 `release_plan.py` 的 `b3f0b9d9da973949b879452cfc2166375244a860d569d3082fb2c935bd22a17b`。

| 检查 | 实测 | 证据 |
| --- | --- | --- |
| 完整锁定和检出 | 仅夹具模拟通过审批，21 个仓、20 套 wrapper、15 个共享包均可还原。替换同名依赖仍拒绝。 | `audit/logs/fixture2.log` |
| 未跟踪 wrapper | 忽略的 JAR 使锁定直接报出 timegap 和遗漏路径，避免生成无法还原的锁。 | `audit/logs/ignored-wrapper2.log` |
| 测试包拦截 | 既有反例全部拒绝，改名的 probe_a、嵌套两层的 probe_a 和未单列 ID 但标注 `appletrain:verification` 的外部试验包均在部署时拒绝。 | `audit/logs/scope2.log` |
| 更新后的 Python 检查 | 同步整组脚本后 77 项全部通过。 | `audit/logs/v0c.log` |

两处保护可确认生效。timegap 原仓的 wrapper 仍需进入受版本控制的来源，当前范围仍待正式评审。

### B02 混装风险

在 `audit/clean` 的基线 L1 和 `audit/b` 的 B 版 L1 分别运行专服。给前述 GameTest 命令增加 `-Pcca_version=6.1.3 -I ../../../mix/mixed.init.gradle`，由 `-Pmix` 选择 Core 开发包。两个 Core 对外版本都为 2.2.0，基线开发包 SHA-256 为 `615e7563877f567bc3f8cdc00a606ea00c415d0f109462640e51a4f6fb22e4e4`，B 版摘要见上表。

| L1 / Core | 参数 | 观察 | 证据 |
| --- | --- | --- | --- |
| 基线 / B | `-Pmix=new` | Fabric 在加载时拒绝，缺少 `starrailexpress_lifecycle_v2`。 | `audit/logs/mix-new.log` |
| B / 基线 | `-Pmix=old` | 可以加载。启动监听器抛异常后，无关大厅任务被取消，执行 0 次。1 项失败。 | `audit/logs/mix2-old.xml` 和同名日志 |
| B / B | `-Pmix=matched` | 相同异常下大厅任务保留，执行 1 次。1 项通过。 | `audit/logs/mix2-matched.xml` 和同名日志 |

独立探针 `audit/mix/src/io/wifi/starrailexpress/game/AuditOldCoreProbe.java` 先排入 `SchedulerTask`，再令 `ALLOW_START` 监听器抛异常，调用 `trueStartGame` 并推进一次任务队列。旧 Core 的 `MatchLifecycleHooks.failed` 在 STARTING 时取消整条队列。新 Core 使用 `START_RESOLVED`，本例不会误删。初次测试夹具缺少服务端初始化入口，已补齐并重跑，两份带 `mix2` 的结果为有效对照。

建议交付时一并核对两个方向的兼容关系。若 L1 提供 `starrailexpress_lifecycle_v2` 且部署中存在 Core，应要求 Core 的 `depends` 声明该能力。L1 单装应继续可用。仅凭版本号或单向 Fabric 依赖无法阻断本次反例。
