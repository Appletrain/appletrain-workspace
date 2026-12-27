# Appletrain 性能复测

## 服务端与测试客户端联测

[尾延迟排查及复测](../../docs/performance/paired/tails/README.md) · [审查结论与首批数据](../../docs/performance/paired/README.md) · [20 个模组逐项检查](../../docs/performance/paired/review.md)

以下命令均在工作区根目录运行。使用 Java 21（含 javac、JFR）、Python 3.10+、Minecraft 1.21.1、Fabric Loader 0.18.2+、匹配的 Fabric API。Windows 可将 `python3` 换成 `python`。手动测试和自动化共用 [采样代码](live/src/main/java/org/appletrain/perf)，二者的场景、负载、环境应分别保存。

### 在实际测试服和玩家机器采样

1. 用工作区的 Gradle Wrapper 构建独立探针。这个步骤不要求先编译所有业务模组。

   ```bash
   mods/star-rail-express/gradlew -p verification/performance/live build --no-daemon
   ```

   ```powershell
   .\mods\star-rail-express\gradlew.bat -p verification/performance/live build --no-daemon
   ```

2. 把 `verification/performance/live/build/libs/appletrain-perf-1.0.0.jar` 放入测试服和参与测量的客户端各自的 `mods` 目录。使用测试服正常的模组准入配置。只对受信任的测试实例在客户端启动器的 JVM 参数加 `-Dappletrain.perf.client=true`。重启，进入要测的世界。默认客户端不开启采样。也可以仅测专服。
3. 使用权限等级 ≥ 2 的账号执行 `/trainperf 30 60`，或在服务端控制台输入 `trainperf 30 60`。两参数依次是预热 1～120 秒和采集 5～300 秒。核对回显的批次 UUID 和订阅数。若预期客户端却显示 0，先检查开关和模组加载。只有发令时已订阅的客户端参与。避免中途退出世界或立刻关闭进程，等各端日志显示 `Saved`。
4. 在各自游戏目录的 `appletrain-perf/` 找到同一 UUID 的 `*-server.json` 和 `*-client.json`。采样只留本机。不同客户端文件同名，复制时按机器分目录或重命名，先传服务端，再传所有已订阅客户端。下面示例将文件重命名后汇总。

   ```bash
   python3 -B verification/performance/capture.py build/server.json build/client-a.json build/client-b.json --html build/report.html
   ```

   终端打印 JSON。可选的 `--html` 将本次按秒峰值和最慢样本写入新文件，可离线查看。仅服务端采集时去掉客户端文件。缺包、重复、窗口截断、计数异常或 UUID 不匹配会报错。每端收到指令后独立预热，实际起点取预热后的第一个 Tick 或世界帧。跨机先同步系统时钟，检查 `startOffsetMs`、人数范围和采样时长，偏移大或人员变动时重测。计时用本地单调时钟，偏移包含机器时钟误差。结果不自动上传，测试结束后移除开关与 QA 模组。独立 JAR 不包含自动加入、测试玩家、GameTest 或限速代码。

### 自动复测

从 [工作区构建说明](../../README.md) 同步并按层构建当前 active 模组，保留开发包、共享库和 Loom 缓存。首次准备客户端需要游戏资源与 OpenGL 环境。按顺序执行，测量时停止其它构建。Linux 无显示器可在带图形的命令前加 `xvfb-run -a`，记录软件渲染或实际显卡。只测服务端无需显示器。

```bash
python3 -B -m unittest discover -s verification/performance
python3 -B verification/performance/paired.py --sre-only --server-only --players 8 --warmup 2 --seconds 6 --repeats 1
python3 -B verification/performance/paired.py --players 20 40 --warmup 30 --seconds 60 --repeats 3
python3 -B verification/performance/paired.py --players 40 --warmup 30 --seconds 60 --repeats 1 --jfr
python3 -B verification/performance/capture.py --compare build/paired-old/summary.json build/paired-new/summary.json
python3 -B verification/performance/inventory.py
```

