# G04 存量迁移与旧接口去留

2026-12-20，Offers 独立复核 [FR07-896a634b3a64](upstream-fr07.json)。**G04-1 的 20 仓隔离构建、仓内依赖与产物核对通过。命途的外部依赖有两种解析结果，发布前须锁定。** G04-2 的双预设实测由集成方另取证。正式范围、仓库维护人、阶段签认和发布仍待确认。本次复核只读取已有构建和验证结果，修改本文及清单，未运行 Gradle、游戏或远程命令。

[逐仓清单](MIGRATION.csv) 与 [MODULES.csv](../MODULES.csv) 一一对应。48 段样本从 `mods/<仓库>/src/main/java/` 定位，`#` 后为起止行，编译声明的行号指各仓 `build.gradle`。署名取运行主包的 `authors`。复核时原表的责任人均为空，署名和历史提交不足以确认维护权。清单按“旧”“FR01”“FR03”“FR07”分列，早期结果原样保留。“同名同内容 class 数”均以旧组为参照，按顶层 JAR 中的类路径逐项比较，不展开内嵌第三方包。

## FR07 复核结论

下列路径相对 `build/sre-20261220/`，表内摘要为 SHA-256 前 16 位。隔离环境使用 Java 21、Minecraft 1.21.1、Mojang 映射、Fabric API 0.116.13+1.21.1、Loom 1.17.13、Gradle 9.6.1。主流程见 `full7/build-all.sh`，按清单拓扑逐仓调用 wrapper，带 `--no-daemon` 与编译隔离脚本。8 个发布节点执行 `build publishToMavenLocal`，其余执行 `build`。

| 核对项 | 证据与摘要 | 结果 |
| --- | --- | --- |
| 源码、共享输入 | `full7.json` · `ecdbc694f5005b7f` | 逐件核对 20 仓登记的 13,138 份文件及 15 个共享包。18 仓下游与旧组输入记录完全相同。相对 FR06，L1 改 1 份文件，Core 改 4 份 |
| 冻结与来源 | [E04](E.md)、`frozen07/upstream.json` · `896a634b3a647cec` | 实验提交 L1 `561f06bf5c55`、Core `bf7e84a47288`。冻结五件、只读 Maven 的五个包及四个元数据都与 `maven-full7` 对应文件一致。两主包另核 `full7/dist`，三个接口摘要自 FR03 未变 |
| G04-1 构建 | `logs/full7-build.log` · `9757707bb6cf9afa` | 20 个模块成功，日志显示时长相加 30 分 04 秒。6 仓共 29 次任务命中缓存，已逐仓列名，测试任务无缓存命中。第 4061～4124 行为产物、热点、严格边界与编译审计 |
| 全量交付核对 | `full7/build/verification/SHA256SUMS` · `51234ce0aac00a62`、同目录 `release-plan.json` · `243abb4c0f161ec5` | 文件名、内部 ID、版本、来源目录、依赖、两侧计划及摘要相符。两端各 20 包，不含挑战包。隔离副本 `scripts/release-scope.json` 仍为 `approved=false` |
| 公开接口 | 同目录 `api-consumers.json` · `c85e53564d95222a`、`api-impact.json` · `570cb34d7fee2f23` | 相对旧组有 8 个变化类型，17 个直接消费者，重编 Core 及全部 18 个下游。Core 主包仍引用 110 个 L1 实现类型。下游未检出实现引用、退役成员引用或旧编译头 |
| 角色与注入 | 同目录 `role-boundaries.json` · `ee5818a9c6e181ea`、`role-inventory.json` · `32c097132b341bea`、`mixin-inventory.json` · `f762d6ef5dee912c` | 922 条登记边、630 条人工提示逐条与 FR03 相同，无额外边或闲置许可。[优先跟进](review-G03.csv) 仍有 68 条。17 仓 262 项角色清单、20 仓 182 个 Mixin 声明，实际启用量按预设另核 |
| G04-2 运行 | [集成证据](G.md)、[第二作者复建](G01.md) | 两作者挑战、20 仓双预设和部分提供者缺席是不同组合。本文只核静态结果，保留每仓“代表复验要求”。影响报告涉及 8 组可选联动，完整运行计划列 12 组，必须区分提供者有无 |

### 逐仓输入和迁移判断

复核了 55 处编译声明、48 段代码、主包入口类与元数据、依赖和停用次序。48 段所在文件与 FR03 同内容。上游继续使用按报价名匹配和带请求身份的预约。下游 3,014 个类逐字节与旧组相同，17 个主包摘要相同，命途差异见下文。保留下方分批、撤装和旧接口删除条件，不因一次编译成功删除旧入口。第二作者曾遇到的双侧资源、显式报价回调及首步同步问题，分别可在[公开指南](../../../../verification/sre-refactor/README.md) 第 23～32 和 55 行查到处理方法。

逐个读取 20 份 `build/reports/compile-isolation.json`，核对脚本摘要及 63 项编译任务的 2,535,980 条类路径记录。每项取非本仓的工作区类名，与该任务声明的上游分类包、Loom 实际重映射缓存按类名并集比对。57 项包含仓内输入，另 6 项为 L1 的 4 项和 Lottery 两个预启动编译。已知仓内类中额外及缺失均为零。同坐标 L1 两个 API 在 17 个消费者的缓存里合并为 0 和 679 个类，两个外观仓单独保留 229 个基础类。缓存 ZIP 可因封装差异有不同摘要，另按类名及解压字节计算下表摘要。

