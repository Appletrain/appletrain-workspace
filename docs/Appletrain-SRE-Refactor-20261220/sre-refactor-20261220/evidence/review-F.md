# F04 独立复核 · 观察员

## FR06-e5f43420c2e1 独立复建

2026-12-20，**观察员独立复建与编译边界通过**。在全新目录 `f-proof06` 重建的 `probe-a-1.1.0.jar` 为 16,331 字节，与作者输出及 `fa06.jar` 逐字节一致。复核覆盖 F04-1 的构建与静态部分。双端运行、撤装和原角色恢复由主执行者在测试服务器另行验证，旧冻结的运行记录不计入 FR06。

按[公开说明](../../../../verification/sre-refactor/README.md)和[冻结快照](upstream-fr06.json)，在工作区根使用已有离线缓存。脚本用仓库 wrapper 和 `--no-daemon --offline --max-workers=1`，以 `frozen06/maven` 为本地 Maven 仓库。清单仅含 L1、Core、观察员，未重发上游或注入补丁。

```bash
W="$PWD/build/sre-20261220"
export GRADLE_USER_HOME="$W/gradle"
export JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
R="$W/f-proof06"
python3 -B verification/sre-refactor/probe.py a "$R" --workspace "$W/full6" --freeze "$W/frozen06" > "$W/logs/f-proof06.log" 2>&1
J="$R/verification/probe-a/build/libs/probe-a-1.1.0.jar"
python3 -B scripts/role_boundaries.py --root "$W/full6" --frozen "$W/frozen06/jars" --probe "$J" --report "$R/role-check.json"
```

### FR06 复核结果

- 构建前后 V5 均通过。校验了两个检出、受管文件、五份冻结包、对应 Maven 文件及两个 dist 主包。对比 FR05，三个分类器和 L1 运行包未变。Core 运行包只有 `ReplayBoardService` 及六个内部类的内容不同。将 `fa06` 和 `f-proof06` 各自解析的 Core 重映射包与 `f-proof05b` 对照，差异都落在相同的七个类，未复用旧展板类。
- 观察员的 11 份源码、资源和构建文件与作者目录、工作区一致。两份构建使用相同的 wrapper、临时清单、两个初始化脚本、公共测试套件及 15 份共享文件。78 秒执行 9 项任务，单次 Gradle 进程已退出。普通 `test` 无源码。公共套件编译报 100 条 API Guardian 注解警告，`roleV3BoundaryTest` 的资源编解码、公开地图过滤、生产入口三例均通过，无跳过。
- 三个接口包的 1,107 个类、7,071 个公开或受保护成员在运行包中全部找到。Loom 合并 L1 的 229 和 450 个类到 `role-api`，其 `api` 留有 22 字节空 ZIP。Core 的 API 包含 428 个类。业务编译可见 39,688 个类，业务、测试和公共边界套件三个编译路径均含完整接口集，均未混入额外上游实现类。运行解析的两份主包分别有 3,409 和 2,470 个类，与冻结类名集合相同。
- 两份编译隔离报告逐字节一致。编译解析 113 项、运行解析 120 项，文件名集合相同。去重后 126 项中 70 项摘要一致。其余 56 份重映射归档的条目时间不同，其中 53 份还存在条目顺序差异。逐包检查名称及解压内容，13,984 个文件全部相同。故原始解析报告摘要不同，最终观察员 JAR 相同。
- 产物仅包含 5 个观察员类、5 份资源和清单，未夹带 Mixin、访问加宽器、嵌套包或逆序样例。仅 `ObserverClient` 访问客户端状态接口。历史集合仅存服务端，本人视图只同步计数、当前目标和期限。仍以 `RoleScope.ROUND_PRESENT` 检查末位持有者离开后的清理。单包依赖扫描零违规，样例唯一人工提示指向通用和客户端两个公开入口。其余上游提示归 G03 全量复核。

### FR06 复核文件

路径相对 `build/sre-20261220/`。表中 `B` 指 `f-proof06/verification/probe-a/build`。

| 文件 | SHA-256 |
| --- | --- |
| `frozen06/upstream.json` | `e5f43420c2e105fc8a9e78d905adba62ece59ce285bf2ad5f5fcf5aad6a9f86d` |
| `logs/f-proof06.log` | `cf54aacb8258291a97897c17c27d5a80204b9189e3ac71fd903f3f663b6ef4d8` |
| `f-proof06/source.sha256` | `8f3d963bf601e9e03dc29840cacac92a7cabd4be519c79a99ca082ab7ae46afa` |
| `B/libs/probe-a-1.1.0.jar` | `04ab465ad5500e0bee38ba4daf6f31f1434d00065cd916085415b2858392c6f6` |
| `B/reports/probe-paths.json` | `bf8f505e182cf61d82c3657f78485be90dc10bddabdf6204759b7c3da964b34d` |
| `fa06/verification/probe-a/build/reports/probe-paths.json` | `9354875d0fae5fb8832938c570ccf34b5b8796e1577bc39e2bc7937484ba95bf` |
| `B/reports/compile-isolation.json` | `fad79b996818d412e830ec0c557f13ccd2af51cc081f9de79ae236332f01ad42` |
| `B/test-results/roleV3BoundaryTest/TEST-appletrain.verification.roles.ProductionBoundaryTest.xml` | `557c2c383c69229e660b7197c0b093d13f807b099319c8cb95d8ad6629d27be2` |
| `f-proof06/headers.json` | `9ddbafa101cbc9bbfc8c4b37f0ee3ea0c7bbf87b333d50b10c41a55611f1abfe` |
| `f-proof06/role-check.json` | `092e4dc91e0bcacb088f9bbe288727df5e7ed18128b146c988bfba1b5ff9a3d2` |

## FR05-ca29fa33e305 独立复建