- 默认按清单校验版本和实际开发包 ID。两端启动时再次验证 Fabric 已加载的版本。若声明和工作区清单不同，先核实分支。仅在测试当前源码时可显式加 `--built-versions`，差异记在 `inputs.json`，不会修改原清单。用 `--workspace build/lab` 指定另一个已构建的完整工作区。默认 Gradle 离线，`--online` 允许补齐依赖。游戏 JVM 只提供 localhost 名称映射，第三方联网探测可能失败，直接 IP 访问不受此设置限制。
- 默认全量 20、40 人，各 3 轮，轮间反转人数顺序。可选 4～40 人，1～30 轮，预热与采样范围同命令。每轮独立 JVM 与临时世界，绑定环回地址，关闭网站桥接。GameTest 使用 PRODUCTION_V5、固定阵营和网格站位，进入 ACTIVE 40 刻后发令。每刻检查人数、角色、存活、旁观和局状态。用刻末等待把加速测试调整到约 20 TPS。真实客户端通过本机 TCP 占一个名额，窗口请求 960×540、视距 3、上限 60 FPS、关闭垂直同步。其余位置由内存连接的测试玩家占用，逐刻清空出站队列。它们没有远端渲染、真实链路和真人操作成本。
- `--server-only` 全用模拟玩家。`--sre-only` 隔离到 L1 和必要依赖，缺少覆盖模组时可能提示平衡规则缺失，仅用于定位。`--hide-hud` 等效切换 F1，影响整个 HUD。所有对照须单列。原始结果和 JFR 留在本次打印的 `build/paired-*`。不要外发日志、参数、JFR、世界或整份目录。
- 每批 `mods.json` 记录装载清单，`inputs.json` 记录开发依赖和 L1 摘要，`summary.json` 保存汇总。各人数和轮次子目录有独立 `report.html`。比较时用真实路径代替上例中的两个示例目录。脚本校验场景、运行参数、探针版本、人数、轮数及重复记录，输出各轮分位数的中位数、范围和相对变化。升幅超过 5% 的指标标记 `investigate`，只提示复查。先核对两批输入摘要、物理设备、显卡驱动和后台负载，做同版本复跑量化噪声。发布门禁另按角色视图专项执行。
- `--jfr` 录制整个进程，按采样起止时间和 Java 主线程 ID 在各端生成 `stacks.tsv`。查看 `workspace` 时取离栈顶最近的工作区源码，`leaf` 取首个 Java 栈帧。`caller` 列出最近的两个不同工作区方法，仅统计调用栈足够深的样本。分配样本还有按归属方法及对象类型拆分的 `object` 组。每组各统计一次，不能相加。Mixin、生成类、截短栈和不匹配的源码路径会影响归属。先核查 `allocationSamples` 与 `executionSamples` 的次数，`allocationBytes` 仅为抽样权重。自动测试的额外断言、轮询和分配均计入所在进程。正式比较建议另跑无 JFR 批次。
- `pauses.tsv` 记录 JFR 的 JVM 级 GCPhasePause，`pauses.json` 对窗口裁剪并合并重叠暂停，逐条列出服务端 work 超过 50 ms、相邻刻末至少 100 ms 或客户端帧间隔超过 50 ms 的样本。index 从零开始，overlapMs 是相邻结束事件之间与暂停重叠的时间，可能包含服务端主动等待。窗口时间锚点精度为毫秒，边界附近存在误差。重叠无法单独证明因果。
- `inventory.py` 在标准输出生成源码检索清单。运行它需要各模组的 Git 检出目录。扫描词和源集见脚本，PNG 只读尺寸。

### 拆分三个优化和测量尾延迟

保存基线时使用 `--freeze-inputs`。在新构建中指定原批次生成的 `snapshot` 和要保留的当前改动。请只使用自己构建的本地快照，文件夹包含可执行的开发类。SRE 资源、非目标依赖的顺序及摘要必须一致，校验失败会停止运行。工作区源码版本与清单不同时先确认分支，再加 `--built-versions`。

```bash
python3 -B verification/performance/paired.py --freeze-inputs --players 20 40 --warmup 20 --seconds 30 --repeats 1 --jfr
```

保存基线后按层重新构建，以下命令中的 `build/paired-old` 替换为前一条命令打印的目录。

```bash
python3 -B verification/performance/paired.py --reference build/paired-old/snapshot --variant cache --players 20 40 --warmup 20 --seconds 30 --repeats 1 --jfr
```

| 取值 | 当前构建 | 来自快照 |
|---|---|---|
| `control` | 无 | 三个目标模块 |
| `cache` | habitrain-core | SRE、qihai |
| `hud` | SRE | habitrain-core、qihai |
| `queue` | qihai | SRE、habitrain-core |
| 同时省略 `--reference` 和 `--variant` | 全部 | 无 |

替换粒度是整个模块。只有在核实两版开发包仅含目标改动后，才能把差异归为单项。记录 `inputs.json` 和每轮原始时间序列，交替基线和候选运行顺序。单轮适合筛查，正式比较请在每个版本上重复至少三轮。

