# Build & Testing (`habitrain-core`)

> 源码依据：`mods/habitrain-core/build.gradle`、`settings.gradle`、`gradle.properties`、`.github/workflows/ci.yml`。

---

## 1. 工具链、Maven 与 `shared-libs/` 依赖规则

- **固定工具链**：Gradle `9.6.1`、Java `21`（`options.release = 21`）、`org.gradle.jvmargs=-Xmx2G`（禁止删除或降低）、Minecraft `1.21.1`（Official Mojang Mappings）、Fabric Loom `1.17.13`、Fabric Loader `0.18.2`、Fabric API `0.116.13+1.21.1`。
- **坐标与版本**：`com.habitrain.core:habitrain_core:2.2.0`（`sre_version=5.1.0`）。`fabric.mod.json` 要求 `starrailexpress >=5.1.0`。先发布 SRE 到本地 Maven，再构建 Core。升级或回滚时成对更换主 JAR。SRE 线协议仍为 `5.0.0`。
- **API 构件**　`gradle/api-sourceset-isolation.gradle` 单独编译 `src/api/java`，仅继承外部依赖。主代码和测试可引用 API 输出。`check` 包含 `verifyApiSourcePurity`，`assemble` 经 `apiRawJar`、`remapApiJar` 生成不嵌套依赖的 `:api` classifier。公开契约供编译使用，运行时只安装已含 API 的完整制品。
- **关键依赖边界**：
  - **上游 SRE `:dev` classifier**：`implementation("org.agmas:star_rail_express:${project.sre_version}:dev") { transitive = false }`（优先解析 `mavenLocal()`，回退 `Appletrain/star-rail-express` GitHub Packages）。使用 named `:dev` JAR 避免 Loom 重映射成品时漏掉继承静态方法（如 `Block.simpleCodec`）。
  - **第三方外部 JAR**：通过 `resolveVendorJar(filename)` 按 `-PappletrainSharedLibs` → `$APPLETRAIN_SHARED_LIBS` → `libs/` → `../../shared-libs/` 顺序解析（`sodium`、`wathe`、`ratatouille`、`fabric-carpet`、`voicechat`、`sre-lib`、`exposure`、`ForgeConfigAPIPort`、`architectury`）；`libs/` 目录只保留 `README.md`，严禁提交二进制 JAR。
  - **Jar-in-Jar 嵌套**：`include modImplementation("dev.kosmx.player-anim:player-animation-lib-fabric:2.0.4+1.21.1")`。
  - **禁止 Iris 硬编译依赖**：`ShaderMonitor` 通过纯反射探测。
- **`settings.gradle` 离线与锁恢复**：
  - 启动前自动检查 `~/.gradle/caches/fabric-loom` 与 `.gradle/loom-cache` 中 PID 已死亡的 `.lock`/`.pid` 文件并回收；若本地已存在完整 Mojang 清单缓存，自动启用 `gradle.startParameter.offline = true`（拉取新远程依赖时传 `-Ponline`）。

### 标准命令（在 `mods/habitrain-core` 下执行，必须带 `--no-daemon`）

```bash
# 完整构建 + 全部五组隔离测试 + 发布到 Maven Local（供下游 L3/L4 联调）
./gradlew build publishToMavenLocal --no-daemon

# 需要拉取新远程依赖时显式联网
./gradlew build publishToMavenLocal -Ponline --no-daemon

# 启动开发客户端
./gradlew runClient --no-daemon

# 专用服生产映射校验，路径替换为实际含 mods/ 与 .mixin.out/class 的隔离运行目录
./gradlew verifyProductionMixins -Ps0RuntimeDir=../../build/phase1/production-all -Ps0Dedicated=true --no-daemon
```

---

## 2. `stageTestRuntime` 与五组隔离测试

`CoreLifecycle` 与可信实现必须具有同一个 `CodeSource`。生产制品将 API 合入主 JAR，Loom 开发运行使用合并的 named `jar`。测试把两类输出合并到同一个暂存目录。分别安装两个 JAR 或把两个 classes 目录直接放到测试类路径上，都会破坏来源检查。应修正装配方式，保留生命周期权限校验和 `compileApiJava` 的单向依赖。

2.2.0 的 Step 2 构建报告共 2,190 项测试，其中 5 项跳过，失败与错误均为 0。[生产重映射验证](./mixins-and-sre-compat.md) 另行运行。

`test` 依赖下方四个独立 JVM 测试任务，`check` 和 `build` 通过 `test` 一并运行。无头初始化与真实 Minecraft 引导必须使用不同 JVM，避免已启动的注册表掩盖静态初始化问题。