| 使用位置 | 仓内类数 | 类清单摘要 | 实际内容 |
| --- | ---: | --- | --- |
| Core 主实现与测试 | 3,410 | `a3e0ff84974ad8bd` | L1 dev。模块输出与隔离 Maven 归档摘要均为 `20ea322bd6b0f72d` |
| Core API、规则、示例 | 679 | `3c5ad3460d03977c` | L1 api 229 和 role-api 450。另核 `logs/fr07-abi-cache.log` 的缓存摘要及正反例 |
| 14 个下游主编译 | 1,107 | `a81e0afd90c1e1cc` | L1 两个接口和 Core api 428。另与两个作者的 `fa07`、`fa07b`、`g-author07`、`gb07` 重映射接口类逐字节比对一致 |
| 牛仔、沃芬 | 1,211 | `5bffbcdda3961f77` | 再加 Lottery api 104，模块与隔离 Maven 包均为 `5aab19c3167c06d6` |
| 两个外观仓 | 333 | `73623fbde52dcc00` | 只用 L1 api 和 Lottery api |

按仓内类归属、实际缓存、冻结及模块成品交叉核对，未见旧实现串入。清单的跨仓类计数限于审计器已知类名。编译报告未记录每项下载 URL，静态核对也无法排除运行期反射及旧插件的动态依赖。

### 测试与重跑口径

- `full7/mods/<仓库>/build/test-results/*/TEST-*.xml` 合计 **3,682 项，零失败、错误及跳过**，含 15 仓各 3 项角色边界测试。单列 Core `sceneCorpusTest` 的 2 项，类名与方法名在 `test` 中均已通过，未重复计入。见 `logs/fr07-scenes.log` · `c14d975e0721b2b4` 和 `fr07-scenes-proof.txt` · `322c5c40a1e7eda3`。
- 8 仓默认 `test` 无源，7 仓另有角色边界 XML，pifu 四组自检分别通过 133、76、10、9 项，另核 634 个皮肤。牛仔默认 `test` 被禁用，按 `build.gradle` 第 112～145 行逐名核对 18 个 JavaExec 自测，均实际执行。故障注入日志含故意写入失败和清理异常。该仓 3 条 XML 只覆盖角色边界，18 个 JavaExec 另计。奶酪、风凉和小羽仅跳过源码包重映射。
- 另外读取 `logs/fr07-{alone,core,lottery,settlement}.xml`，分别为 110、137、110、1 个用例，均无失败、错误或跳过。开发 GameTest 与候选双端环境不同，不并入上述 XML 总数。构建日志仍有部分重映射、缺少注解类及 Gradle 兼容性警告，需结合实际装载核对。

### 命途的清单和依赖差异

旧组与 FR07 的 `Paths-Role-1.1.0.jar` 分别为 `b7ab42c3046fd5be` 和 `a51746b3283ebfca`。367 个 ZIP 条目仅 `META-INF/MANIFEST.MF` 改动两行，`Fabric-Loader-Version` 从 0.18.2 到 0.19.3，`Fabric-Mixin-Version` 从 0.16.5+mixin.0.8.7 到 0.17.3+mixin.0.8.7。211 个类、资源及 `fabric.mod.json` 相同。旧组、FR01、FR03～FR07 的 dev 均为 `4dfb65ebbaedb0a5`，FR01 与 FR07 主包相同。

1. `mods/paths-role/gradle.properties` 第 8 行和 `build.gradle` 第 65 行直接声明 Loader 0.18.2。第 91 行引入 GeckoLib 4.9.2，在缓存的 POM 与 Gradle 模块元数据中运行时依赖 Loader 0.19.3。命途自身运行声明为 `>=0.18.2`，GeckoLib 包内运行声明为 `>=0.17`。这些版本下限未变。
2. 将命途 `compileJava` 报告与两版 Loader 的类名集合逐一比较，FR07 包含 0.18.2 的 748 个类，缺少 0.19.3 独有的 16 个类。集成方 `logs/fr07-paths-insight.log` · `51a55e3de1138d43` 显示 `runtimeClasspath` 解析到 0.19.3。根据 `build.gradle` 第 108～125 行的工程路径哈希找到 `gradle/pathsrole-test-runtime-*/libs`，上述七轮测试环境均为 Loader 0.19.3。旧组与 FR03～FR06 搭配 Mixin 0.16.5、MixinExtras 0.5.0、ASM 9.9，FR01 与 FR07 则是 0.17.3、0.5.4、9.10.1。FR06 到 FR07 的主编译类路径增加 26 项、移除 1 项，差异均属于这三组依赖。
3. 本地 Loom 1.17.13 的 `ModConfigurationRemapper` 在已有 installer 数据时忽略后续来源，`JarManifestService` 读取 installer 和 Mixin 依赖。两版 Loader 的 `fabric-installer.json` 正对应上述两套依赖。此机制可解释两种清单，原始日志未记录各轮首先读取哪个 installer。当前证据能定位到第三方工具依赖选择，无法从主包字节推断目标服务器和客户端实际加载的版本。

集成方另做三个独立副本。逐一核查 `pathscheck07/<副本>/mods/paths-role`，各 266 份登记输入均与 `full7.json` 相符，含原构建脚本。只有两份对照额外使用 `-I pathscheck07/pin.init.gradle`（`c5e5ddc9b12de23d`），在所有配置强制使用项目声明的 Loader 版本。三个副本各执行 16 个任务，dev 均与 FR07 相同，角色边界 3 项及常规 15 项全部通过，均未计入 3,682 项。

| 副本 | 运行时 Loader | 类路径报告摘要 | 主包摘要 | `logs/fr07-paths-<副本>.log` 摘要 |
| --- | --- | --- | --- | --- |
| `control` | 0.19.3 | `adda2e41c377d98d` | `a51746b3283ebfca`，与 FR07 相同 | `f29d7844c7aa8730` |
| `aligned` | 0.18.2 强制 | `4dd881795eef6693` | `b7ab42c3046fd5be`，与旧组相同 | `01c2a237b7b72a9c` |
| `aligned2` | 0.18.2 强制 | `4dd881795eef6693` | `b7ab42c3046fd5be`，与旧组相同 | `5a5b2b3fdea51d2c` |
| `runtime193a` | 0.19.3 项目参数 | `fc7151271b8f20ce` | `a51746b3283ebfca`，与 FR07 相同 | `bce543ee2b238bb0` |
| `runtime193b` | 0.19.3 项目参数 | `fc7151271b8f20ce` | `a51746b3283ebfca`，与 FR07 相同 | `c29be23f226956f1` |