- `--thread-cpu` 同时启用两端的主线程 CPU 时钟。客户端记录两次世界帧结束之间的时间。服务端从 START_SERVER_TICK 到默认刻末回调之后，排除测试用节拍等待。它与原版 work 的起止位置略有不同。按原始 work 或帧间隔选出最慢 1% 和 5% 的样本，`threadCpu` 对同一组样本汇总 CPU 和实际时间。差值包括调度、锁、GC 暂停和图形等待等，单靠差值不能判断原因。时钟不可用时整轮失败。
- `--steady-pace` 仅作用在 GameTest 加速环境。在 50 ms 截止时刻之前若提前唤醒则继续等待。它限制相邻节拍的最短间隔，不保证每刻工作、回调结束时间或实际 TPS 严格固定。默认仍沿用原始节拍。两种节拍分开报告。
- 有安全期结束事件时，`server/transition.json` 记录触发时刻和默认阶段监听器耗时。监听器之后的角色名单生成与日志耗时不计入此数。时钟以毫秒对齐，靠近边界的样本可能相差一刻。
- 比较双方必须启用相同计时和节拍选项。禁止混用历史探针输出和新探针的 CPU 统计。跨版本变更后仍可用原版数据的时间序列复算原版指标。

**将 JFR 栈样本与最慢的刻或帧对齐。** 使用 `--jfr` 完成联测后，以下命令读取一个或多个批次目录，按运行 UUID 与端别输出 JSON。每轮用原始工作耗时或帧间隔降序，分别截取 1% 和 5% 并向上取整。保持并列事件的时间顺序。每个样本只归入一个类别，5% 包含 1%。计数仅覆盖采到的部分，不能换算成耗时或调用总数。

```bash
python3 -B verification/performance/tails.py build/paired-old build/paired-new > build/tail-samples.json
```

- `events` 是慢事件总数，`sampledEvents` 是其中有主线程采样的事件数。按时间戳从刻末回推 work，排除测试等待。客户端使用两次世界帧的结束时刻。毫秒级墙钟锚点有边界误差。
- `samples.java` 和 `samples.native` 分别是 JFR 的 ExecutionSample 和 NativeMethodSample。分类规则见 [TailStacks.java](TailStacks.java)。只读本地 JFR，文件与窗口的对应关系依赖原始目录布局。请保持联测输出目录不变。

### 月圆对决、快捷栏和训练场专项回归

[查看本次对照](../../docs/performance/paired/optimization/README.md)。专项需要完整的 20 个模组、OpenGL 和支持线程分配计数的 JDK 21。独立启动 8 人测试局，预热 2 秒再观察 36 秒，等到安全期结束和状态同步。临时注入的检查代码只在这条命令生效，像素回读会阻塞渲染，不能用这轮帧时间衡量性能。

```bash
python3 -B verification/performance/verify_hotpaths.py --built-versions
```

也可以按顺序在同一机器、显示设置和资源包下分别验证改动前后两个完整构建。将 `build/hotpaths-old` 替换为第一条命令打印的目录。使用清单版本时去掉 `--built-versions`。

```bash
python3 -B verification/performance/verify_hotpaths.py --workspace build/before --built-versions --record-baseline
python3 -B verification/performance/verify_hotpaths.py --workspace build/after --built-versions --compare build/hotpaths-old/checks.json
```

若基线已包含第一轮优化，先用当前检查代码加 `--record-baseline` 重跑初版，确保基线有网格提交次数、训练场退出及名单检查。用以下命令与修订版比较。它要求快捷栏像素和名单文字一致、网格提交更少、flush 无新增，以及状态读取和空闲清理分配更少。

```bash
python3 -B verification/performance/verify_hotpaths.py --workspace build/after --built-versions --previous build/hotpaths-previous/checks.json
```

- 客户端确认安全期后取得非决斗状态，在返回的副本中模拟双方身份和计时，校验接下来 100 次读取得到原值。再预热 1,000 次，测量同一已同步状态连续读取 2,000 次的渲染线程分配。
- 在同一帧逐像素比较快捷栏即时绘制和实际绘制，共 9 槽 × 4 种效果。比较选中框时固定呼吸动画。汇总 RGBA 摘要和 `GuiGraphics.flush()` 次数。额外用仅供开发环境的客户端 Mixin 统计受测区域中 BufferUploader.drawWithShader 的调用次数，它比 flush 次数更能反映网格提交数量。摘要跨设备或字体设置可能不同。
- 服务端创建训练区及内外实体，检查嵌套、跨线程、非顺序退出、跨区目标以及清理，再预热 5 万次并测量 10 万次空读的线程分配。
- `--record-baseline` 仅记录旧版结果并验证功能。默认验证功能、合批确实减少提交、空读总分配低于 100,000 字节。`--compare` 还要求与旧版的像素摘要完全相同，对决读取分配、提交次数和空读分配均减少。同时验证正式对局清理残留退出记录时不会清掉身份、无训练区的 2,000 次空闲清理和角色名单文本稳定性。有新版基线字段时还会校验网格提交减少和名单摘要一致。全部通过才生成 `checks.json`。

