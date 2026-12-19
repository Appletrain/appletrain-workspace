# Appletrain 性能复测

按 [性能方案](../../docs/performance-plan.md) 复测。首轮数据和取舍见 [2026-12-19 记录](../../docs/performance-20261219/README.md)。

使用 Java 21、Python 3.10+、完整工作区、已准备好的离线依赖及按层构建的 19 个模组。先在基线工作区保留 `dist/`、`shared-libs/` 和 Core 的同版本 `build/devlibs/*-dev.jar`。候选中执行 `./build-all.sh --offline` 或 `.\build-all.ps1 -GradleArgs '--offline'`。下面命令从根目录执行，Windows 可将 `python3` 换为 `python`。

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