追加两个 `runtime193` 副本，逐一还原 266 个输入及 15 个共享依赖，使用同一批 Maven 上游。执行方传入 `-Ploader_version=0.19.3`，不加载强制降版的初始化脚本。每份均使用仓库 wrapper、离线依赖、禁用构建缓存，16 个任务全部执行。每份 15 项常规测试和 3 项角色边界测试均通过。开发包与 FR07 字节相同，主包和编译隔离报告在两个新副本间也逐字节一致。未计入全量构建用例数。

[五份对照证据](paths-fr07.json)保留 Loader 和 Mixin 两版 JAR 的摘要、类名与运行结果。三个编译任务逐一核对。原 `control` 命中 Loader 0.18.2 独有的 1 个类名和新版 Mixin 独有的 22 个类名。两个 `aligned` 副本只命中两种旧版各自的 1 个独有名。两个 `runtime193` 副本命中 Loader 0.19.3 独有的 16 个类名与新版 Mixin 的 22 个独有名，均不含两种旧版的独有名。类名核对识别了编译路径的差别，实际运行时还要查看启动器与专服安装。

建议维护人优先评审统一到 0.19.3。它满足 GeckoLib 声明的运行依赖，并能两次得到现有 FR07 主包。强制 0.18.2 则两次恢复了旧组摘要，但覆盖了 GeckoLib 的运行依赖。两个方案都未写入命途仓或工作区版本配置。正式采用前仍须核对目标专服与客户端实际 Loader、Mixin 和配套库，在受审组合完整复建并复测。不可改写归档内清单或将单仓试验件替换进 20 项组合。

[新增构建的独立复核](review-G04-builds.md)还覆盖 timegap 的 [62 份输入还原](A.md)及三份构建报告比对。试验复建需要本批之前的工作树差异与单列 wrapper 来源。timegap 新旧输入的扩展场景和修复方案另见[专服复验](G04-timegap.md)。

## FR03 历史复核

| 组合 | 隔离目录 | 成功的模块构建 | 下游 18 个主包与旧组同摘要 | 旧组同内容下游 class | 最新模块 XML 总数 / 失败 / 跳过 | 整组结果 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [A-BASE20-1220](A.md) | `base` | 20 | 基线 | 3014 | 3655 / 0 / 5 | 旧发布脚本要求 19 项，A02 以隔离检查复核 20 项 |
| [FR01-28c44239c4b3](upstream-fr01.json) | `full` | 20 | 17 | 3014 | 3673 / 0 / 5 | 新增 7 条实现引用，严格检查拒绝 |
| [FR03-bd310e4a7274](upstream-fr03.json) | `full3` | 20 | 18 | 3014 | 3673 / 0 / 0 | 产物、API、角色边界及 182 个 Mixin 声明通过。G06 运行失败，等待 FR04 |

### G04-1 构建与解析

证据根目录为 `build/sre-20261220/`。确认 `full3/dist` 中 20 个主包全部就绪后，再按清单逐个解包。对应输入 `full3.json` 的 SHA-256 前 16 位为 `2e6f801a7fd89492`。旧组、FR01、FR03 的 18 份下游输入记录和 15 份共享依赖记录完全相同。仓库原始提交之外还存在工作树差异，复现使用逐文件摘要。L1 和 Core 在冻结副本中的实验提交分别为 `eefa4cbf7374` 和 `a71f673de29e`，不作为发布提交。

- 核对 [E04](E.md) 的五份文件，`frozen03/upstream.json` 与附档一致。两份主包、两份通用 API 和 L1 角色 API 的完整摘要逐一匹配 `frozen03/jars`、`frozen03/maven` 和 `maven-full3` 中各自唯一对应文件。主包另与 `full3/dist` 比对。两份通用 API 自 FR01 起未变，FR02 改 L1 角色接口，FR03 改 Core 主包。见 [ABI 复核](review-ABI.md) 和 [缺口处理](GAP-E01.md)。
- 20 个 `build/reports/compile-isolation.json` 与对应的构建脚本摘要匹配，共 63 个 Java 编译任务。Core 主实现使用 L1 dev，Core 的 API、角色规则及样例使用 L1 api 和 role-api。18 个下游所有已登记上游编译 JAR 都以 `-api.jar` 结尾。16 个角色或玩法仓在主编译类路径中能找到全部 229 个 L1 基础类、450 个 L1 角色类和 428 个 Core API 类。牛仔和沃芬另有 Lottery api。两个外观包只有 L1 基础与 Lottery 编译接口。下游均未出现 `GameSession`、`GameLifecycleManager` 或 `SingleMatchGate`。报告保存重映射后的文件名和类集合，无法单靠文件名证明缓存由哪个仓库下载。
- 严格检查将 Core 主实现对 L1 实现的目标类型从 FR01 的 113 个降为 110 个，新增违规归零。18 个下游均无直接实现类型、旧编译头或退役方法引用。逐仓按旧、新 API 指纹差集回查，共 8 个变化类型，直接涉及 17 个消费者。16 仓触及 `ShopEntry`，各 4 仓触及 `GameLifecycleEvents` 与 `RoleEconomyProfile`，其他五种类型只见于 Core。重编范围含 Core 及全部 18 个下游。清单中的 8 项可选联动来自影响报告。完整运行计划另列 12 项应测联动，均需按提供者有无分别验证。
- FR03 相对 FR01 仅 Core 与命途的主包摘要变化。命途的构建清单恢复到旧组的 Fabric Loader 0.18.2、Mixin 0.16.5+mixin.0.8.7。与旧组比较，所有 18 个下游的资源、配置、类和归档本身都逐字节相同。它们仍使用现有兼容路径，保留旧入口的理由和退役前提见逐仓清单。
- 重新核对 [G03 人工复核](review-G03.md) 的 [明细](review-G03.csv)。FR01 与 FR03 的 922 条登记边及 630 条提示逐条相同。68 条优先跟进项分布在 L1 39 条、pifu 17 条、Lottery 8 条及小羽 4 条。两份挑战包的独立入口提示未并入 20 项。