### 如何读数

| 输出 | 口径及用途 |
|---|---|
| 服务端 `mspt`、`endCallbacks`、`work` | 分别为原版本刻耗时环形缓冲、Fabric END_SERVER_TICK 默认阶段前后之差、两者逐刻相加后再算分位。其它自定义阶段、包处理和调度可能落在窗口外。20 TPS 时每刻预算 50 ms，重点看 work 的 P99 和 over50ms。 |
| 服务端 `gaps`、`tps` | 相邻刻末的墙钟间隔和观测速率，包含等待与调度。短窗口边界可能略超 20。间隔接近 50 ms 是正常节拍，不能直接当作每刻计算耗时。 |
| 客户端 `gaps`、`fps` | 相邻 WorldRenderEvents.END 之间的时间和对应帧率，含限帧、阻塞、切屏和调度。关注 P95、P99、超过 50 ms 与至少 100 ms 的次数。单看这些指标无法推算 GPU 耗时或屏幕实际呈现。 |
| 两端 `mainBytesPerSample` | HotSpot ThreadMXBean 线程累计分配增量除以刻数或帧数。不支持时为 null，不代表常驻内存。 |
| `gcCount`、`gcCollectionMs`、`heapStartMiB`、`heapEndMiB` | JVM 收集次数及收集器累计时间增量、起止堆占用。累计时间可能包含并发工作，停顿请核查 JFR。 |
| 分位数 | 单窗按升序第 ceil(p × N) 个样本取值。样本很少时 P99 易受一两个峰值主导，需同时查看样本数、最大值与重复结果。 |

## 40 人专服 CPU 和内存筛查

[测试记录、结果与限制](../../docs/performance/online40/README.md)。使用 Java 21、Python 3.10+、已同步的共享依赖和 20 个发布 JAR。脚本使用 SRE wrapper 编译独立测试模组，从 Gradle 缓存读取 Fabric、Minecraft 等运行依赖。默认使用 `dist/`，也可用 `--dist` 指向独立解压的发布包。请核对发布 SHA256SUMS 及发布说明的源码提交。首次运行若没有 Gradle 缓存，先去掉 `--offline`，并按工作区说明同步 GeckoLib。Windows 下 Python 命令可换成 `python`。

```bash
python3 -B -m unittest discover -s verification/performance
python3 -B verification/performance/online.py --offline --cases fixed20 fixed40 move40 murder40
python3 -B verification/performance/online.py --offline --cases stormFixed hurricane40 spikes40 save40
python3 -B verification/performance/online.py --offline --cases rotate40 repeat40 otaku40 profile40
```

`otaku40` 用相同 40 人按 A、B、B、A 各运行 2,000 tick，预热各 600 tick。A 组 10 名杀手和 30 名平民，B 组把最后一名平民替换为肥宅。固定模式跳过正常职业分发，测试显式初始化末位玩家的角色数据并检查类型。可比较 `ticks-*.csv` 的 `server_bytes` 超过 8 MiB 的次数，按 `tick % 20` 分组检查主线程分配峰值。

每项在独立的 `build/online-*/<case>` 里运行发布包和新增测试模组。批次目录由命令首行打印。不要在计时期间并行构建。同一场景的多轮共用一个 JVM。用 `inputs.json` 查参数与 JAR 摘要，核对 `reports/perf.xml`、`loaded.txt`、`roles.csv`。查看每轮 `summary.json` 汇总、`ticks-*.csv` 原始数据、`stages.csv` 阶段耗时、`memory.csv` 窗外强制 GC 检查点、`windows.csv` 窗内累计计数。自动保存场景另有 `saves.csv`，尖峰场景另有 `knife.csv` 和 `events.csv`。主线程 CPU 和分配取相邻测试回调差，游戏计时取引擎上一完整 tick，两者边界不同。进程 CPU 含其他线程、GC 和 JIT。加速运行的墙钟吞吐不能换算成正常服 CPU 使用率。

