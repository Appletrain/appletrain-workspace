# G04-1 命途依赖与 timegap 还原独立复核

2026-12-20，技术复核人 Codex（offers）。仅核对 [FR07-896a634b3a64](upstream-fr07.json) 的 20 项隔离输入与现存复建副本。**命途两种定版方法各重复成功两次。优先建议维护人评估统一到 Loader 0.19.3。timegap 可由指定提交加差异和独立 wrapper 还原，单用提交仍缺输入。** 未修改子仓、启动 JVM、联网或签批。正式范围和依赖选择仍待确认。

下文路径以工作区的 `build/sre-20261220/` 为基准。先读取原始日志、XML、JAR、编译报告、缓存依赖及 Git 对象，用 Python 标准库独立计算。再逐项核对 [命途记录](paths-fr07.json) 和 [timegap 记录](timegap-source-fr07.json)，两份文件的 SHA-256 前 16 位分别为 `b3c4691567c24a2c` 和 `a7fc093a3f7ddf60`。六份复建日志、十六份 XML 的摘要与用例数、三类编译任务中的依赖类名交集、清单、归档摘要和输入差异均相符。复建测试不重复计入 [G04 全量基线](G04-migration.md)。

## 命途两种定版方法

### 执行方提供的参数

五份副本位于 `pathscheck07/<副本>/mods/paths-role`。各仓文件中的 `loader_version` 均保留 0.18.2。`control` 采用原声明。`aligned` 与 `aligned2` 额外加载 `pathscheck07/pin.init.gradle`（`c5e5ddc9b12de23d`），对命途根项目全部配置强制使用项目声明的 Loader 版本。`runtime193a` 和 `runtime193b` 由执行方声明使用以下命令，`dst` 为各自隔离工作区，未加载强制降版脚本。

```bash
./gradlew build dependencyInsight --dependency fabric-loader --configuration runtimeClasspath \
  --no-daemon --offline --max-workers=2 --no-build-cache \
  -I "$dst/scripts/compile-isolation.init.gradle" -Ploader_version=0.19.3 \
  -PappletrainDistDir="$dst/dist"
```

### 现场文件可独立验证的结果

逐份比对 `full7.json`（`ecdbc694f5005b7f`）登记的 266 个命途输入、15 个共享依赖、工作区清单、编译隔离脚本和两份角色边界输入。各副本均一致。命途提交 `70cd2e14575daea6c025bd0d6cee02a8f89ca0a8` 有 268 项，捕获时排除 `libs/.gitkeep` 和 `libs/README.txt`，其余文件中 8 项有开工前差异。不能把 266 项当作清洁提交的全量检出。

每个副本日志均记录 16 项任务实际执行，未见构建缓存命中或跳过。`processTestResources` 无源。各副本的 `ProductionBoundaryTest` 为 3 项，`PathsRoleAuditTest` 为 12 项，`SheerHeartModelAuditTest` 为 3 项。逐个 XML 核对测试名、数量、失败、错误与跳过标志，五轮各 18 项全过，名称集合与 FR07 相同。

以下均为 SHA-256 前 16 位。日志位于 `logs/fr07-paths-<副本>.log`。编译与测试列按 Loader / Mixin 排列，Mixin 版本均另带 `+mixin.0.8.7`。测试列来自常规 JUnit 暂存类路径。主包来自 `dist/`，与同次 `build/libs/` 完全相同。

| 副本 | 编译 | 常规测试 | 编译隔离报告 | 主包 | 日志 |
| --- | --- | --- | --- | --- | --- |
| `control` | 0.18.2 / 0.17.3 | 0.19.3 / 0.17.3 | `adda2e41c377d98d` | `a51746b3283ebfca` | `f29d7844c7aa8730` |
| `aligned` | 0.18.2 / 0.16.5 | 0.18.2 / 0.16.5 | `4dd881795eef6693` | `b7ab42c3046fd5be` | `01c2a237b7b72a9c` |
| `aligned2` | 0.18.2 / 0.16.5 | 0.18.2 / 0.16.5 | `4dd881795eef6693` | `b7ab42c3046fd5be` | `5a5b2b3fdea51d2c` |
| `runtime193a` | 0.19.3 / 0.17.3 | 0.19.3 / 0.17.3 | `fc7151271b8f20ce` | `a51746b3283ebfca` | `bce543ee2b238bb0` |
| `runtime193b` | 0.19.3 / 0.17.3 | 0.19.3 / 0.17.3 | `fc7151271b8f20ce` | `a51746b3283ebfca` | `c29be23f226956f1` |

- 编译核查逐一读取 `build/reports/compile-isolation.json` 中的 `compileJava`、`compileRoleV3Boundary`、`compileTestJava`。将两版缓存 JAR 中的类名相减，Loader 旧版独有 1 项、新版独有 16 项，Mixin 分别独有 1 项、22 项。每个任务都命中表中版本的全部类名，另一版独有类命中为零。统一到 0.19.3 后相对 `control` 恰好多出 16 项、少 1 项，全部来自 Loader。强制 0.18.2 后相对 `control` 少 26 项，分属 Mixin 22 项、MixinExtras 3 项和 ASM 1 项，另增加 1 个旧版 Mixin 类名。
- 常规测试按命途 `build.gradle` 第 108～125 行，以工程规范路径的 Java 字符串哈希定位 `gradle/pathsrole-test-runtime-*/libs`。每个副本 132 份 JAR，选出的 Loader 和 Mixin 与相应缓存包逐字节一致。五份 `dependencyInsight` 日志的 `runtimeClasspath` 版本与测试目录一致，降版两次均有 `forced`。0.18.2 搭配 MixinExtras 0.5.0、ASM 9.9，0.19.3 搭配 0.5.4、9.10.1，与两份 `fabric-installer.json` 吻合。旧组 `base` 的测试目录为 Loader 0.19.3 搭配旧版 Mixin 0.16.5。即使还原旧主包摘要，测试依赖仍可能不同。
- 两类主包的 367 个 ZIP 条目中仅 `META-INF/MANIFEST.MF` 的 `Fabric-Loader-Version`、`Fabric-Mixin-Version` 有差异，分别为 0.18.2 / 0.16.5 和 0.19.3 / 0.17.3。211 个类和其余资源均相同。五次开发包与旧组及 FR07 都相同。下表列出完整摘要。