2026-12-20，**独立复建与编译边界通过**。在新的 `f-proof05b` 目录生成 `verification/probe-a/build/libs/probe-a-1.1.0.jar`，16,331 字节。与 `fa05.jar`、`fa05` 原构建和刷新缓存后 `fa05c` 的输出逐字节相同。采用相同缓存上的 `fa05c` 与 `f-proof05b` 作为本次复建对照。FR03 的运行结论不跨冻结沿用。FR05 的双端运行与撤装由主执行者在测试服务器另行核对，本复核未启动客户端或远程进程。

证据路径相对 `build/sre-20261220/`。首次 `f-proof05` 在会话中断时只完成前置检查与配置，保留目录和 `logs/f-proof05.log`，不计为成功。第二次选择不存在的输出目录，从工作区根执行以下命令。脚本采用仓库 wrapper、`--no-daemon --offline --max-workers=1` 和 `frozen05/maven`。未指定逆序对照开关或替换源码。

```bash
W="$PWD/build/sre-20261220"
export GRADLE_USER_HOME="$W/gradle"
export JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=3'
R="$W/f-proof05b"
python3 -B verification/sre-refactor/probe.py a "$R" --workspace "$W/full5" --freeze "$W/frozen05" > "$W/logs/f-proof05b.log" 2>&1
J="$R/verification/probe-a/build/libs/probe-a-1.1.0.jar"
python3 -B scripts/role_boundaries.py --root "$W/full5" --frozen "$W/frozen05/jars" --probe "$J" --report "$R/role-check.json"
```

### 冻结与输入

- V5 在构建前、后均通过。L1 提交 `dcc4d5eea5652a6937b3c931e944b34f4b32464c`、Core 提交 `0f91699ae9b22a6d85c2c70991383c0bdda4ef45`。检查两个检出、受管文件、五个冻结文件、对应 Maven 文件和两份 dist 主包。相对 FR03，三个 API 分类器摘要未改，两份运行主包均已更新。
- 对照当前源码、作者目录和独立目录，三个构建配置和八个源码或资源文件逐字节一致，清单摘要与 FR03b 相同。wrapper、编译隔离脚本、解析报告脚本及公共边界套件与作者构建一致。临时清单只包含两个上游和一个 L4 业务包。
- 58 秒完成 9 个任务，单次 Gradle 进程已退出。`compileRoleV3Boundary` 仍有 API Guardian 的 `Status.STABLE` 注解警告。普通 `test` 无源码，实际运行的 `roleV3BoundaryTest` 有 3 个用例，零失败、零错误、零跳过。核对公开地图过滤、注册入口、字节码及资源编解码。
- 三份原始接口包共 1,107 类，7,071 个公开或受保护成员均可在对应的运行主包找到。Loom 将 L1 的 229 和 450 个类合并到重映射 `role-api`，同坐标 `api` 为 22 字节空 ZIP。Core 接口 428 类。实际编译可见的 39,688 个类中额外上游实现类为零。运行类路径使用两份主包，按类集合与冻结原件核对，L1 有 3,409 类、Core 有 2,470 类。
- 最终包仅含五个观察员类、五份资源和清单。仅客户端入口引用客户端类与状态接口。保留 `probe_a:watch`、`RoleScope.ROUND_PRESENT` 和本人视图，未使用 `probe_z`。单包依赖检查零违规，观察员的唯一人工提示为两个预期入口。此结果不代替 G03 全量审查。

### 缓存变更复核

**重建后对照。** `fa05c` 与 `f-proof05b` 的 11 份源码和配置、编译隔离报告、Minecraft 合并包、映射包、最终 JAR 均逐字节一致。编译解析 113 个文件、运行解析 120 个文件，按名称去重后的 126 项一致。其中 70 项的 SHA-256 相同。其余 56 个重映射包的条目时间不同，52 个还存在顺序差异。核对这些包的 13,984 个解压文件，文件名及内容完全一致。

首次 `fa05` 与 `f-proof05b` 的解析文件名集合相同，编译 113、运行 120、按名称去重 126。其中 58 个 JAR 的摘要不同。核对两边实际归档后，37,497 个同名文件逐字节相同，58 个包的条目时间不同，53 个包还存在条目顺序差异。另有五个文件仅存在于新合并缓存。不能将第一对构建的全部依赖声明为逐字节一致。

1. `logs/full5-resume.log` 记录了中断后 Loom 重新生成缓存。旧 `mappings.jar` 在 `perf/gradle` 和 `audit/gradle-c` 均有与作者报告摘要相同的副本。新旧包的 `mappings/mappings.tiny` 解压后 SHA-256 均为 `6dfd4ab0691e96bf5dbaf75f0900786bdb534b144c8438e4c2a765145f1e524a`。
2. 新旧 `minecraft-merged` 的 8,269 个 class 完全一致。原版客户端和专服归档均有 6,795 个 `data/minecraft/` 文件，重建后的合并缓存与 `f-proof05b` 逐条一致。旧缓存与 `fa05` 只有 6,790 个，少了 `tags/` 下的 `entity_type/sensitive_to_impaling.json`、`game_event/vibrations.json`、`instrument/regular_goat_horns.json`、`instrument/screaming_goat_horns.json` 和 `item/axolotl_food.json`。此项是开发合并包差异，不涉及改写五份冻结文件。

### FR05 复核文件

表中 `B` 表示 `f-proof05b/verification/probe-a/build`。