`profile40` 单独录制 JFR，可用以下命令在本机解析。示例的 `case_dir` 请替换为这次生成的目录。第二条 Java 命令的 `dist` 应与运行时的工作区发布包目录一致。采样栈只统计 Server thread，`leaf` 为栈顶，`nearest_mod` 为从栈顶找到的第一个发布包类，`inclusive` 每个不同方法在一条栈中计一次，不能相加。合并到 Minecraft 类的 Mixin 方法可能不在发布包类名集合里。采样权重为估值，分配总量优先按 ThreadMXBean 计算。

```bash
case_dir=build/online-example/profile40
cache="${GRADLE_USER_HOME:-$HOME/.gradle}/caches/fabric-loom/1.21.1"
java verification/performance/JfrSummary.java "$case_dir/active-1.jfr" "$case_dir/jfr-memory.csv"
java verification/performance/ActiveSamples.java "$case_dir/active-1.jfr" dist "$cache"/loom.*/mappings.tiny "$case_dir/samples.csv"
```

纯 JDK 视角帧容量对照独立运行。只编译 Core 的两个实际回放类与测试入口，使用合成视角并校验每帧解码。不要把模拟 20 分钟当成服务器运行时长。

```bash
src=mods/habitrain-core/src/main/java/com/habitrain/core/network/replay
out=build/perf-lab/visual
mkdir -p "$out"
javac -d "$out" "$src"/VisualTape.java "$src"/VisualFrames.java verification/performance/VisualTapeLoad.java
java -Xms512m -Xmx512m -XX:+UseSerialGC -XX:MarkSweepDeadRatio=0 -XX:ActiveProcessorCount=1 -cp "$out" VisualTapeLoad > "$out"/visual.csv
```

## 两个工作区的角色视图对照

`views.py` 在输出目录中分别复制、准备两个已完整构建的工作区所需输入，沿用 closeout 的开发包顺序，使用同一份专服 GameTest。请指定新的输出目录和预先同步的离线 Gradle 缓存。Windows 可将 `python3` 换为 `python`。旧、新对应清单和第三方库须一致。短测可只传旧版，另给 `--new` 时两组均跑正例。短测附带无授权和漏失效两项反例，所有原始记录仅保存在本机。

```bash
python3 -B -m unittest verification.performance.test_views
python3 -B verification/performance/views.py --old build/old --out build/views-smoke --smoke
python3 -B verification/performance/views.py --old build/old --new build/new --out build/views-pairs --players 20 40 --pairs 3 --warmup 600 --ticks 6000
```

按人数交替旧新、新旧、旧新。每个专服 JVM 通过 `jdk.net.hosts.file` 只解析测试目录内的 localhost 映射，预期第三方在线探测会失败。它不修改系统配置，也不限制直接用 IP 建连。复核 `plan.json` 与各次 `launch.json`、`roster.csv`、`world.txt`、`loaded.txt`，确保同人数下只有受审版本差异。角色和站位在预热前固定。

每 20 tick 轮换授权、授权失效和无权观察，每次查询可见性并解码实际角色同步包。校验器先检查权限、失效与回包时点，再生成配对差和离散度。每轮 `ticks.csv` 的包数来自本地连接写出回调，字节数限定为 CCA 负载及其角色视图子集。`gc.csv` 保存采样窗前后各收集器累计读数。完整批次生成 `comparison.json`，其中 5% 只触发调查。

### 按游戏时钟对齐并复算

新批次在创建参赛者前等待，使采样起点的世界时间除以 20 余 1。这样每四 tick 的权限扫描不会因不同的启动时刻与角色失效重合。脚本核对两种时钟的起止值，并在每种人数下核对每个窗口逐 tick 的权限调用次数摘要。发现差异会停止汇总。使用 `--long-warmup` 单独诊断预热 3,600 tick 的情况，该批原始样本单列。

完整批次另传 `--old-manifest` 和 `--new-manifest`，分别指向独立留存的主包目录或构建清单。以下命令从 CSV、XML、运行类路径摘要和两份安装清单重新核对一个完整批次，输出不包含玩家、世界文件或绝对路径。输出路径须为空。

```bash
python3 -B verification/performance/view_report.py build/views-pairs --old-manifest build/old-pins --new-manifest build/new/build/verification/SHA256SUMS --out build/views-review.json
```

### 隔离预算和同版本对照