### 复跑、失败与复核文件

| 证据文件或路径 | SHA-256 前 16 位 | 实际结果 |
| --- | --- | --- |
| `logs/full3-first.log`、`logs/full3-first.xml` | `89e877de5a7bbd47`、`a4d881c26a796bf8` | 首轮 L1 默认 357 项有 1 项失败。40 人碰撞测试的 AREA 子场景加速比 0.92，重跑为 1.90。首轮异常保留，不能据重跑判定 H03 性能达标 |
| `logs/full3-build.log` | `a93411b3ed993a28` | 20 个成功模块时长合计 46 分 55 秒，4611～4653 行核对产物及严格检查。未见 FROM-CACHE，但开头 L1 复用了首轮已完成的编译和打包任务 |
| `logs/fr03-core-unit.log` | `f5a0afad9e334c41` | 后续 Core 默认测试重跑刷新了 XML。Core 最终 2230 项，场景和视频项均有成功记录。表格按复核时最新 XML 统计，不将同一测试重复累加 |
| `logs/fr03-scenes.log`、`logs/fr03-scenes-proof.txt` | `318393cae544d699`、`322c5c40a1e7eda3` | 独立场景语料重跑 2 条通过。仅列“追加场景重跑数”，未计进 3673 项 |
| `full3/build/verification/SHA256SUMS`、`release-plan.json` | `8e6cc6f93eed2f71`、`ca8e1a9ab86efea1` | 20 个包的 ID、文件名、版本、来源目录、构建前置和 SHA-256 匹配。服务端和客户端计划各 20 包，无试验包。范围文件仍为 `approved=false` |
| 同目录 `api-consumers.json`、`api-impact.json` | `b29dfb68130914ad`、`570cb34d7fee2f23` | 接口引用和影响集逐仓复算，零未知仓，零越界记录。仅限相关检查器的覆盖范围 |
| 同目录 `role-boundaries.json`、`mixin-inventory.json`、`role-inventory.json` | `cf9d24781a64ef42`、`f762d6ef5dee912c`、`32c097132b341bea` | 零额外边、零闲置许可，20 仓共 182 个 Mixin，17 个角色包共 262 个清单条目。未将条目数当作实际启用角色数 |

FR03 仍有 8 仓默认测试无源、牛仔默认测试禁用和 3 仓未生成重映射源码包，具体仓库与下方旧组一致。日志另证实 15 仓共 45 条角色边界用例、18 项牛仔自测、pifu 四组自检及 634 个皮肤审计。XML 数量不包含这些单独任务中的非 XML 断言。

生命周期和实机另计。独立 `logs/fr03-core.xml`（`a5d2ea92a2df11a0`）125 项中 1 项失败，远区块增量加载出现 2 次超时回退。另一份 `logs/join03-core.xml`（`f787325a8ac977e5`）125 项均通过。不能用一份替代另一份。单装与奖励两份 `fr03-alone.xml`、`fr03-lottery.xml` 各 107 项，`fr03-settlement.xml` 1 项，均无失败或跳过。

### G04-2 运行兼容与重验

[第二作者](G01.md) 记录的双侧资源必填字段和显式报价回调问题已在 [公开指南](../../../../verification/sre-refactor/README.md) 补齐。[G02](G.md) 的两预设合装、逆序和撤装属于独立挑战。完整 20 仓的预设切换还要核对 `vanilla-override` 的实际目录、冲突表、分组样本和非角色功能，不能凭挑战包的结果代替。清单“代表复验要求”是待核动作。

集成方在 G06 断线补测中报告，Netty 线程处理死亡时与主线程读取死亡状态发生并发冲突并触发空指针异常。此处保留报告和阻断结论，没有独立启动客户端复现。修复涉及上游，须回到 E04 建立 FR04，重核两仓五件、18 仓兼容、同冻结双挑战、断线后死亡处理和双预设实测。后续阶段不能沿用 FR03 的通过项签认。

## 旧组与 FR01 历史证据

以下位置相对于 `build/sre-20261220/`。旧组为 `A-BASE20-1220`，见 [A](A.md)。对照组为 `FR01-28c44239c4b3`，见 [E04](E.md) 和 [冻结五件](upstream-fr01.json)。工作区原始提交 `22be31f08366`，L1 `346966e39e4c`、Core `b7de8f28ca39`。原工作树有未提交差异。逐仓提交、两次输入树摘要和主包摘要均已保存在清单。旧、新副本的 `base.json`、`full.json` 摘要前 16 位分别为 `9a8c93b31154a56b`、`a85483d99e3cedb6`。18 仓下游输入记录及 15 个共享依赖记录两次完全相同。

构建环境为 OpenJDK 21.0.12、Minecraft 1.21.1、Mojang 映射、Loom 1.17.13 与 Gradle 9.6.1。旧、新工作区分别为 `base/`、`full/`，主包在各自 `dist/`。核查已有的 `./build-all.sh` 拓扑流程，按仓 wrapper 使用 `--no-daemon`，发布节点先做 `publishToMavenLocal`，其余做 `build`。具体仓的日志起止行写入清单。此次复核只读取文件，没有执行构建、启动游戏或访问远端。