| 文件 | SHA-256 |
| --- | --- |
| `frozen05/upstream.json` | `ca29fa33e305332789f92c9ab9d0b58d75f5e934d736f30500b1b9a68df8a36b` |
| `logs/f-proof05b.log` | `a761622b7100584621b03c94680af4918a6930277a505d2acc0f4b2fe6534bcb` |
| `f-proof05b/source.sha256` | `8f3d963bf601e9e03dc29840cacac92a7cabd4be519c79a99ca082ab7ae46afa` |
| `B/libs/probe-a-1.1.0.jar` | `04ab465ad5500e0bee38ba4daf6f31f1434d00065cd916085415b2858392c6f6` |
| `B/reports/probe-paths.json` | `4b6862051b76a487bd30ac3daf9d25604ea5faa129ed3296ba6c921a5ea772da` |
| `fa05c/verification/probe-a/build/reports/probe-paths.json` | `907ad70c06a648b61fc4a354301c91430df91aafdc2b7b10fc469df36e0ce0e6` |
| `fa05/verification/probe-a/build/reports/probe-paths.json` | `fcc0a29be40b4507e2619d10b8eda045a98b22abede64f337db98856e68f6978` |
| `B/reports/compile-isolation.json` | `fad79b996818d412e830ec0c557f13ccd2af51cc081f9de79ae236332f01ad42` |
| `B/test-results/roleV3BoundaryTest/TEST-appletrain.verification.roles.ProductionBoundaryTest.xml` | `51f6e8d1d8785142aeb611502a2df3f35bc3aba37de0bb44c5f9b881839be812` |
| `f-proof05b/headers.json` | `9ddbafa101cbc9bbfc8c4b37f0ee3ea0c7bbf87b333d50b10c41a55611f1abfe` |
| `f-proof05b/role-check.json` | `87a4ec83426dbc7d3318b9cd2c5af41250ed011d2a70c8daecb3fc79f513f59a` |

## 历史记录 · FR03

2026-12-20 · **FR03-bd310e4a7274**。最终版 `f03b` 从空目录独立重建通过。重映射 JAR 共 16,331 字节，与作者产物、交给测试服务器的副本逐字节相同。三项生产边界测试、冻结前后对照和 G03 字节码检查均通过。主执行者报告，测试服在同一上游冻结下复验了最后一名观察员静默换角的场景。下文区分独立构建、运行复验与撤装证据。

复核人未编写观察员业务代码。按[公开说明](../../../../verification/sre-refactor/README.md)、[PILOT](../PILOT.md) 和 [F04](../cards/F04.md) 复现，只使用冻结输入、[观察员源码](../../../../verification/probe-a/) 和公共验证套件。下文另存初版问题的历史记录。

## 运行条件与重现

从工作区根运行以下命令，`R` 每次指向不存在的目录。离线环境需准备仓库 wrapper、Java 21、Gradle 9.6.1 缓存、Loom 1.17.13、Minecraft 1.21.1 和共享第三方依赖。新建的是隔离工作区，机器已有依赖缓存。无需重建或重新发布上游。

```bash
W="$PWD/build/sre-20261220"
export GRADLE_USER_HOME="$W/gradle"
R="$W/f-replica03b"
python3 -B verification/sre-refactor/probe.py a "$R" --workspace "$W/full3" --freeze "$W/frozen03"
J="$R/verification/probe-a/build/libs/probe-a-1.1.0.jar"
python3 -B scripts/role_boundaries.py --root "$W/full3" --frozen "$W/frozen03/jars" --probe "$J" --report "$R/role-check.json"
```

`probe.py` 只为本次 L4 包建立临时清单，复制 wrapper、公共测试套件和共享依赖。构建命令指定 `--offline --no-daemon --max-workers=1` 和冻结 Maven 目录，执行 `build roleV3BoundaryTest probePaths`。两个初始化脚本检查类路径并记录文件摘要，未向角色代码注入类。前后两次 V5 均核对冻结提交、受管文件、五份原始产物、Maven 对应文件和两份 dist 主包。`frozen03/upstream.json` 的 SHA-256 为 `bd310e4a72740efb1f9bc48c0a5d5ed056f13d4e806f193e7eda8b475af159b0`。

## FR03 最终版 · ROUND_PRESENT

本次独立构建耗时 1 分 20 秒，9 个任务实际执行，单次 Gradle 进程已退出。边界测试编译仍有 API Guardian 的 `Status.STABLE` 注解警告。`roleV3BoundaryTest` 的 XML 有三个用例，零失败、零错误、零跳过。下表路径相对 `build/sre-20261220/f-replica03b/`，`B` 代表 `verification/probe-a/build/`。

| 文件 | SHA-256 |
| --- | --- |
| `source.sha256` | `8f3d963bf601e9e03dc29840cacac92a7cabd4be519c79a99ca082ab7ae46afa` |
| `B/libs/probe-a-1.1.0.jar` | `04ab465ad5500e0bee38ba4daf6f31f1434d00065cd916085415b2858392c6f6` |
| `B/reports/probe-paths.json` | `f26991fa19c70394e4ba1cec628711c8a5c2b87295dc194c3761b51f399d5f1f` |
| `B/reports/compile-isolation.json` | `fad79b996818d412e830ec0c557f13ccd2af51cc081f9de79ae236332f01ad42` |
| `B/test-results/roleV3BoundaryTest/TEST-appletrain.verification.roles.ProductionBoundaryTest.xml` | `4ec2815b92158e0cd4827b6ba330ccf0702e8c3a2b05af3433a27fa021c878a4` |
| `headers.json` | `9ddbafa101cbc9bbfc8c4b37f0ee3ea0c7bbf87b333d50b10c41a55611f1abfe` |
| `role-check.json` | `85896dd579c777de2fea8262c2569b7eef1439cc92b2ca734aa6df7ab5e4f6cc` |