下列命令适用于 [H03 的 06、07 两批](../../docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/evidence/H03.md)。在同一台机器按顺序运行。清单应独立于输入目录的 `dist`，测量时不要并行启动其他构建。更换输入或复跑请使用新的输出目录。

```bash
python3 -B -m unittest discover -s verification/performance
python3 -B verification/performance/views.py --old build/old --new build/new --old-manifest build/old-pins --new-manifest build/new/build/verification/SHA256SUMS --out build/controls --pairs 8 --repeat-controls --isolation-budget
python3 -B verification/performance/views.py --old build/old --new build/new --old-manifest build/old-pins --new-manifest build/new/build/verification/SHA256SUMS --out build/trial --pairs 8 --isolation-budget
python3 -B verification/performance/view_budget.py --control build/controls --trial build/trial --old-manifest build/old-pins --new-manifest build/new/build/verification/SHA256SUMS --out build/budget.json
```

两种人数各自比较 8 个新旧配对。对照另含 2 个旧旧和 2 个新新配对。四对的相对变化绝对值中位数超过 5% 时该指标待审，噪声可接受而新旧变化中位数退化超过 5% 时失败。按原始精度比较 p95、p99、主线程和 JVM 的每 tick 分配字节、角色视图包数和字节。权限错误必须为零。结果脚本会重新核对两个输入、每个窗口与原始记录。退出码 0 表示隔离通过，2 代表结果待审，1 包含不通过或证据不完整。报告不会授权发布。

## 皮肤、客户端与其他专项

按 [性能方案](../../docs/performance/performance-plan.md) 复测。首轮数据和取舍见 [2026-12-19 记录](../../docs/performance/20261219/README.md)。

使用 Java 21、Python 3.10+、完整工作区、已准备好的离线依赖及按层构建的全部 active 模组。先在基线工作区保留 `dist/`、`shared-libs/` 和 Core 的同版本 `build/devlibs/*-dev.jar`。候选中执行 `./build-all.sh --offline` 或 `.\build-all.ps1 -GradleArgs '--offline'`。下面命令从根目录执行，Windows 可将 `python3` 换为 `python`。

```bash
python3 -B verification/performance/run.py
python3 -B verification/performance/run.py --no-jfr
python3 -B verification/performance/run.py --check-skins
python3 -B verification/performance/run.py --records
python3 -B verification/performance/run.py --probe
python3 -B verification/performance/run.py --client --pairs 1 --trace
python3 -B verification/performance/run.py --client --pairs 5 --warm --baseline-core build/baseline/habitrain_core-2.2.0-dev.jar
python3 -B verification/performance/run.py --client --pairs 1 --scene A
python3 -B verification/performance/run.py --client --pairs 1 --scene B
python3 -B verification/performance/run.py --client --pairs 1 --scene C
python3 -B verification/performance/run.py --client --pairs 1 --music buffered
python3 -B verification/performance/run.py --client --pairs 1 --music stream
```

每次命令首行打印独立的 `build/performance-*` 目录。脚本用 SRE wrapper 的离线 `preparePerformance` 准备开发类路径，复用 closeout 的装载顺序。等同批次结束再运行下一条，避免其他构建覆盖测试类路径。脚本仅在新目录中写入测试配置和世界，语音服务绑定环回，网站桥接关闭。Gradle 离线模式只控制依赖解析，游戏内的第三方联网行为仍取决于运行环境。用 `inputs.json` 核对环境、成品及实际开发依赖的摘要。不要共享原始日志、世界、JFR、参数文件或带有个人配置的整份目录。

