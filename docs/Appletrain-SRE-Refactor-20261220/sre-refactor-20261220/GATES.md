# 验证命令与通过标准

此处是未来实施时执行的检查。任务包自身的自检见 README。项目命令从工作区根运行，另有标注时先切换目录。使用 Java 21、Python 3.10+ 和各仓 wrapper。Windows PowerShell 将 `python3` 换为 `python`，`./gradlew` 换为 `.\gradlew.bat`，文件监听报错再加 `--no-watch-fs`。使用隔离工作区及新证据目录，禁止在真实世界运行可能破坏数据的用例。按仓库要求准备共享依赖、离线缓存与开发映射。每个阶段按影响执行，收口前签认 PHASES.csv 所列公共检查。

## V0 清单与静态边界

```bash
python3 -B scripts/build_order.py workspace.manifest.json
python3 -B scripts/check_l1_l2.py
python3 -B -m unittest discover -s scripts -p 'test_*.py'
```

对照 MODULES.csv、当前清单与完整交付集合。A02 前预期存在两个 19 项校验冲突，源码检查通过也不能晋级。修正后同时测试锁定和发布报告。对新增、漏项、等量替换、未知来源、重复 ID 或目录、缺少预设提供者分别做反例。工作区变更后重跑。

## V1 公开编译面与产物

从各自目录分别运行。先 L1，后 Core，再到涉及的 L3 和 L4。需要导出给下游的上游必须先完成本地发布。正式联编使用工作区脚本，保存隔离类路径。以下为局部开发验证。

```bash
# mods/star-rail-express
./gradlew build verifyApiJar verifyRoleApi publishToMavenLocal --no-daemon
# mods/habitrain-core
./gradlew build verifyApiJar verifyRoleExample publishToMavenLocal --no-daemon
# 涉及的 L3 上游
./gradlew build publishToMavenLocal --no-daemon
# 叶子包
./gradlew build --no-daemon
# 已应用 verification/role-v3/production-boundary.gradle 的角色包
./gradlew roleV3BoundaryTest --no-daemon
```

检查实际解析的 Maven 坐标、分类器和字节码。未应用边界套件的包需接入适用检查或给出等价证据。不能宣称缺失任务已运行。V5 冻结后的样例只在下游构建，禁止重发上游替换锁定输入。

## V2 生命周期与 V3 奖励

以下均从 `mods/star-rail-express` 运行。V2 为前两条，V3 为第三条。先完成 V1。Core 探针需对应的开发包。V3 还需 Lottery 的匹配开发包，使用该仓的 `./gradlew build jar --no-daemon` 准备并核对 build/devlibs。每次独立保留 XML、日志和运行编号。

```bash
./gradlew runServer -PlifecycleGameTest --no-daemon --max-workers=1
./gradlew runServer -PlifecycleGameTest -Pcca_version=6.1.3 -I ../habitrain-core/verification/lifecycle/core.init.gradle --no-daemon --max-workers=1
./gradlew runServer -PlifecycleGameTest -I src/gametest/lottery.init.gradle --no-daemon --max-workers=1
```

依次核对 `build/lifecycle-world/reports/lifecycle.xml`、`build/lifecycle-core-world/reports/core-lifecycle.xml`、`build/lifecycle-lottery-world/reports/lottery-lifecycle.xml`。报告属于本次执行，用例非空，有对应探针，无失败或跳过。新卡的否决、重入、跨局、业务键和条件胜利断言需另行补齐。基础套件通过只证明已有用例。

## V4 客户端、真人与独立环境

从 L1 目录在图形环境运行。

```bash
./gradlew runClient -PlifecycleClientTest --no-daemon --max-workers=1
./gradlew runClient -PlifecycleClientTest -Pcca_version=6.1.3 -I ../habitrain-core/verification/lifecycle/core.init.gradle --no-daemon --max-workers=1
```

检查 `build/lifecycle-client/world-cycle.txt` 与 `build/lifecycle-core-client/vote-cycle.txt` 均为本次 PASS。另在隔离环境用两客户端核对商店实付、可见视图字段、权限变更、重连与跨世界。F/G 按 PILOT，H 按 RELEASE 的 T33。开发客户端不能替代预生产实机证据。

## V5 同一上游冻结

工作区根运行示例。先将实际批准的五份文件原样复制到隔离目录并核对来源，以下文件名是方便演示的副本名。L1、L2 使用独立干净 Git 检出。两次挑战和 H 候选均对照同一编号。命令不会执行构建或修改源码。若包解压位置不同，调整工具路径。

```bash
D=docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220
python3 -B "$D/tools/freeze.py" capture build/proof/upstream.json --artifacts build/proof/jars
python3 -B "$D/tools/freeze.py" verify build/proof/upstream.json --artifacts build/proof/jars
```

约定目录包含 `sre.jar`、`sre-api.jar`、`sre-role-api.jar`、`core.jar`、`core-api.jar`。工具检查有效非空 ZIP、不同摘要、两仓提交、干净状态和受 Git 管理的文件内容。快照文件不允许被 capture 覆盖。被忽略的构建目录、Git 之外的 Maven 缓存、插件注入与运行时配置需人工另核。工具不判断 JAR 类型或真实来源。要另外对比实际运行主包、编译解析路径、客户端与服务端清单、其余依赖及配置摘要。若重建造成产物字节差异，须在新组合重新走验证。

## V6 性能

```bash
python3 -B verification/performance/run.py --players 20 40 --pairs 3 --warmup 600 --ticks 6000
```

分别在旧、新工作区执行同一场景并交替顺序。先检查脚本的组别含义和触发计数，现成脚本的一对不自动代表 L1 新旧两版本。缺少视图负载时加专门场景。先记录地图、JVM、机器、预热、模组与角色组合。E03 留基线，H03 交付对照。按人数记录 tick p95/p99、分配与 GC、包数和字节、权限查验次数、命中和失效数。每轮保留原始数据和异常解释。建议把配对中位数退化超过 5% 作为调查触发点，属于待批准建议。若噪声过大或样本缺失，追加轮次并暂停结论。权限和结算错误不能被性能收益抵销。

## V7 全量及候选

A02 修复并批准后，从工作区根运行 `./build-all.sh`，Windows 对应 `.\build-all.ps1`。该路径按拓扑联编并调用工作区验证。需要重查产物时执行以下命令。

```bash
python3 -B scripts/verify_workspace.py
python3 -B scripts/check_l1_l2.py --dist --strict-api
python3 -B scripts/audit_api_consumers.py --require-isolation
```

核对 `build/verification/SHA256SUMS`、release-plan.json、类路径隔离、Mixin 与 API 影响。正式候选按 RELEASE 独立锁定重建。完成后核对本次产生的 Java/Gradle 进程是否退出，可用 `jps -lv` 在运行前后比对，切勿批量终止其他进程。测试副本和日志脱敏后仅保存必要证据。