**构建复现。** 用字节比较核对本次 JAR、`build/sre-20261220/f03b/verification/probe-a/build/libs/probe-a-1.1.0.jar` 和 `build/sre-20261220/f03b.jar`。11 个源码与配置文件、编译隔离报告、G03 报告也一致。两次 `probe-paths.json` 的摘要有差异。两边均有 113 个编译文件、120 个运行文件，按名称取并集为 126 个，其中 56 个 Loom 重映射依赖的 ZIP 摘要不同。逐项检查发现这 56 个包的条目时间有差异，53 个还存在条目顺序差异。文件名集合一致，解压后 13,981 个文件逐字节相同。冻结的五份原始 JAR 和最终观察员包无差异。

**改动审查。** 与默认 `HOLDER` 对照相比，11 个文件中只有 `Observer.java` 改动。用 `javap -c -p` 检查最终包，确认 `Observer.register` 读取公开的 `RoleScope.ROUND_PRESENT` 并调用 `RoleBindings.hooks(RoleKey, RoleScope, RoleHooks)`。钩子在角色于本局出现过后仍能执行，最后一名观察员换出也能触发清理。技能和个人胜利各自在使用时验证当前角色。清理回调再检查非空历史，以 `ResetCause.ROLE_LOST` 重置历史和本人视图。源码没有增加上游补丁、网络通道或角色专用注册例外。

**运行证据边界。** [ObserverTrial](../../../../verification/sre-refactor/challenge/java/test/challenge/ObserverTrial.java) 先让第二名玩家成为唯一观察员并标记第一名玩家，随后直接写原生角色表。检查当下技能和胜利均被拒，下一检查点本人计数为零，再结束对局并核对双方计数和四次结算。[ChallengeClient](../../../../verification/sre-refactor/challenge/java/test/challenge/ChallengeClient.java) 在 `swap_lost` 和 `swap_clean` 检查本地槽已移除。该场景没有在两次服务端 tick 之间把同一名玩家换出又换回，不能由它推断瞬时往返的清理行为。复核人仅核对夹具与本地构建，测试服实测和 F04-2 撤装以主执行者同一冻结下的记录为准。

## FR03 失败对照 · 默认 HOLDER

本次构建从空目录开始，1 分 11 秒完成，9 个任务实际执行。单次 Gradle 进程已退出。测试编译报告了 API Guardian 的 `Status.STABLE` 注解警告。普通 `test` 无源码，实际运行的是 `roleV3BoundaryTest`。其 XML 有三个用例，失败、错误、跳过均为零。下表路径相对 `build/sre-20261220/f-replica03/`，其中 `B` 代表 `verification/probe-a/build/`。

| FR03 文件 | SHA-256 |
| --- | --- |
| `source.sha256` | `bd3821c6d7b98e7647a9c26855b2e3546119accfdbd1663e8dfa9e1032e5ea00` |
| `B/libs/probe-a-1.1.0.jar` | `2beab603c462907b6f1c27701d287fa393172f58aa1167b3b0c4eebf32e911ee` |
| `B/reports/probe-paths.json` | `31a933394a6b60d2676fdc25c9d9e6cf08fcf01f1f9a671a4f6e19148bc56c88` |
| `B/reports/compile-isolation.json` | `fad79b996818d412e830ec0c557f13ccd2af51cc081f9de79ae236332f01ad42` |
| `B/test-results/roleV3BoundaryTest/TEST-appletrain.verification.roles.ProductionBoundaryTest.xml` | `7891f473f6b3c9fb2c7f3f94c27fda5e586b9a91e6d01b06da248e9f0d447d26` |
| `headers.json` | `9ddbafa101cbc9bbfc8c4b37f0ee3ea0c7bbf87b333d50b10c41a55611f1abfe` |
| `role-check.json` | `dd90c9eed685592b73c6f64d24b0f5e80a847bc1d485c7680abf65f5fcbb599a` |

按相对路径排序三个构建配置和 `src` 下八个文件，对每行 SHA-256、两个空格、相对路径与 LF 拼接的清单再次计算 SHA-256。构建时源码与独立副本逐文件相同。对照初版，只有 `Observer.java` 和中英文两份语言文件发生变动。重现本次缺陷时，在以上构建命令中选择另一空目录并指定 `--source "$W/f-replica03/verification/probe-a"`。

- 胜利谓词除验证存活与本局身份，还要求仍是 `probe_a:watch`。先前的非空分配身份发生改变时，再次标记会先清历史。服务端 tick 回调含 `ROLE_LOST` 重置逻辑，但主执行者在 `f03-main` 观察到最后一名观察员换出后，默认回调不再分派，无法执行该逻辑。本对照包不作通过证据。
- 已查最终 JAR 的两份翻译，胜利键均为 `announcement.star.win.probe_a.watch` 和 `game.win.star.probe_a.watch`，未保留两个旧短键。合装时的实际文案仍需由双端运行验证。

## 历史对照 · 旧冻结不计入 FR03

第一次在沙箱内准备副本后，Gradle 锁服务无法确定本机地址，未进入编译。保留该目录，在全新 `build/sre-20261220/f-replica/clean/` 离线重试，2 分 37 秒完成，9 个任务实际执行。边界测试编译出现 API Guardian 的 `Status.STABLE` 注解警告。测试 XML 中三个用例均运行，失败、错误及跳过均为零，单次 Gradle 进程已退出。

旧冻结 `upstream.json` 的 SHA-256 为 `28c44239c4b3f64a2e8b6d58d195d86263783d4b3a0dad7ac1fb1548a00b003e`。

| 对照文件 | SHA-256 |
| --- | --- |
| `source.sha256` | `36043161abcc6a5a764bea17ba337be2e2b5c3a73b978338287a90ba865f0d96` |
| `probe-a-1.1.0.jar` | `208193c113eff4d93fb584c2c37a520eb9ebca64fac474a5e7d998f390b7536c` |
| `reports/probe-paths.json` | `2b4b68e3301d5f18ffeacf841c60190cac18558a69bd95aa40e8399e7dc5af45` |
| `reports/compile-isolation.json` | `ec280c5ac2970c303eb92afe20d55e925d092adfa12549e1b1bf13602c338170` |
| `role-check.json` | `c63f9481de8d407ab4155fc367bda203328dff22576cc0171c29199d3bb27a23` |