| 输入与摘要前 16 位 | 观察 |
| --- | --- |
| `logs/base-build.log` · `43bc71274577176a` | 首次 Gradle 无法取得可用网络接口，启动失败，未计成功 |
| `logs/base-build2.log` · `34fb99b774d69c87` 和 `logs/base-build3.log` · `0f633b5e388a5389` | 前 15 仓后因 timegap 的 wrapper JAR 缺失中止。补齐有单独摘要的输入后续跑其余 5 仓。成功任务时长相加 29 分 58 秒。旧版发布脚本仍要求 19 项，第 928 行失败。正式锁定仍需独立验证 wrapper 可恢复 |
| `logs/verify20c.log` · `bab79c438bb5bc43` | 改用 A02 隔离检查重新核同一旧产物，20 个产物和 182 个 Mixin 声明通过，未批准正式范围 |
| `logs/full-build.log` · `e69fa553f0c6a709` | 20 仓成功任务时长相加 37 分 45 秒，4486～4515 行核对主包、升级热点及 182 个 Mixin。4516～4522 行为 7 条违规，最终进程非零退出。21～34 行可见 L1 编译和重映射任务命中缓存，不能宣称无缓存重建 |
| `full/build/verification/api-consumers.json` · `65e5882fcf040cd7` | 独立运行的编译输入报告覆盖 20 仓。18 下游均无实现类型引用、旧编译头或已退役方法引用。Core 主实现使用 L1 dev，记录 113 个实现目标类型。清单分别列出报告中 API 和 role-api 的引用类型数，二者有重叠 |
| `logs/g03-fr01.json` · `1041b984c03ce32b` | 对照全部 20 个主包完整摘要。922 条登记边，零额外违规、零闲置许可，630 条人工提示。其中 18 下游有 128 条，包含 85 条反射提示。已抽查样本和入口，未逐条排除动态加载风险 |

严格检查拦截的七条是 `StoreOfferBuyPayload` 的四个调用方（`C2SReceiverRegistrar`、`TicketShopItem`、`AppleShopComponent`、`AppleShopBuyPayload`），`WinnerIds` 的两个调用方（`GameEndTransitionScreen`、`ReplayBoardTexts`），以及 `AppleShopComponent` 对 `OfferKey` 的访问。后续 `full2.json`（`44b406e51b5fa1f5`）相对 `full.json` 已改变 L1 的 `src/roleApi/gameplay.api` 和同目录说明。新声明包括报价编解码及角色和报价标识读取、赢家文案查询。公开分类包本身属于冻结输入，运行主包即使同摘要也要另外核验。此处不将后续产物或测试计入 FR01。

### 旧组和 FR01 的测试数量与跳过原因

- 旧组 XML 共 3655 条，新组 3673 条。两组均为零失败、5 条跳过。跳过项在 Core，`SceneAssetBenchmarkTest` 和 `SceneDeltaBenchmarkTest` 各一条，`ReplayVideoAudioMuxTest` 一条，`ReplayVideoExportOptionsTest` 两条。相应场景基准和外部视频工具验证未取得结论。
- 两组各 15 仓实际运行 `roleV3BoundaryTest`，每仓 3 条，已计入 XML。其余五仓分别用 L1 的接口与角色签名、Core 的接口及角色例子、Lottery 的 `verifyIndependentSkins`、habitrain-skins 的 `verifySkinAssets` 和 pifu 的自检作相应范围检查。外观与奖励检查不能代替角色玩法验证。
- `bing`、`legion`、`morpheus`、`projektred`、`timegap`、`tulpa-addon`、`wofen` 的默认 `test` 无源，只有上述边界 XML。pifu 同样没有默认 JUnit 测试，两轮自检分别有 76、10、133、9 个断言和 634 个可注册皮肤检查。牛仔在 `build.gradle` 112～145 行禁用默认 `test`，改挂 18 个 JavaExec 自测，两轮均有执行记录，另有角色边界 XML。奶酪、风凉和小羽跳过的是源码包重映射，主包和测试均已产出。
- 命途两包摘要前缀 `b7ab42c3046f` 与 `a51746b3283e` 不同。367 个条目中仅 `META-INF/MANIFEST.MF` 内容变化，Fabric Loader 标记从 0.18.2 变为 0.19.3，Mixin 标记从 0.16.5+mixin.0.8.7 变为 0.17.3+mixin.0.8.7。两份源码配置均声明 Loader 0.18.2。FR03 的命途包已恢复相同摘要，仍需核实际运行环境。

## 分批与停用

保留 [原建议批次](../MODULES.csv)，批次表示迁移优先级。构建仍依赖清单拓扑，停用按消费者先行。以下是提请维护人审阅的技术顺序，不构成运维指令。