| 测试 | 观察方法 |
| --- | --- |
| 皮肤扫描 | 默认 20/40 人各三对独立 JVM，按对交错旧遍历与索引遍历。每轮在 ACTIVE 中预热 600 Tick，采 6,000 Tick。用 `ticks.csv` 和 `summary.json` 复核。GameTest 加速运行，主线程每刻字节数适合跨轮比较。MiB/s 使用实测墙钟。 |
| 皮肤功能 | 另一个进程验证换角、余额不足时的邮件补偿、同一身份重连及损坏档案。使用新生成的测试玩家和新世界。预期日志中会出现余额不足和损坏数据的错误，以 GameTest 断言和最终报告为准。 |
| 启动和进世界 | 1280×720，视距 3，模拟距离 5，Superflat 种子 123。跳过首次辅助功能引导，自动触发真实 READY 后的登车流程。以标题可交互和进世界覆盖层消失为界。已有缓存重启复用游戏目录并新建同种子世界，结果见 `restart.json`。 |
| 场景 | `--scene` 只改测试配置。每个场景包含三个独立背景，经正常磁盘解码、网格构建与上传。六组后回访首组。`scenes.csv` 中加载时间截止主网格可用且 CPU 构建集合清空。再观察至少十刻且每次累计至少 20 帧，记录缓存、上传和帧间隔。 |
| 音乐 | 仅测试资源包覆盖同一事件，客户端验证所选音源和循环标志。集成服发出十次播放指令，首轮跨过曲长，第五轮重载，第十轮断线。检查 `music.csv` 以及日志。OpenAL 使用无声后端，观察到的活动状态不能证明可听连续性。 |
| 战绩修复 | `repairs.csv` 分别记录空目录、200 条完好战绩与截断索引。每种先运行 3 次，再采 15 次。以固定修改时间检测实际替换，逐次对比恢复内容。 |
| 联网 | 读取开发类路径中的 DataSync 字节码，校验初始化是否仍调用无超时的同步探测。独立使用环回 HTTP 服务各跑 5 对正常、延时和拒绝连接测试，输出 `probe.csv`。模拟程序未注入游戏。 |

`--trace` 打开诊断日志。服务端打印有效玩家、扫描槽数、应用次数、重算次数、实际变更堆叠数和耗时。客户端打印各重载代次的准备、排队、应用和图集上传数据。正式计时关闭诊断。单独用 `java verification/performance/JfrSummary.java path/to/perf.jfr memory.csv` 复算。JFR 统计覆盖整段进程采样，时间点来自观测到的事件。分配权重是采样估计，未采到目标栈不代表绝对零分配。显存未知时记为 `null`。

内存时间轴按 JVM 启动后的毫秒对齐。RSS、GC 后堆和直接缓冲分别取 JFR 事件值，空列表示该时刻没有对应样本。

启动汇总中的 `afterGcPeakAtMs` 指全程 GC 后堆峰值出现时的 JVM 运行时间，可与 `entryInteractive` 比较。`BeforeEntryPeakMiB` 只统计进入可操作状态前的样本。`BeforeEntryLastMiB` 使用当时已有的最后一次观测，`BeforeEntryAgeMs` 给出该样本距可操作时刻的间隔。探针不会主动触发 GC。

启动对照全部完成后，将命令中的目录换成该批次首行打印的路径，运行 `python3 -B verification/performance/startup.py build/performance-example`。脚本检查每对的两个版本、阶段顺序、帧间隔报告和录制模式，输出同目录的 `startup.csv`。终端显示中位数和最小至最大范围，时间单位为毫秒。若 DataSync 报连接错误，额外列出双方均未报错的完整对。保留全量结果，缺失的 JFR 样本记为空列。用 `--no-jfr` 另跑一批可检查录制的影响。

## 40 人修复版回归

以 [首轮基线](../../docs/performance/online40/README.md) 的发布包为起点。保留独立副本，按工作区依赖顺序更新七个改动的模组，再用修复后的 L1 源码编译测试模组。候选包目录仍需包含所有 20 个工作区模组。不要在计时期间并行构建或开多个测量进程。以下命令中 `build/candidate` 为候选目录。不要在日常服务器上加载此探针。

```bash
python3 -B verification/performance/online.py --dist build/candidate --offline --verify-fixes --cases save40 spikes40 hurricane40 stormFixed otaku40 fixed40 move40 murder40 repeat40 rotate40 profile40 fixed20
python3 -B verification/performance/online.py --dist build/candidate --offline --verify-fixes --cases stormFixed --modern 20
python3 -B verification/performance/online.py --dist build/candidate --offline --verify-fixes --cases stormFixed --modern 0
```

- `--verify-fixes` 启用修复版的协议、存档、飞刀声音、角色数据可见性和训练场嵌套检查。旧包基线沿用上方无此参数的命令。
- `--modern` 只影响龙卷风场景。默认开启修复版检查时有 40 人声明支持压缩粒子。测试全旧或混合协议用 `stormFixed`。旧版逐粒子回放仍可能触发单局上限，`hurricane40` 专门检查新版录制不会提前截断。
- `dust.csv` 按连接记录窗口总投递数及可还原粒子数。每个批次包代表该视点范围内的粒子，窗口统计的 `particlesPerTick` 表示两种协议合计的粒子包投递次数。队列可能跨 tick 刷新，协议类型逐连接核对，按整窗核对数量。
- `pair-saves.csv` 只测两次定向保存。每次在 40 名玩家上附带临时标记，计时后读回两个参与者的真实 NBT，核对其余 38 个文件的标记、时间、大小及文件标识。此测试不覆盖整场牛仔决斗。真实恢复事务还需运行牛仔模组的自测。
- 比较时核对 `inputs.json`、角色名册以及每场的 XML 和原始计数。对比相同场景的相同轮次。随机谋杀局与固定模式分别看待，GC 后空服堆与主线程累计分配分别报告。