当时发现两种语言的胜利键 `announcement.star.win.watch`、`game.win.star.watch` 只用短路径，另一作者的角色也使用 `watch`。已反馈，作者修订后按上文 FR03 重新构建。

## FR03 边界复核

- 逐类核对三个原始头包与各自运行主包，按字段或方法名加 JVM 描述符比较所有公开和受保护成员。L1 `api` 有 229 类、892 个成员，L1 `role-api` 有 450 类、2,042 个成员，Core `api` 有 428 类、4,137 个成员，缺失均为零。相对旧冻结，`role-api` 新增 `OfferKey`、`StoreOfferBuyPayload` 和 `WinnerIds` 三个类型。
- 核对 `probe-paths.json` 中每个上游文件的实际摘要及类集合。Loom 将 L1 两个分类器合并到重映射 `role-api` 的 679 个类，重映射 `api` 为 22 字节空 ZIP。两个原始发布包分别有效，重映射后的并集与原包完全一致。Core 的 428 个 API 类一致。编译可见的 39,688 个类中包含 1,107 个上游公开类，额外上游实现类为零。上游运行类路径为两份主包，类集合分别为 3,407 和 2,469。
- 复核三个边界用例，涵盖公开地图过滤能力、生产入口与字节码、双侧资源配对及解码。`role_boundaries.py --frozen` 直接核对两份冻结主包与本次挑战包，无需完整下游构建。检查得到 901 条受限边、21 条未命中的既有许可，零违规。503 项人工复核记录中观察员仅有一项，包含 `probe.a.Observer` 和 `probe.a.ObserverClient` 两个入口，没有挑战包例外。检查原始编译类的常量池，只有后者引用客户端类与本人状态读取接口。上游已有依赖和其余人工复核项沿用 G03 的审查范围。
- 最终重映射包仅包含 `Observer`、匿名报价行为、`Observer$History`、`ObserverView`、`ObserverClient` 五个类、Fabric 元数据、双侧资源、两份翻译和清单。五份资源与源码逐字节一致。未发现 Mixin、访问扩展、内嵌 JAR、引擎同名类、反射、旁路注册或额外私有补丁。客户端 HUD 仅在客户端入口注册。角色包声明 `appletrain:verification`，不纳入正式组合。

## 运行假设与验收范围

| 用例 | 源码复核 | 对应的运行断言 |
| --- | --- | --- |
| F01 | 校验本角色、存活、非自己、同世界、同局身份和距离平方不超过 64。标记期限为服务器当前 tick 加 100，基础冷却 200 | 检查有效和非法请求，逐点核对 0、99、100、199、200。检查旧动作、专服加载、单侧资源缺失诊断 |
| F02 | 历史集合仅在服务端，本人视图含计数、当前目标和截止时间。两个时钟报价使用独立 ID。续期只对当前有效标记增加 50，刷新只清有效冷却。胜利要求持有者存活且已标过两个不同目标 | 按连接检查解码结果和 HUD，验证乱序、限购与扣费。检查战局否决、最终赢家和同路径文案，避免只凭谓词判胜 |
| F03 | 状态在丢失角色、结束和新局重置。死亡和目标失效清除标记，历史与当前标记分离。掉线期间行为依赖公开状态与身份服务 | 测试两侧换角、掉线、重连、死亡、复活、跨世界和开新局。确认 200 到 300 的生效边界、非法覆盖与旧版本保留 |
| F04 | 静态审查只确认独立包可以编译及声明双侧入口 | 从同一冻结启动只含该业务扩展的组合，核对注册、活动行为。撤下唯一扩展后再启动，确认注册表不再含 `probe_a:watch`、无新增无效项、原有角色正常 |

若上游摘要变化，停止沿用本次结果并重新建立 E04。若本包失败，撤下观察员及试验覆盖，恢复同一冻结组合，保留失败记录。复核人未启动客户端、远程进程或作正式签批。

## FR07-896a634b3a64 独立复核

2026-12-20，**F04-1 的离线复建与编译边界通过**。独立产物 `a07-proof.jar` 于 10:00:37 UTC 就绪，16,331 字节。它和作者的 `fa07.jar`、两次构建的原始输出逐字节相同。本次复核未操作测试服或启动客户端，F01 至 F04 的运行结论需要同一冻结的独立实测记录。旧冻结的运行记录只作历史对照。

### 输入和方法

根据[公开说明](../../../../verification/sre-refactor/README.md)和[冻结清单](upstream-fr07.json)复建。下列路径相对工作区根，输出选择全新目录。只构建一个 L4 样例。脚本使用仓库 wrapper 和 `--offline --no-daemon --max-workers=1`，构建前后均执行 V5。未发布、修改或重编上游。

```bash
W="$PWD/build/sre-20261220"
export GRADLE_USER_HOME="$W/gradle"
export GRADLE_OPTS="-Dmaven.repo.local=$W/frozen07/maven"
export JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2'
export GIT_OPTIONAL_LOCKS=0
R="$W/f-proof07"
python3 -B verification/sre-refactor/probe.py a "$R" --workspace "$W/full7" --freeze "$W/frozen07" > "$W/logs/f-proof07.log" 2>&1
J="$R/verification/probe-a/build/libs/probe-a-1.1.0.jar"
cmp "$J" "$W/fa07.jar"
python3 -B scripts/role_boundaries.py --root "$W/full7" --frozen "$W/frozen07/jars" --probe "$J" --report "$R/role-check.json"
```

