# Build, Verification & Testing (`habitrain-skins`)

> 源码依据：`mods/habitrain-skins/build.gradle`、`gradle.properties`、`settings.gradle`、`.github/workflows/ci.yml`、`tools/verify-{release,pistol}-mixins.gradle`。

---

## 1. 工具链、Maven 依赖与标准命令

- **坐标与版本**：`com.mike.habitrainskins:habitrain_skins:1.1.0`（`sre_version=5.1.0`、`lottery_version=1.3.0`）。
- **工具链**：Java `21`、Minecraft `1.21.1`（Official Mojang Mappings）、Fabric Loom `1.17.13`、Fabric Loader `0.18.2`、Fabric API `0.116.13+1.21.1`、`org.gradle.jvmargs=-Xmx2G`。
- **核心依赖（Scheme A: Maven）**：
  - Lottery 1.3.0 的 :api 供编译，完整包使用 modRuntimeOnly 供测试及本地客户端执行，避免运行仅供编译的接口类时调用未映射的原版方法。
  - SRE 5.1.0 的 :api 提供强类型事件，:legacy-api 提供现有帽子与蓄力等公开签名。
  - `include modImplementation("dev.kosmx.player-anim:player-animation-lib-fabric:2.0.4+1.21.1")`（JiJ，`depends` `player-animator >= 2.0.4`）；`modCompileOnly` `cloth-config-fabric:15.0.140`；`compileOnly` `mixinextras-fabric:0.5.0`。

```bash
cd mods/habitrain-skins

# 1. 完整构建（编译 + 26 项 JUnit 契约测试 + verifySkinAssets + remapJar + copyReleaseJar 到 dist/）
./gradlew build --no-daemon

# 2. 改动 @Pseudo 上游 Mixin 或升级 SRE 版本后，复核生产重映射签名（对照 ../star-rail-express/build/libs/）
./gradlew -I tools/verify-release-mixins.gradle build --no-daemon

# 3. 含离线工作台源码与 AssetWorkspaceTest 的联合测试（工作台代码绝不打入发布 JAR）
./gradlew -I tools/workbench.gradle test build --no-daemon --offline

# 4. 手枪 Mixin 注入顺序校验（须先运行带 -Dmixin.debug.export=true 的 client-smoke）
./gradlew -I tools/verify-pistol-mixins.gradle verifyPistolMixinOrder --no-daemon
```

- **测试暂存目录**：`stageTestRuntime` 暂存至 `~/.gradle/habitrain-skins-test-runtime/<sha256-24>`（单实例固定路径，**不要在同一工作区并发跑两个 `habitrain-skins` 测试进程**）。
- **产物归集与 CI**：`copyReleaseJar`（挂载 `assemble`）复制到 `-PappletrainDistDir` → `../../dist` → `build/release`；CI（`.github/workflows/ci.yml`）在 `push`/`PR` 至 `main` 时构建并发布至 GitHub Packages。

---

## 2. `verifySkinAssets` 六重构建期资源闸门

挂接在 `check` 上且每次必跑（`outputs.upToDateWhen { false }`）：

1. **物品模型与贴图**：`from/to ∈ [0,16]`、`rotation.angle ∈ {-45, -22.5, 0, 22.5, 45}`、每面 `uv ∈ [0,16]`、`#texture` 存在且 PNG 魔数合法。
2. **粒子定义**：`assets/*/particles/*.json` 引用贴图位于 `textures/particle/` 且为合法 PNG。
3. **成套资产、AWP 网格、导入目录与法棍阶段**：检查 `requiredSkinAssets`、`baguette_stage_0..5.json`、`geometry/back/awp*.json`（material `0/1`、4 顶点、3 分量法线、UV `[0,1]`）以及 `tools/blockbench-skins/catalog.json` 与 AWP 在 `zh_cn`/`en_us` 的三键翻译。
4. **枪声 Ogg 容器与声道**：`usp_s_shoot.ogg` / `deagle_shoot.ogg` 必须为 `44100 Hz / 2 ch` Vorbis；`*_3p.ogg` 必须为 `44100 Hz / 1 ch`（否则 OpenAL 无法 3D 距离衰减）。
5. **帽子底物标签与客户端 Mixin 守卫**：校验 `hat.json` 包含 `spring_hat` / `traffic_cone` 且客户端仅登记 ClawCameraMixin 并注册 HEAD 绘制入口。
6. **帽子 `display.head` 头顶落点数学校验**：按原版 `CustomHeadLayer#translateToHead` 公式校验 `spring_hat`（`8.0..23.2`）与 `traffic_cone`（`8.0..21.0`）锚点且未颠倒。

---

## 3. 26 项 JUnit 契约测试分布（`src/test/java`）

- **综合与公共（3）**：`SkinAuditRegressionTest`（ZYX 欧拉提取、AWP 流式网格解析、`MotionProfile` 二分/校验、可重入渲染作用域、时间轴缓存、21 项 `StaticSkinSpecs.ownKeys()` 与 `UspRig` 不可变性）、`BaguetteWearTest`、`ClawHitContractTest`。
- **动作配置（1）**：`MotionProfileTest`。
- **各武器/帽子客户端契约（22）**：翠影爪刃（5）、苍星织梦（4）、MCS2 匕首（3）、手枪/USP/沙鹰（5，含 `StandaloneUnwrapAndSoundRegressionTest`）、帽子/弹簧（3）、法棍（2）；外加工作台测试 `AssetWorkspaceTest`（仅 `-I tools/workbench.gradle`）。
- 生产包校验由 tools/verify-release-mixins.gradle 检查镜头、服务端事件、渲染注册和工作台隔离。tools/verify-pistol-mixins.gradle 在测试客户端导出类上检查共享手持、持有者及声音入口。