飞刀专项还会分别创建两次独立回放，断言无主与近身有主飞刀各击中一次时，每名在场听众只收到一包，回放各有一个命中音。随后用两个幽灵身份和 38 名普通听众单独测试私有音频范围。

完整批次跑完后，在工作区执行以下命令。用实际批次目录替换 `build/online-example`，并提供首轮原始证据包。比对器核验七个变动模组、其余工作区模组、共享依赖、JVM、参数、在线数、轮次、投递及 XML。应保留本机运行目录，发布的 CSV 精简包不含世界或依赖 JAR。

```bash
python3 -B verification/performance/compare_online.py build/online-example --baseline build/perf-lab/online40-evidence.zip --dist build/candidate --complete
```

结果在本批次的 `comparison/`。按场景和轮次阅读 `compare.csv`，其中 `delta` 是修复版减基线，`pct` 为相对基线的百分比，分母为零或没有可比较的触顶时点时留空。加 `--check-only` 只检查不写表。

## 第二轮 40 人自动保存与集中上下线

[专项报告与全部指标](../../docs/performance/steady40/README.md)。用已集成第一轮七个修复模组的包作基线，再复制一份并更新第二轮的四个模组。两个目录分别放入全部 20 个工作区 JAR，保持共享依赖不变。使用最新 SRE 仓库编译独立探针。各场串行执行，不与编译或其他压测重叠。

```bash
python3 -B verification/performance/steady40.py --offline --before build/after40/dist --after build/steady40/dist --repeat --cases network40 fresh40 save40 paced40 repeat40 rotate40 murder40 receipts40 configuration
python3 -B verification/performance/compare_steady40.py build/steady-example docs/performance/steady40/artifacts.csv build/steady-example/comparison --repeat build/steady-example --cases network40 fresh40 save40 paced40 repeat40 rotate40 murder40 receipts40 configuration
```

将 `build/steady-example` 换成第一条命令打印的目录。第二条也可用于解压后的原始证据目录。核对已有发布结果时使用报告附带的摘要清单。若是新编译的两个包，需另备对应的 CSV，字段为 `jar,before_sha256,after_sha256`。校验会覆盖游戏测试结果、20 个模组的摘要及加载清单、共享依赖、探针、Java 参数、阶段顺序、逐刻数据和固定在线人数。不会把不同构建的探针或配置混入同一批次。

- `save40` 跑 18,000 刻，按 `saves.csv` 的位置回查整刻开销。仅新版的 `receipts40` 在每次定时保存当刻修改玩家状态，下一刻校验文件，排除在性能比较外。
- `paced40` 先加速预热 5,600 刻，再按 20 Hz 运行 600 刻，覆盖第 6,000 刻。测试连接未运行客户端模组，需要在默认 45 秒验证超时前结束。超时或失去玩家整场作废。`--repeat` 给保存及节拍场景各增加一对反序的独立进程。
- `network40` 重登同一组账号，`fresh40` 每轮换号。基线同刻入服 40 人，新版经实际放行队列触发测试玩家创建。两版都在一次服务端网络轮询中关闭 40 个连接。记录含入服刻及后续任务的 `join-window.csv`，核对滚动计时器、阶段和玩家数。独立的 `configuration` 还验证正式配置监听器收到断线和同账号重试时的顺序。
- `repeat40` 和 `rotate40` 保留旧的同刻直调路径，检验绕开放行和集中写盘时的表现。`murder40` 在正式角色分配、回放、结算路径中运行。空白世界、测试服务端和本地通道的结果不能直接用于生产服容量承诺。

### 最终配置确认专项

```bash
python3 -B verification/performance/handshake40.py --offline --before build/after40/dist --after build/steady40/dist
```

在独立空白 GameTest 服运行，测试服人数上限设为 40。每版复用 40 个账号循环四轮。先统一答复已知数据包列表，再在服务端发出配置完成包的下一刻确认。检查正式玩家创建、逐刻人数、全员在线、同刻关闭连接及重连前磁盘数据。该场单独编译探针，不与主测试批次合并计算。真实客户端的延迟和确认时刻可能不同。