| 批次 | 代表样本和本轮决定 | 后续必须验证 |
| --- | --- | --- |
| 基础 2 仓 | 已改动两处高风险路径。[D01](D.md) 的歌手从按物品挑首项改为按角色及报价名绑定。[B](B.md) 的启动从按维度接续改为携带请求的预约 | 新 Core 要求 L1 提供 `starrailexpress_lifecycle_v2`。旧主包与新接口包不能混用。复验迟到确认、旧索引拒绝和真实实付 |
| 首批 6 仓 | 暗卫和猪形态已用绑定及只读查询，肥宅跨包用完整 ID，保留时隙回溯。Lottery 保留记录和既有提供者。覆盖包按 `ProductionBalance.enabled()` 决定是否注册替换 | 先核 timegap 可还原性、旧包和撤装。两预设比较 creeper、delayer 与 16 项修改的实际目录及冲突记录。补齐掉线、改角、巨化提供者有无、取消发奖和重试 |
| 玩法 4 仓 | 牛仔 NPC 是方块交互，七海训练用独立隔离规则，酒狐复活有局号和主人限制，狙击发射与嗜血的成功击杀分开 | 双预设分别验证 NPC 失效与待办、训练武器误伤、墓碑跨世界、空枪与判死取消。沃芬的 Lottery 为硬依赖，不能把缺失硬依赖当作可选联动缺席 |
| 角色 6 仓 | 保留风凉出生别名、萃香形态退出、小小恶魔随胜、军团双键、莫菲丝的梦境操控和红的个人推送。它们各有不同的失效或结算时点 | 逐仓交换角色、死亡、重连、强停，核对静态表和实际接收字段。小小恶魔为结算时随胜，不能给它增设主动停局 |
| 表现 2 仓 | 两个外观包走 Lottery 皮肤注册。法棍重载清理粒子，pifu 优先容器读取资源并保留回退 | 验证专服无 UI 加载、离线工作台、缺失资源、切装、切世界和重连。测试须使用测试服务器中的客户端 |

- `workspace.presets.json` 的生产预设声明 `vanilla-override`，经典预设列表为空。要同时核对实际配置、提供者是否已装入、注册报告与行为，不能仅根据文件列表判断某个 ID 已被替换。
- 两个皮肤仓均声明 Lottery api 和 L1 api。pifu 的构建清单只列 Lottery，`build.gradle` 第 65 行直接编译依赖 L1 api，当前由 Lottery 的上游顺序覆盖。覆盖包依赖移植包的关系见运行主包元数据。牛仔和沃芬编译与运行都需要 Lottery。奶酪只按 ID 查询可选牛仔，清单中安排先释放奶酪的巨化认领。
- 既有 SPI 许可取 `scripts/role_edges.json`。12 条为 Lottery 卡片、称号和菜单，4 条为牛仔别名及角色查询，5 条为七海训练区。登记岗位为 B，文件中的到期日为 2027-03-20。到期触发复审，不能自动延展或据此认定旧接口可删。若公开接口不足，按 [GAP 模板](../templates/GAP.md) 补两个消费者及最小用例，退回 E04。新样例不得复用这些既有许可。
- 全撤顺序为清单的 1～20。先停新局和写入，完成当前局与账本核对，再按序撤覆盖、角色、玩法、外观消费者，最后是牛仔、移植、Lottery、Core 和 L1。序号描述离线拆卸顺序，L1 和 Core 同组切换，均不可在半套状态下启动。局部失败只恢复当批及其必要的配套依赖。用 `base/dist/` 核对旧摘要，在同样的地图和配置副本上核原目录、无残留及原交易号。涉及未决扣款、发奖、权限泄露或旧存档无法读取时停止该批，保留现场，禁止自动重发。未在此处计时恢复，恢复耗时归 T34。
- 新旧兼容期结束后，先查源码、重映射字节码、反射、配置、旧插件和旧档中的真实消费者。逐仓满足清单的移除条件，双预设、授权和撤装复验通过后，再单独评审删接口。不得将零新增边解释为零旧债。

## 只读重算

从工作区根执行。需要保留旧组、FR01、FR03 和 FR07 的隔离目录及各自的类路径缓存。先核主包集合，再读冻结文件、输入树、角色边界、API 报告和最新 XML。若复验更新的冻结，将参数改为相应编号并提供同名输入。新列未登记时会打印各仓摘要和计数。每次遇到下游输入或类内容差异须核查该仓。此脚本不会构建、发布、写入台账或启动实例。

“样本片段 SHA256”按清单顺序逐段拼接定位符和给定范围的含首尾行原文，每行以 LF 结束，按 UTF-8 编码。类清单按包内路径排序，每行使用路径、一个空格、该类原始字节的 SHA-256 及 LF。无仓内编译输入记为 `-`。