- `frozen07` 连同子目录共 12 个目录、15 个文件，均无写权限且无符号链接。按相对路径排序，将每个文件的 SHA-256、两个空格、相对路径和 LF 拼接计算 SHA-256，复建前后均为 `f38cb8f271eaae336e382ff53b241fd53e56ccd0a51807cd42b4b165757bb6e2`。该检查同时涵盖两份 POM 和两份 Gradle 模块元数据。两仓检出、受管文件、五个包及各自 Maven 和 `build/libs` 副本、两个 `dist` 主包均符合冻结清单。
- 观察员的 11 个配置、源码和资源文件与作者副本、当前源码相同。两次构建的 wrapper、初始化脚本、两份公共测试文件、15 个共享文件及隔离清单一致。清单只含 L1、Core 和观察员，构建目录没有上游源码或第二个挑战包。
- 全部 9 项任务实际执行，47 秒成功。普通 `test` 无源码，实际的 `roleV3BoundaryTest` 对资源配对解码、公开地图过滤和生产入口执行三例，失败、错误、跳过均为零。编译仍报 100 条 API Guardian 注解警告。单次 Gradle 进程已退出。调试日志 `gradle/daemon/9.6.1/daemon-64197.out.log` 第 187、226 行显示已移除注册地址。第 243–244 行的关闭钩子再次尝试移除时，文件竞争处理器已关闭。构建退出码为零。

### FR07 实际解析

1. 独立核对三份原始头包，1,107 个类和 7,071 个公开或受保护成员都能在对应主包中找到。两个 L1 分类器分别含 229 和 450 个类。Loom 将其合并至重映射的 `role-api`，另一个 `api` 文件为 22 字节空 ZIP。Core 接口仍为 428 个类。
2. 按报告中的名称和 SHA-256 在两份构建目录及离线缓存中逐个找到实际文件。两份编译隔离报告相同。重新合并 113 个业务编译文件的类表得到 39,688 个类，与 `compileJava` 完全一致。业务、测试及公共边界套件编译路径与上游实现类集合各自求交后，都恰好为 1,107 个公开类。运行路径中上游仅有两份主包，L1 含 3,410 个类，Core 含 2,471 个类。
3. 对照 FR06，两次构建解析出的运行包与冻结原件的增删改文件名完全对应。L1 新增 `PlayerJoinUtils$PendingJoin`，改动另外 2 个登录类。Core 新增 `RepairModeManager$DeferredParticipation`，改动 7 个维修相关类和 `SREGameModeBase`。未发现沿用上一轮运行类的迹象。
4. 两次构建的 113 项编译输入、120 项运行输入名称及顺序相同，按名去重后有 126 项。其中 70 项摘要相同，56 份重映射 ZIP 存在条目时间差异，其中 53 份还存在条目顺序差异。逐包核对名称及解压字节，13,986 个非目录文件全部一致。最终观察员 JAR 摘要相同。

### F01 至 F04 结论边界

| 项目 | 已核对 | 本次复核未覆盖 |
| --- | --- | --- |
| F01 | 最终包只含 5 个观察员类、5 份原样资源和清单。仅 `ObserverClient` 引用客户端类。技能要求当前角色、双方有效且同局同世界、目标非本人、距离平方不大于 64，期限 100 tick，初始冷却 200 tick | 专服加载、缺资源反例、真实请求及第 0、99、100、199、200 tick 的行为 |
| F02 | 历史集合不同步，本人视图仅有计数、当前目标和期限。时钟两档报价各限一次，刷新价 100，延长 50 tick 价 500。两种语言的胜利键均有命名空间，个人候选要求原身份仍有效、存活且已标记两名不同目标 | 逐连接可见性、HUD、重排扣款和胜负否决后的唯一结算 |
| F03 | `RoleScope.ROUND_PRESENT` 保留末位持有者离开后的检查。失去角色和跨局重置，死亡清当前标记。先前的标记身份与当前角色、局次共同决定有效性 | 200 到 300 的跨局应用、非法覆盖、断线重连、换角及跨世界清理 |
| F04 | 独立产物与作者输出相同，单包扫描零违规。901 条受限边、21 条未命中的既有许可、503 条人工提示中，观察员仅有一条入口提示，核对为预期的通用入口与客户端入口。上游提示归 G03 | 在同一冻结安装复建包并复验，撤装后检查角色目录和原组合恢复 |

[PILOT 第 8 项](../PILOT.md) 要求验证世界切换。复核时 `ObserverTrial` 中的传送仅改变同世界坐标。撤装后对原组合切世界也无法观察持有者的临时状态。建议带有效标记切换世界再返回，核对服务端历史、持有者缓存和旧标记是否清除。此项是运行证据缺口，尚无失败实测。

### FR07 复核文件

路径相对 `build/sre-20261220/`。表中 `B` 代表 `f-proof07/verification/probe-a/build`。

