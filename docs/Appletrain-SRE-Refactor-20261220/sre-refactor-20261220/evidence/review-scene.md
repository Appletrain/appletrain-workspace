# V1 追加复核 · Core 场景语料

2026-12-20，独立技术复核人 Audit。两项因缺少 `HABITRAIN_SCENE_SAMPLES` 而跳过的 Core 原始测试，已在 `dev` 隔离副本用两份新建 GameTest 世界实采场景补跑，均通过。未使用客户端、真人、历史地图或生产数据，未改动产品和原始测试。此次结果限于试验场，不能代表私有历史地图或正式验收。

## 采集方式

1. 仅用 `-I` 在 L1 的 GameTest 源集中加载 `verification/sre-refactor/scene/`。沿用 Core 开发包、L1 的 `LifecycleGameTest.TestPlayer` 和内存连接。每次使用全新专服世界。测试账号在该世界临时取得 OP2 和菜单授权，结束后清理。客户端没有启动。
2. 先确定两份样本。按固定种子在真实 `ServerLevel` 建造 96 × 80 格的露天站台、四条轨道、枕木、安全带和座椅。采集后在原址增加立柱、墙面、屋顶采光带与灯具并再次采集。两次均使用 12 格高的选区和同一套生产采集流程，所有生成的样本均纳入评测。
3. 经 `SceneCaptureService.requestCapture` 提交，服务端逐 tick 读取区块，后台压缩后按 `SceneStagingOfferS2C` 的暂存编号取得 V3 原件。对照通知中的 SHA-256，逐格核对解码结果与实时方块状态。每次含外沿共扫描 56 个区段，其中 30 个非空。保留诊断副本，不执行正式场景发布。
4. 使用 `SceneAssetCodec.encode(model, FORMAT_VERSION_V2)` 导出 V2，解码后再编码回 V3 必须逐字节复现诊断原件。没有手工创建 `AssetData`，也没有使用基准测试里的合成场景生成器。新导出的 V2 用于验证读写兼容性，不具备历史旧服样本的来源证明。
5. 附加的 `sceneCorpusTest` 复用 Core 的 `stageTestRuntime` 和原 `test` 类路径，仅选取 `SceneAssetBenchmarkTest.realCorpusReproducesTheV2BaselineAndConfirmsV3`、`SceneDeltaBenchmarkTest.realCorpusDeltaSweep`。要求恰好两项执行并通过，另存 XML，不覆盖原始整套结果。

## 批次及异常

以下位置相对于 `build/sre-20261220/dev/mods/`。采集目录为 `star-rail-express/build/scene-v1-XX/`，同级的 `scene-v1-XX.log` 为 wrapper 日志。Core 日志为 `habitrain-core/build/scene-bench-XX.log`。每批在采集目录保留 `staged/`、`samples/`、`reports/capture.csv`、`reports/scene.xml`、`reports/junit/` 和 `reports/benchmark/`。新建世界的坐标不同，坐标会写入场景文件，故跨批次摘要和压缩大小略有差异。

| 批次 | 采集与停机 | 原始 Core 两项 | V2 合计字节 | V3 合计字节 |
| --- | --- | --- | ---: | ---: |
| 01 | GameTest 1/1，保存世界时未能正常退出，整轮校验拒绝 | 2/2 | 19,614 | 15,387 |
| 02 | GameTest 1/1，保存及关闭完成，Gradle 成功 | 2/2 | 19,618 | 15,390 |
| 03 | 最终夹具复跑，GameTest 1/1，保存及关闭完成，Gradle 成功 | 2/2 | 19,615 | 15,388 |

01 在 `Saving worlds` 阶段持续占用 CPU。两次独立线程快照均指向 `ChunkMap.processUnloads`。核实工作目录及 PID 后仅向该次 GameTest 进程发出 SIGTERM，wrapper 记录退出码 143。保留原始文件，并将两份已导出样本完整跑完原始单测。02 将测试账号和采集区块票释放后的等待延长至 100 tick，建造与采集过程未改，正常退出。03 沿用等待，额外对测试游戏 JVM 设置回环 HTTPS 代理并禁用 DataSync 登录自动获取。原因是 02 启动时 DataSync 自行探测 Mojang 会话服务，约 50 秒后报连接失败，Gradle 的 `--offline` 不覆盖此依赖的运行时行为。03 在本地快速禁用联网功能，采集和关服均完成。