```bash
python3 -B - FR07 <<'PY'
import csv, hashlib, json, re, sys, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

p = Path("build/sre-20261220")
d = Path("docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220")
def table(file):
    with (d / file).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))
def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()
def index(file):
    return json.loads(file.read_text(encoding="utf-8"))
def tests(root):
    totals = [0, 0, 0, 0]
    for file in (root / "build/test-results").glob("*/TEST-*.xml"):
        if file.parent.name == "sceneCorpusTest":
            continue
        r = ET.parse(file).getroot()
        n = int(r.attrib["tests"])
        totals[0] += n
        totals[1] += int(r.attrib["failures"]) + int(r.attrib["errors"])
        totals[2] += int(r.attrib["skipped"])
        if file.parent.name == "roleV3BoundaryTest":
            totals[3] += n
    return totals

target = sys.argv[1] if len(sys.argv) > 1 else "FR07"
assert re.fullmatch("FR[0-9]{2}", target) and int(target[2:]) >= 3
folder = "full" + str(int(target[2:]))
rows = table("evidence/MIGRATION.csv")
mods = {r["仓库"]: r for r in table("MODULES.csv")}
manifest = {m["id"]: m for m in index(p / folder / "workspace.manifest.json")["mods"] if m["status"] == "active"}
assert len(rows) == len(mods) == 20 and {r["仓库"] for r in rows} == mods.keys() == manifest.keys()
pos = {r["仓库"]: int(r["停用顺位"]) for r in rows}
assert sorted(pos.values()) == list(range(1, 21))
work = {"旧": "base", "FR01": "full", "FR03": "full3", target: folder}
workspace = p / folder
repo = p / ("maven-" + folder)
inputs = {t: index(p / (w + ".json")) for t, w in work.items()}
expected = {r["主包"] for r in rows}
for tag, subdir in work.items():
    assert inputs[tag]["shared"] == inputs["旧"]["shared"]
    assert {j.name for j in (p / subdir / "dist").glob("*.jar")} == expected
report = p / folder / "build/verification"
sums = {s.split()[1]: s.split()[0] for s in (report / "SHA256SUMS").read_text().splitlines()}
edges = index(report / "role-boundaries.json")
audit = index(report / "api-consumers.json")
assert not edges["unused"] and not edges["violations"]
assert not audit["violations"] and not audit["unknown"]
old_api = index(p / "base/build/verification/api-consumers.json")["api_fingerprints"]
new_api = audit["api_fingerprints"]
changes = {k for k in old_api.keys() | new_api.keys() if old_api.get(k) != new_api.get(k)}
impact_file = report / "api-impact.json"
if impact_file.exists():
    assert changes == set(index(impact_file)["changed"])
print("相对旧组的变化类型", len(changes))
assert set(edges["artifacts"]) == set(audit["consumers"]) == mods.keys()
freeze = d / ("evidence/upstream-" + target.lower() + ".json")
release = p / ("frozen" + target[2:])
assert digest(freeze) == digest(release / "upstream.json")
for f, h in index(freeze)["artifacts"].items():
    assert digest(release / "jars" / f) == h
    prefix = "star_rail_express-5.1.0" if f.startswith("sre") else "habitrain_core-2.2.0"
    name = prefix + re.sub("^(sre|core)", "", f)
    for store in (release / "maven", repo):
        files = list(store.rglob(name))
        assert len(files) == 1 and digest(files[0]) == h
for copied in (release / "maven").rglob("*"):
    if copied.is_file():
        assert digest(copied) == digest(repo / copied.relative_to(release / "maven"))
for name, h in inputs[target]["shared"].items():
    assert digest(workspace / "shared-libs" / name) == h
runtime = {"sre.jar": "star-rail-express", "core.jar": "habitrain-core"}
for artifact, module in runtime.items():
    jar = next(r["主包"] for r in rows if r["仓库"] == module)
    assert sums["dist/" + jar] == index(freeze)["artifacts"][artifact]
plan = index(report / "release-plan.json")
assert plan["scope"] == "full" and not plan["unknown"] and set(plan["mods"]) == mods.keys()
assert plan["presets"] == index(p / folder / "workspace.presets.json")
assert all(side == {Path(k).name:h for k,h in sums.items()} for side in plan["sides"].values())

def class_map(path):
    with zipfile.ZipFile(path) as jar:
        return {k: hashlib.sha256(jar.read(k)).hexdigest()
                for k in jar.namelist() if k.endswith(".class")}
def lines_sha(lines):
    return hashlib.sha256("".join(s + "\n" for s in lines).encode()).hexdigest()
def check_samples(src, row):
    samples = []
    for span in row["样本路径及行号"].split():
        path, bounds = span.split("#")
        lo, hi = map(int, bounds.split("-"))
        lines = (src / "src/main/java" / path).read_text(encoding="utf-8").splitlines()
        assert 0 < lo <= hi <= len(lines)
        samples += [span, *lines[lo-1:hi]]
    assert lines_sha(samples) == row["FR07样本片段SHA256"]

owners = {c+".class":k for c,k in audit["class_owners"].items()}
dev = next(repo.rglob("star_rail_express-*-dev.jar"))
inputs_by_name = {j.name: set(class_map(j)) for j in [dev, *repo.rglob("*-api.jar")]}
build = (p / "logs" / (folder + "-build.log")).read_text(encoding="utf-8").splitlines()
stats = [0, 0, 0]
def check_tasks(src, row, tasks):
    key = row["仓库"]
    mapped = {}
    assert {k:t["jars"] for k,t in tasks.items()} == audit["consumers"][key]["compile_inputs"]
    for name, task in tasks.items():
        stats[0] += 1
        stats[1] += bool(task["jars"])
        stats[2] += len(task["classes"])
        actual, wanted = {}, set()
        for jar in task["jars"]:
            if jar not in mapped:
                paths = [dev] if jar == dev.name else list((src / ".gradle/loom-cache/remapped_mods").rglob(jar))
                assert len(paths) == 1, (key, jar, paths)
                mapped[jar] = class_map(paths[0])
            assert not actual.keys() & mapped[jar].keys()
            actual.update(mapped[jar])
            wanted.update(inputs_by_name[re.sub("-[0-9a-f]{8}-", "-", jar)])
        found = {c for c in task["classes"] if owners.get(c, key) != key}
        assert set(actual) == wanted == found, (key, name, found - wanted, wanted - found)
        if target == "FR07" and name == "compileJava":
            expected = lines_sha(k + " " + actual[k] for k in sorted(actual)) if actual else "-"
            assert expected == row["FR07主编译上游类摘要SHA256"]
            assert len(actual) == int(row["FR07主编译上游类数"])
    if target != "FR07":
        return
    assert len(tasks) == int(row["FR07编译任务数"])
    check_samples(src, row)
    lo, hi = map(int, row["FR07构建日志"].split("#")[-1].split("-"))
    lines = build[lo-1:hi]
    assert "(mods/" + key + ")" in lines[0] and lines[-1].startswith("BUILD SUCCESSFUL")
    cached = sorted(s.split()[2][1:] for s in lines if s.endswith(" FROM-CACHE"))
    assert (" ".join(cached) or "-") == row["FR07缓存任务"]
    if key == "train-double-kghua":
        gradle = (src / "build.gradle").read_text(encoding="utf-8")
        cases = re.findall(r"^\s+(\w+SelfTest): ", gradle, re.M)
        ran = re.findall(r"^> Task :(\w+SelfTest)$", "\n".join(lines), re.M)
        assert sorted(ran) == sorted(cases) and len(ran) == int(row["FR07牛仔JavaExec数"]) == 18
    corpus = src / "build/test-results/sceneCorpusTest"
    def successful(xml):
        root = ET.parse(xml).getroot()
        assert all(int(root.attrib[k]) == 0 for k in ("errors", "failures", "skipped"))
        return {(c.attrib["classname"], c.attrib["name"]) for c in root.iter("testcase")}
    repeats = 0
    for xml in corpus.glob("TEST-*.xml"):
        assert successful(xml) <= successful(corpus.parent / "test" / xml.name)
        repeats += len(successful(xml))
    assert repeats == int(row["FR07追加场景重跑数"])

proof = {t: [0, 0] for t in work if t != "旧"}
for r in rows:
    key = r["仓库"]
    m = manifest[key]
    assert r["模组ID"] == m["mod_id"] and r["版本"] == m["version"]
    assert set(r["构建前置"].split()) - {"-"} == set(m["depends_on"])
    assert all(pos[key] < pos[dep] for dep in m["depends_on"])
    assert all(r[k] == mods[key][k] for k in ("层", "模组ID", "版本", "构建前置", "建议批次"))
    jars = {}
    for t, folder in work.items():
        src = p / folder / m["dir"]
        jar = p / folder / "dist" / r["主包"]
        jars[t] = jar
        if t + "包SHA256" in r:
            assert digest(jar) == r[t + "包SHA256"]
            assert inputs[t]["repos"][key]["tree"] == r[t + "输入树SHA256"]
            assert tests(src) == [int(r[t + k]) for k in ("XML总数", "失败", "跳过", "角色边界数")]
        else:
            print(key, digest(jar), tests(src))
        with zipfile.ZipFile(jar) as z:
            meta = json.loads(z.read("fabric.mod.json"))
            assert meta["id"] == m["mod_id"] and meta["version"] == m["version"]
        if t == target:
            assert sums["dist/" + jar.name] == digest(jar) == edges["artifacts"][key]
            for rel, h in inputs[t]["repos"][key]["files"].items():
                assert digest(src / rel) == h, (key, rel)
            f = src / "build/reports/compile-isolation.json"
            if t + "类路径报告SHA256" in r:
                assert digest(f) == r[t + "类路径报告SHA256"]
            cp = index(f)
            assert cp["build_sha256"] == digest(src / "build.gradle")
            check_tasks(src, r, cp["tasks"])
            assert plan["mods"][key]["sha256"] == digest(jar)
            if m["layer"] >= 3:
                assert all(j.endswith("-api.jar") for v in cp["tasks"].values() for j in v["jars"])
                assert not audit["consumers"][key]["implementation_references"]
        if t == target and t != "FR03" and digest(jar) != r["FR03包SHA256"]:
            print("相对 FR03 摘要变化", key, digest(jar))
        if m["layer"] < 3 or t == "旧":
            continue
        assert inputs[t]["repos"][key] == inputs["旧"]["repos"][key]
        proof[t][0] += digest(jars["旧"]) == digest(jar)
        with zipfile.ZipFile(jars["旧"]) as old, zipfile.ZipFile(jar) as new:
            assert set(old.namelist()) == set(new.namelist())
            changed = [k for k in old.namelist() if old.read(k) != new.read(k)]
            assert not any(k.endswith(".class") for k in changed), (key, changed[:5])
            proof[t][1] += sum(k.endswith(".class") for k in old.namelist())
            if changed:
                print(t, key, changed)
print("任务、含上游任务、类路径记录", *stats)
if target == "FR07":
    role = "mods/paths-role"
    jar = Path("dist/Paths-Role-1.1.0.jar")
    devjar = Path(role) / "build/devlibs/Paths-Role-1.1.0-dev.jar"
    with zipfile.ZipFile(p / "base" / jar) as old, zipfile.ZipFile(workspace / jar) as new:
        def manifest(z):
            text = z.read("META-INF/MANIFEST.MF").decode("utf-8")
            return dict(s.split(": ", 1) for s in text.splitlines() if s)
        a, b = manifest(old), manifest(new)
        assert a.keys() == b.keys()
        assert {k for k in a if a[k] != b[k]} == {"Fabric-Loader-Version", "Fabric-Mixin-Version"}
    for run in ("control", "aligned", "aligned2", "runtime193a", "runtime193b"):
        variant = p / "pathscheck07" / run
        log = (p / "logs" / ("fr07-paths-" + run + ".log")).read_text(encoding="utf-8")
        pinned_low = run.startswith("aligned")
        version = "0.18.2 (forced)" if pinned_low else "0.19.3"
        assert "net.fabricmc:fabric-loader:" + version in log and "BUILD SUCCESSFUL" in log
        for rel, h in inputs[target]["repos"]["paths-role"]["files"].items():
            assert digest(variant / role / rel) == h
        assert tests(variant / role) == [18, 0, 0, 3]
        assert digest(variant / devjar) == digest(workspace / devjar)
        assert digest(variant / jar) == digest((p / "base" if pinned_low else workspace) / jar)
        print(run, version, digest(variant / jar)[:16])
for t, values in proof.items():
    log = (p / "logs" / (work[t] + "-build.log")).read_text(encoding="utf-8")
    print(t, *values, len(re.findall("^BUILD SUCCESSFUL", log, re.M)),
          log.count("ERROR: main/impl:"), log.splitlines()[-1].split(":")[0][:48])
PY
```

实跑输出中，FR01 为 `17 3014 20 7`，FR03 为 `18 3014 20 0`，FR07 为 `17 3014 20 0`。四列依次是同摘要下游包数、下游同内容类数、成功构建模块数和新增实现边错误数。FR01 日志以非零退出收束，FR03 和 FR07 均以 20 个产物、182 个声明通过收束。G04 的运行、签认和恢复仍按 [GATES](../GATES.md) 及 [PILOT](../PILOT.md) 单独取证。