| Gradle Task | 职责与隔离机制 |
| --- | --- |
| `stageTestRuntime`（`Sync`） | 将 `api` 和 `main` 输出合并至暂存的 `main/`，将 `test` 编译输出、`src/test/resources`（含 `junit-platform.properties` 与 `META-INF/services` 自动激活 `RoleSpiTestInstaller`）及 `testRuntimeClasspath` 同步到 `~/.gradle/habitrain-core-test-runtime/<sha256-24>/`（纯 ASCII 路径 + UTF-8 + 独立 `build/test-config/<taskName>`） |
| `test` | 主单测集，排除下方独立运行的 7 个测试类 |
| `headlessClinitTest` | 独立 JVM 运行 `guardrails/HeadlessClinitPurityTest`，用暂存的生产类初始化全部 `com.habitrain.core.api` 和 `com.habitrain.core.client.gui` 类，包含内部类 |
| `greedPouchTest` | 独立 JVM 运行 `GreedPouchItemTest` |
| `replacementRoleBootstrapTest` | 独立 JVM 运行 `ReplacementRoleBootstrapTest` |
| `apiRuntimeRegressionTest` | `forkEvery = 1`（每类独占 JVM），运行 `ApiRuntimeRegressionTest`、`ProviderConstructorFailureTest`、`SnakeFruitRuntimeTest`、`DroneOperatorRuntimeTest` |

> **新增测试铁律**：凡调用 `SharedConstants.tryDetectVersion()` / `Bootstrap.bootStrap()` 且可能污染静态注册表的重型集成测试，必须从 `test` 任务排除并加入独立 JVM 测试任务。

### 核心架构守卫单测速查

| 测试类 | 守卫目标 |
| --- | --- |
| `api/ApiLayerDependencyGuardTest` | ASM9 扫描 `com/habitrain/core/api/**/*.class` 及 LDC 常量：零实现层依赖、`api.spi` 完整、零公开测试钩子 |
| `api/VersionConstantsConsistencyTest` | `CoreApi.API_VERSION`（`2.5`）/`ROLE_API_VERSION`（`2.0`）、`sre_version`（`5.1.0`）与 `fabric.mod.json`、`README.md`、`docs/版本与安装依赖.md` 及 classpath 上 `SRE` 一致 |
| `api/CoreApi24RollbackAndOwnershipTest` | 校验 API `2.5`、`match.rollback`/`effect.ownership`/`menu.inventory` 能力键及 `EffectOwnershipBridgeImpl` |
| `api/role/v2/V2Overhaul210Test` | 校验 `SkillTargetGuardApi`、`C2SValidationGuards` 及 v2.1.0 契约 |
| `api/spi/CoreSpiWiringTest` | 反射扫描 `CoreSpi` 全部公共 `*Bridge` 非 null 且非 NOOP |
| `network/S1RoleWireBoundaryTest` | 分配前长度/可读字节双检与 UTF-8 双向预算 |
| `CommandTreeRegressionTest` | 根命令树结构与权限门控 |
| `guardrails/MixinPackagePurityTest` | 三份配置、默认注入要求和[受管包声明](./mixins-and-sre-compat.md) |
| `mixin/S8MixinOwnershipTest` | `HabiMixinPlugin` 精确归属、不劫持第三方错误、保留 `ErrorAction` |
| `game/sre/mixin/SafetyMixinInjectionPointTest` | 原生守卫、MixinExtras 包装后方法体、休息区攻击与状态注入点静态预检 |
| `game/sre/replay/ReplayCold{TierArchive,PortMultiplex,TransferServer}Test` | 热冷分层（5G/30G）、SCRAM 无明文、`HBRC v1` 端口复用透传与真实 Netty TCP 传输校验 |
| `scene/compat/SceneDedicatedServerClassLoadingTest` | 公共 `scene/` 零客户端类引用 |
| `scene/client/replay/ReplayBoardVisualGeometryTest` | 结算展板无 cutout/无重叠、CCW 外法线、控制台间隙 |
| `client/title/Habi{BootUiLogic,LoadingPerfStage1,LoadingStage2,WorldEntry}Test` | 动效启动 5-stem 音频锁相、5 桶进度、Stage 1/2 泵帧与三幕进服单调不回退 |
| `game/sre/mixin/RoleFixMixinCompatibilityTest` | 核对全部受管配置和编译产物的 `@Mixin` 集合及选择器目标 |
| `verification/ProductionMixinVerifierTest` | 生产 Mixin 校验器自检 |

---

## 3. 产物归集、发布与 CI

- `assemble` 挂载两个复制任务：
  - `copyReleaseJar` → `build/release/habitrain_core-<version>-restored.jar`
  - `copyDistJar` → `-PappletrainDistDir` 或工作区顶层 `../../dist/`（若目录存在）
- `publishToMavenLocal` 发布 `com.habitrain.core:habitrain_core:2.2.0` 与 `:api` classifier 供下游 `habitrain-lottery` 与 `paths-role` 本地消费。
- GitHub Actions（`.github/workflows/ci.yml`）：`push`/`PR` 至 `main` 时从 `Appletrain/appletrain-workspace` 下载 `vendor-libs-v1`、`./gradlew build --no-daemon -Ponline`，并在 `push` 到 `main` 时发布至 GitHub Packages。
