# Build & Testing (`habitrain-core`)

> 源码依据：`mods/habitrain-core/build.gradle`、`settings.gradle`、`gradle.properties`、`.github/workflows/ci.yml`。

---

## 1. 工具链、Maven 与 `shared-libs/` 依赖规则

- **固定工具链**：Gradle `9.6.1`、Java `21`（`options.release = 21`）、`org.gradle.jvmargs=-Xmx2G`（禁止删除或降低）、Minecraft `1.21.1`（Official Mojang Mappings）、Fabric Loom `1.17.13`、Fabric Loader `0.18.2`、Fabric API `0.116.13+1.21.1`。
- **坐标与版本**：`com.habitrain.core:habitrain_core:2.1.2`（`sre_version=5.0.0`）。
- **关键依赖边界**：
  - **上游 SRE `:dev` classifier**：`implementation("org.agmas:star_rail_express:${project.sre_version}:dev") { transitive = false }`（优先解析 `mavenLocal()`，回退 `Appletrain/star-rail-express` GitHub Packages）。使用 named `:dev` JAR 避免 Loom 重映射成品时漏掉继承静态方法（如 `Block.simpleCodec`）。
  - **第三方外部 JAR**：通过 `resolveVendorJar(filename)` 按 `-PappletrainSharedLibs` → `$APPLETRAIN_SHARED_LIBS` → `libs/` → `../../shared-libs/` 顺序解析（`sodium`、`wathe`、`ratatouille`、`fabric-carpet`、`voicechat`、`sre-lib`、`exposure`、`ForgeConfigAPIPort`、`architectury`）；`libs/` 目录只保留 `README.md`，严禁提交二进制 JAR。
  - **Jar-in-Jar 嵌套**：`include modImplementation("dev.kosmx.player-anim:player-animation-lib-fabric:2.0.4+1.21.1")`。
  - **禁止 Iris 硬编译依赖**：`ShaderMonitor` 通过纯反射探测。
- **`settings.gradle` 离线与锁恢复**：
  - 启动前自动检查 `~/.gradle/caches/fabric-loom` 与 `.gradle/loom-cache` 中 PID 已死亡的 `.lock`/`.pid` 文件并回收；若本地已存在完整 Mojang 清单缓存，自动启用 `gradle.startParameter.offline = true`（拉取新远程依赖时传 `-Ponline`）。

### 标准命令（在 `mods/habitrain-core` 下执行，必须带 `--no-daemon`）

```bash
# 完整构建 + 全部四组隔离测试 + 发布到 Maven Local（供下游 L3/L4 联调）
./gradlew build publishToMavenLocal --no-daemon

# 需要拉取新远程依赖时显式联网
./gradlew build publishToMavenLocal -Ponline --no-daemon

# 启动开发客户端
./gradlew runClient --no-daemon

# 生产 Mixin 字节码校验（需先从隔离运行目录导出 .mixin.out/class）
./gradlew verifyProductionMixins -Ps0RuntimeDir=<isolated-run-dir> -Ps0Dedicated=false --no-daemon
```

---

## 2. `stageTestRuntime` 与四组隔离测试架构（339 个测试类）

`tasks.named("test")` 与 `check` 均显式依赖全部独立 JVM 测试任务，保证运行 `./gradlew test --no-daemon` 或 `./gradlew build --no-daemon` 不会漏跑真实 Bootstrap 测试：

| Gradle Task | 职责与隔离机制 |
| --- | --- |
| `stageTestRuntime`（`Sync`） | 将 `main`/`test` 编译输出、`src/test/resources`（含 `junit-platform.properties` 与 `META-INF/services` 自动激活 `RoleSpiTestInstaller`）及 `testRuntimeClasspath` 同步到 `~/.gradle/habitrain-core-test-runtime/<sha256-24>/`（纯 ASCII 路径 + UTF-8 + 独立 `build/test-config/<taskName>`） |
| `test` | 主单测集，显式排除下方 6 个真实 Minecraft Bootstrap 测试类 |
| `greedPouchTest` | 独立 JVM 运行 `GreedPouchItemTest` |
| `replacementRoleBootstrapTest` | 独立 JVM 运行 `ReplacementRoleBootstrapTest` |
| `apiRuntimeRegressionTest` | `forkEvery = 1`（每类独占 JVM），运行 `ApiRuntimeRegressionTest`、`ProviderConstructorFailureTest`、`SnakeFruitRuntimeTest`、`DroneOperatorRuntimeTest` |