## 02 共同复验输入

| 样本 | 非空气方块 | V2 字节 | V3 字节 | 节省 | 100% 区段扰动时补丁相对整份 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `open_platform.hscene` | 14,224 | 6,465 | 4,744 | 26.62% | 159.8% |
| `station_hall.hscene` | 22,024 | 13,153 | 10,646 | 19.06% | 166.4% |

两份合计节省 4,228 字节，即 21.55%。每份模型一致，V2 重编码逐字节相等。增量测试对这两份实采基线分别模拟 1%、5%、20%、50%、100% 区段变化，共 10 行，无跳过。100% 两行均低于原断言的两倍整份上限。模拟扰动未测量真实网络传输，也没有评估整服性能。

| 核对项 | SHA-256 |
| --- | --- |
| Core 开发包 | `aefc60f55a292c3b901f1b2bc160a9f92b006128a246d5dd5ecca9c69e6823ca` |
| `reports/capture.csv` | `a232e512bcbf2f5b34739c3e9c78730793fb554c394d0e4fd3198969877d560c` |
| `samples/open_platform.hscene` | `2f635ab85010477ac83ec8fcd5f360a9dfea5b04cb6a6326c87a1215f0287e68` |
| `samples/station_hall.hscene` | `636e33828dc3c0e47539c1019b14bc2f2e3c75ff83b132e992c65d805071fe66` |
| `staged/open_platform.hscene` | `d32bd19df6d2e09c8d60c34ef2ff549cd22f653e67fa86676b8fb167ddf5e3ea` |
| `staged/station_hall.hscene` | `1ac002adadb9fa0fcb95a943fa926d8baf4032cd3a34b542594481c468d6d1de` |

交叉检查 `dev` 与 `full3` 的 L1 主包、Core 主包和 Core 开发包对应摘要一致。原始五组 JUnit 的 2,230 项中，`dev` 初次跳过 5 项，另 3 项与 MP4 有关。`full3` 初次仅跳过上述两项。这里仅记场景补跑，未将原始跳过数改为零。两包测试环境缺少 `vanilla_override`，日志记录枪械掉落回退。该环境只用于采集，不能据此判断正式预设。

交叉核验器在 02 和 03 通过，在 01 拒绝未保存完毕的世界。另用 02 临时副本逐一修改 V2 或 V3 文件、删除世界存档、设置 GameTest 或 JUnit 跳过、清零方块数、改错基准版本、缺少增量档位、补丁长度为负、报告指向别处、改错暂存日志摘要，共 11 个反例全部拒绝。副本清理后原始归档再次通过。最后用 `jps -l` 核查本轮 `dev` 的 wrapper、GameTest 和一次性 Gradle 进程均已退出。

## 复现命令

在工作区根执行。需要 Java 21 和已在本轮隔离目录准备的 wrapper 缓存、开发包、Maven 依赖及 Core 的玩家动画库。每次采集指定新运行名。下面的 Bash 示例使用本轮环境，Windows 使用对应 wrapper 与同样的环境变量。

```bash
W="$PWD/build/sre-20261220"
SC="$PWD/verification/sre-refactor/scene"
L="$W/dev/mods/star-rail-express"
C="$W/dev/mods/habitrain-core"
source "$W/dev-env.sh"
run=scene-replay
cd "$L"
./gradlew runServer --no-daemon --offline --max-workers=1 \
  -Pcca_version=6.1.3 -PlifecycleGameTest \
  -I ../habitrain-core/verification/lifecycle/core.init.gradle \
  -I "$SC/scene.init.gradle" -PsceneRoot="$SC" -PsceneRun="$run"
cd "$C"
export HABITRAIN_SCENE_SAMPLES="$L/build/$run/samples"
./gradlew sceneCorpusTest --rerun --no-daemon --offline --max-workers=1 \
  -I "$SC/benchmark.init.gradle"
python3 -B "$SC/verify.py" "$L/build/$run" "$C"
```

只核对已留存的 02 归档可运行 `python3 -B "$SC/verify.py" "$L/build/scene-v1-02"`。另一份隔离 Core 可直接读取同一批 `samples/`，执行后两条命令并将最后一个参数换为对应的 Core 根目录。校验器还会对照原始采集日志、XML、两份场景的版本与摘要，以及两份 Markdown 中对应的大小和全部增量行。