| 文件 | SHA-256 |
| --- | --- |
| `frozen07/upstream.json` | `896a634b3a647cecaeecdaa9df8d55761d2afc9f2b87e26d55f379ca16430d21` |
| `logs/f-proof07.log` | `8d0986d23cb975f1ac8197ce9b71287b53db32aefdbc802c320d5e3fea589412` |
| `f-proof07/source.sha256` | `8f3d963bf601e9e03dc29840cacac92a7cabd4be519c79a99ca082ab7ae46afa` |
| `a07-proof.jar` | `04ab465ad5500e0bee38ba4daf6f31f1434d00065cd916085415b2858392c6f6` |
| `B/reports/probe-paths.json` | `5e318ab11461a0c5ea0b40e51d06d4cdf7457e936636617b2fa6c1fb6f7edbef` |
| `fa07/verification/probe-a/build/reports/probe-paths.json` | `1021575807171199dc80616da2936d5d49215344a03541a21c5f4add6e506f35` |
| `B/reports/compile-isolation.json` | `fad79b996818d412e830ec0c557f13ccd2af51cc081f9de79ae236332f01ad42` |
| `B/test-results/roleV3BoundaryTest/TEST-appletrain.verification.roles.ProductionBoundaryTest.xml` | `ff3f71db41bd7db8d6e703b20b80ee7ede24fec4a088c7aafd3d1a70ab2baa2c` |
| `f-proof07/headers.json` | `9ddbafa101cbc9bbfc8c4b37f0ee3ea0c7bbf87b333d50b10c41a55611f1abfe` |
| `f-proof07/role-check.json` | `15730f30205701ddce6ab4a93ce4b1eb9294d547a86307063f09731779103652` |

## FR07-896a634b3a64 观察员跨维度修订复核

2026-12-20，主执行者在测试服复现了携带有效标记前往下界后再次收到旧进度的问题。上节 `a07-proof.jar` 保留为旧版对照。**修订版已完成独立复建和静态边界复核**。新产物 `a07b-proof.jar` 于 10:12:47 UTC 就绪，17,066 字节，与 `fa07b.jar` 及作者原构建逐字节相同。测试服的实际跨维度往返、安装与撤装由主执行者记录。本次未启动客户端或连接远程环境。

### 复建与差异

沿用上节命令及 `full7`、`frozen07`，将 `f-proof07` 替换为全新目录 `f-proof07b`，日志为 `logs/f-proof07b.log`，对照包改为 `fa07b.jar`。构建前后 V5 通过。冻结目录的文件摘要、只读权限、5 个上游包、15 个共享文件及 wrapper 均与前次相同。上次源码可从 `f-proof07/verification/probe-a` 复现。

- 11 个输入文件中只有 `Observer.java` 与 `fabric.mod.json` 变化。独立与作者两次构建的源码和编译结果一致。最终包仍含 5 个类、5 个资源文件和清单。对比旧版，变化仅限 Fabric 元数据、`Observer` 和它的两个内部类，视图编解码与客户端类未变。
- 43 秒执行 9 个任务，构建退出码为零，3 项公共边界测试通过，无跳过。普通 `test` 无源码。仍有 100 条 API Guardian 注解警告。单次 Gradle 进程已退出。调试日志中仍有移除注册地址后关闭钩子再次移除的提示。
- 两份实际解析各含 113 项编译、120 项运行输入。按名称去重 126 项，70 项字节相同。其余 56 份重映射包均有时间差异，其中 52 份有顺序差异，13,986 个非目录文件的名称及解压字节相同。三条编译路径仍仅见 1,107 个上游公开类，无额外实现类。主包和分类器的类表、7,071 个成员及编译隔离报告与本轮首版一致。

### 新入口与授权

1. `productionUsesOnlyTheRoleBootstrap` 会查旧入口、Mixin、受限调用和角色提供者，不能单凭测试名推断没有其他入口。单包依赖扫描零违规，观察员唯一人工提示列出三个入口。核对成品与字节码，`main` 和 `sre:role_bootstrap` 都声明 `probe.a.Observer`。前者只在 `onInitialize` 注册一次 Fabric 跨世界监听，后者只按原方式绑定角色服务、状态和行为。两者没有重复注册同一事件。`sre:role_client_bootstrap` 仍是唯一 HUD 入口，只有 `ObserverClient` 引用客户端类。
2. 在冻结 Core 主包中，`LifecycleEventsRegistrar` 以单参数 `register` 订阅 `AFTER_PLAYER_CHANGE_WORLD`，其维度回调执行 `sendCurrentRoleState`。实际解析的 Fabric API Base 中，`ArrayBackedEvent` 将单参数注册放入 `DEFAULT_PHASE`。观察员在该默认阶段前安排 `probe_a:revoke_before_resync`，先撤销旧状态，避免依靠模组加载先后。
3. 如果旅行者有非空观察历史，清理限于该玩家的 `probe_a:watch` 槽和 `probe_a:mark` 冷却。若旅行者是被标记者，仅从出发世界在线持有者的当前标记中移除该目标，保留计数、历史和冷却。历史仍为 `NONE`，进度仍为 `OWNER`，没有新增同步字段、网络入口或第三方权限。
4. 修订后的 [ObserverTrial](../../../../verification/sre-refactor/challenge/java/test/challenge/ObserverTrial.java) 分别让目标和持有者在 100 tick 期限内往返下界，检查标记、进度、冷却、技能和结算。[ChallengeClient](../../../../verification/sre-refactor/challenge/java/test/challenge/ChallengeClient.java) 从持有者确认有效标记后开始查解码数据，发现旧进度即报错，并在两端检查维度与缓存。仅核对脚本不能证明实测已通过。监听器枚举出发世界在线玩家，以上两个在线场景无法单独判定持有者离线期间目标快速往返、再重连的结果。

### 修订版复核文件

路径仍相对 `build/sre-20261220/`，此表的 `B` 代表 `f-proof07b/verification/probe-a/build`。