> **新增测试铁律**：凡调用 `SharedConstants.tryDetectVersion()` / `Bootstrap.bootStrap()` 且可能污染静态注册表的重型集成测试，必须从 `test` 任务排除并加入独立 JVM 测试任务。

### 核心架构守卫单测速查

| 测试类 | 守卫目标 |
| --- | --- |
| `api/ApiLayerDependencyGuardTest` | ASM9 扫描 `com/habitrain/core/api/**/*.class` 及 LDC 常量：零实现层依赖、`api.spi` 完整、零公开测试钩子 |
| `api/VersionConstantsConsistencyTest` | `CoreApi.API_VERSION`（`2.5`）/`ROLE_API_VERSION`（`2.0`）、`sre_version`（`5.0.0`）与 `fabric.mod.json`、`README.md`、`docs/版本与安装依赖.md` 及 classpath 上 `SRE` 一致 |
| `api/CoreApi24RollbackAndOwnershipTest` | 校验 API `2.5`、`match.rollback`/`effect.ownership`/`menu.inventory` 能力键及 `EffectOwnershipBridgeImpl` |
| `api/role/v2/V2Overhaul210Test` | 校验 `SkillTargetGuardApi`、`C2SValidationGuards` 及 v2.1.0 契约 |
| `api/spi/CoreSpiWiringTest` | 反射扫描 `CoreSpi` 全部公共 `*Bridge` 非 null 且非 NOOP |
| `network/S1RoleWireBoundaryTest` | 分配前长度/可读字节双检与 UTF-8 双向预算 |
| `CommandTreeRegressionTest` | 根命令树结构与权限门控 |
| `mixin/S8MixinOwnershipTest` | `HabiMixinPlugin` 精确归属、不劫持第三方错误、保留 `ErrorAction` |
| `game/sre/mixin/SafetyMixinInjectionPointTest` | `guards` 与 `rest_area` Mixin 注入点字节码静态预检 |
| `game/sre/replay/ReplayCold{TierArchive,PortMultiplex,TransferServer}Test` | 热冷分层（5G/30G）、SCRAM 无明文、`HBRC v1` 端口复用透传与真实 Netty TCP 传输校验 |
| `scene/compat/SceneDedicatedServerClassLoadingTest` | 公共 `scene/` 零客户端类引用 |
| `scene/client/replay/ReplayBoardVisualGeometryTest` | 结算展板无 cutout/无重叠、CCW 外法线、控制台间隙 |
| `client/title/Habi{BootUiLogic,LoadingPerfStage1,LoadingStage2,WorldEntry}Test` | 动效启动 5-stem 音频锁相、5 桶进度、Stage 1/2 泵帧与三幕进服单调不回退 |
| `verification/ProductionMixinVerifierTest` | 生产 Mixin 校验器自检 |

---

## 3. 产物归集、发布与 CI

- `assemble` 挂载两个复制任务：
  - `copyReleaseJar` → `build/release/habitrain_core-<version>-restored.jar`
  - `copyDistJar` → `-PappletrainDistDir` 或工作区顶层 `../../dist/`（若目录存在）
- `publishToMavenLocal` 发布 `com.habitrain.core:habitrain_core:<version>` 供下游 `habitrain-lottery` 与 `paths-role` 本地消费。
- GitHub Actions（`.github/workflows/ci.yml`）：`push`/`PR` 至 `main` 时从 `Appletrain/appletrain-workspace` 下载 `vendor-libs-v1`、`./gradlew build --no-daemon -Ponline`，并在 `push` 到 `main` 时发布至 GitHub Packages。