| 产物 | SHA-256 |
| --- | --- |
| 旧组、两次强制 0.18.2 主包 | `b7ab42c3046fd5bee05c7941c39e443f0fafb6df4e3e58372ff52d195cc6bfa1` |
| FR07、对照、两次统一到 0.19.3 主包 | `a51746b3283ebfca69dedfceda7e7682a37d72f6184d30e1aebf2f7bb89c7a30` |
| 命途开发包 | `4dfb65ebbaedb0a5e95c119e01c886585fc02e07d35a7dee728eb27e42781fd8` |

GeckoLib 4.9.2 在本地 POM 的 runtime 依赖和 Gradle 模块的 runtimeElements 均指定 Loader 0.19.3。其包内的 Loader 下限为 `>=0.17`，命途包内为 `>=0.18.2`。**建议优先评估 0.19.3**，因为该组合保留 FR07 主包、消除编译与测试的版本差异，并满足当前 GeckoLib 的运行依赖声明。强制降版会覆盖此声明。项目属性覆盖只证明当前依赖图可复建，未来传递依赖仍可能改变选择。由维护人确认后再固定版本和校验输入，复查正式专服与客户端的实际加载版本、预设与受影响功能。此次校验未观察正式游戏进程，不能给现有正式部署作兼容承诺。

## timegap 的来源与还原边界

1. 只读取得 `mods/timegap` 提交 `6f89d3512877252737cedcb5cae6fa302bfda77b` 的 62 个 Git blob。在内存按补丁块的原行号、上下文、行尾及新增和删除行重建文件，并逆向逐块恢复。独立计算得 `review-patches/timegap-input-fr07.patch` 为 61,586 字节，摘要 `4e4d3ed066a6a68bf34a2050cb6876f7ddce930f12ad5e180d3ebd1da59d5651`。修改 18 项、新增 6 项、删除 6 项。正向所得 62 项与 `base`、`full7`、`migration/restored2` 及登记摘要逐项相同，逆向逐字节回到原提交。未混入 [G04 行为修正提案](G04-timegap.md)。
2. 提交含 `gradlew.bat` 和 wrapper 的 properties，缺 `gradlew` 和 `gradle/wrapper/gradle-wrapper.jar`。前者由开工前差异补入，副本模式为 0755。后者被 timegap 的 `.gitignore` 第 10 行忽略。从 L1 提交 `346966e39e4ccda52cecf8c8a40afdece043b091` 同路径直接读出 43,764 字节的 Git blob，与 timegap 本地忽略文件及三个副本完全一致，SHA-256 为 `7d3a4ac4de1c32b59bc6a4eb8ecb8e612ccd0cf1ae1e99f66902da64df296172`。仅 wrapper JAR 来自 L1，保留 timegap 指向 Gradle 9.6.1 的原配置。62 项登记输入之外需单独核这一项。
3. `migration/restored2` 的 15 个共享依赖及工作区四项辅助输入均与 FR07 登记相符。`logs/timegap-restored2.log`（`968fad7fc1f5318a`）显示 11 项任务实际执行，角色边界 XML 的 3 项均通过。常规 `test` 为 `NO-SOURCE`，无运行时依赖分析结果。主包 99 个条目、43 个类。重建主包和开发包与 FR07、旧组均逐字节相同，编译隔离报告与 FR07 相同。

| 复建产物 | SHA-256 |
| --- | --- |
| `TimeGap-1.0.0.jar` | `441abf6998da59ab2d520abd917b9a38b121d8c5979fdd91a1f9b699374a5dc7` |
| `TimeGap-1.0.0-dev.jar` | `851209ae3b5502fee0be67a1b66f5f59c8605d21f74c67eb8a292785dba469e9` |
| `compile-isolation.json` | `d740ed32ee2e88fc60943a80a8453aeb8d6855886fbffb8e32164a226a51386e` |

六份复建副本的工作区编译依赖均为 SRE 的 `api`、`role-api` 和 Core 的 `api`。Loom 本地重映射缓存中，两个含类的上游包存在归档字节差异。逐个解压对照 FR07 同仓缓存后，Core 的 463 项和 SRE 角色接口的 828 项路径及内容均相同，分别含 428 和 679 个类。SRE 的 `api` 为空归档。命途副本中可以观察到 ZIP 条目顺序及时间不同。不要将缓存包的原始摘要误作交付主包摘要。

**剩余限制**　timegap 的还原依赖本机保留的工作树差异、可核实的外部 wrapper 来源、共享依赖和离线缓存。仍需维护人将完整输入纳入可审计的受控来源，从干净检出复建，并另行处理跨局坐标、购物拒单副作用及死亡来源等 [兼容性问题](G04-timegap.md)。复建一致不解决这些玩法问题。任何试验主包均未获准替换交付组合。