| 文件 | SHA-256 |
| --- | --- |
| `logs/f-proof07b.log` | `c20b7703deb76113efb8c98dfd87aaa40c026e9b081424de155d047d210c250c` |
| `f-proof07b/source.sha256` | `1ff17eb7bc01af50bbd2c76652dfd6eeeaaa0438df970e945f6a48af488064a2` |
| `a07b-proof.jar` | `4e461e9e4e134da4066b8a8f1d44ded01a949d81afe1de4122c6b6f5ded8607e` |
| `B/reports/probe-paths.json` | `c32d137b8f03de0f7b3628f049f36344f4491c8b13e309c55e52b41cebb20f35` |
| `fa07b/verification/probe-a/build/reports/probe-paths.json` | `69d9a36e9deeb25c11c8f8e953c812da9a8e4c557d11fb3fdd77a6aa1f8ab09f` |
| `B/reports/compile-isolation.json` | `fad79b996818d412e830ec0c557f13ccd2af51cc081f9de79ae236332f01ad42` |
| `B/test-results/roleV3BoundaryTest/TEST-appletrain.verification.roles.ProductionBoundaryTest.xml` | `edb0cb5fef7f4a9dc6f2d1291cb82759c024907cca24b580c427cce984241d9b` |
| `f-proof07b/headers.json` | `9ddbafa101cbc9bbfc8c4b37f0ee3ea0c7bbf87b333d50b10c41a55611f1abfe` |
| `f-proof07b/role-check.json` | `ca93173ee312c3bee0c37bc413a625de4868acdffdc2f66bc9fdae32467a1aee` |

## FR07-896a634b3a64 观察员 HUD 绑定复核

2026-12-20，**补正资源后的观察员独立复建与静态绑定核对通过**。使用同一只读 `frozen07`、`full7` 及前述离线命令，改用新目录 `f-proof07d` 和日志 `logs/f-proof07d.log`。10:37:14 UTC 生成 `a07d-proof.jar`，17,082 字节，与 `fa07d.jar` 及作者原构建逐字节相同。此前 `a07b-proof.jar` 保留为缺少 HUD 绑定的对照。

### F02 显示链路

- 上次核对确认了客户端入口和回调注册，但漏查了角色展示资源是否选中该回调。公共边界测试的 `checkAssets` 调用 `RoleAssets.decode` 检查格式。没有 `hud_widget` 的资源可以成功解码。仅凭这项测试和本人状态已同步，无法确认绘制发生。
- [展示资源](../../../../verification/probe-a/src/main/resources/assets/probe_a/sre_roles/watch.json) 新增 `"hud_widget": "probe_a:watch"`。在冻结 L1 主包中，`RoleAssets` 从该字段解析标识。`RoleClientAssets` 的渲染回调按当前角色读取资源，`hud()` 为空就返回，否则用这个标识从 HUD 表查询并调用 `HudWidget.draw`。[客户端入口](../../../../verification/probe-a/src/main/java/probe/a/ObserverClient.java) 使用 `Observer.ROLE.location()` 登记，字节码中该键为 `probe_a:watch`，与新资源一致。逆序对照包 `z07d.jar` 的字段也已改为 `probe_z:watch`。
- 回调在无玩家、无世界或旁观时直接返回，只读取本人 UUID 的进度槽。有值才画进度，当前目标非空且剩余时间为正才绘制倒计时。两种语言的两条显示键各有一个参数。本次复核没有启动客户端。正式记录 F02 时仍要在测试服确认持有者实际绘制、其他人无专属绘制、过期与失权后正确消失。

### 构建与隔离

V5 前后通过，冻结目录 15 份文件的合并摘要仍为 `f38cb8f271eaae336e382ff53b241fd53e56ccd0a51807cd42b4b165757bb6e2`。独立和作者两份构建的 11 个输入文件一致。相对上次，仅 `assets/probe_a/sre_roles/watch.json` 变化。最终两版 ZIP 的条目集合相同，只有该文件的解压字节变化，五个类、服务端定义、入口、翻译与清单均不变。[G03 复核](review-G03.md) 也已使用新包重跑。

43 秒执行 9 个任务，公共边界 3 项通过，普通 `test` 无源码。仍有 100 条 API Guardian 注解警告，单次进程移除注册地址后关闭钩子再次移除的调试提示与上次相同，退出码为零。两次构建各解析 113 项编译、120 项运行输入。按名去重 126 项中 70 项摘要相同，其余 56 份重映射包均有时间差别，52 份还有顺序差别。13,986 个解压文件逐一相同。编译隔离报告与上版一致，三条编译路径中上游类型均为 1,107 个公开类。7,071 个公开或受保护成员在对应运行主包均能找到。

证据相对 `build/sre-20261220/`，表中 `B` 指 `f-proof07d/verification/probe-a/build`。

| 文件 | SHA-256 |
| --- | --- |
| `logs/f-proof07d.log` | `dccc5f2159509af3933a01c7bb5983ca2291f5871c90b889a6648ba9b2de6926` |
| `f-proof07d/source.sha256` | `b0875d4f08b9d4b02ba422c61e1bb57da54b97af9c7cfa2452b246839ba3cd0c` |
| `a07d-proof.jar` | `da505440b76a9bd6626199bf96a83b807a90ab58aa25d225e71723084e6c7df6` |
| `B/resources/main/assets/probe_a/sre_roles/watch.json` | `38049b40a37bbaef4168d5622d88787fcb41a952ccd067da7504f129c9a272c5` |
| `B/reports/probe-paths.json` | `3e2a4fe9e4c9ce0b52bdb7b852751f5442c415d7656829d4f654bb2d215a8c8e` |
| `fa07d/verification/probe-a/build/reports/probe-paths.json` | `30a04cae099af103c79269be96d7d620de1c9221aa72eee85063cbd63d574067` |
| `B/reports/compile-isolation.json` | `fad79b996818d412e830ec0c557f13ccd2af51cc081f9de79ae236332f01ad42` |
| `B/test-results/roleV3BoundaryTest/TEST-appletrain.verification.roles.ProductionBoundaryTest.xml` | `b7236079c97978d239797e8f4576cf93995412b6aa034cda6428ac475ec7f95d` |
| `f-proof07d/headers.json` | `9ddbafa101cbc9bbfc8c4b37f0ee3ea0c7bbf87b333d50b10c41a55611f1abfe` |
