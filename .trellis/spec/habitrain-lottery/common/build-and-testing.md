# Build & Testing (`habitrain-lottery`)

> 源码依据：`mods/habitrain-lottery/build.gradle`、`settings.gradle`、`gradle.properties`、`.github/workflows/ci.yml`。

---

## 1. 依赖、工具链与标准命令

- **坐标与版本**：`com.habitrain.lottery:habitrain_lottery:1.2.1`（`sre_version=5.0.0`、`core_version=2.1.2`）。
- **工具链**：Java `21`、Minecraft `1.21.1`（Official Mojang Mappings）、Fabric Loom `1.17.13`、Fabric Loader `0.18.2`、Fabric API `0.116.13+1.21.1`、`org.gradle.jvmargs=-Xmx2G`。
- **上游依赖解析（Scheme A）**：
  - `modImplementation` 消费 `org.agmas:star_rail_express:5.0.0`（主 JAR，非 `:dev`）与 `com.habitrain.core:habitrain_core:2.1.2`（`mavenLocal()` 优先，回退 Appletrain GitHub Packages）；
  - `prelaunchLateCompileOnly` 通过 `resolveVendorJar` 从顶层 `shared-libs/` 解析 `automodpack-mc1.21.1-fabric-4.0.6.jar`。

```bash
cd mods/habitrain-lottery

# 完整构建 + 149 项单测 + verifyIndependentSkins + nestedJars + 归集 dist/ + 发 Maven Local
./gradlew build publishToMavenLocal --no-daemon

# 需要拉取新远程依赖时显式联网
./gradlew build publishToMavenLocal -Ponline --no-daemon

# 单独验证独立皮肤边界
./gradlew verifyIndependentSkins --no-daemon
```

---

## 2. `settings.gradle` 离线缓存与锁规则

- **自动离线检测**：若本地 `~/.gradle/caches/fabric-loom` 或 `.gradle/loom-cache` 已包含 `mojang_versions_manifest.json` 与 `1.21.1/mojang_minecraft_info.json`，自动切换为 Gradle 离线模式（需联网时传 `-Ponline`）。
- **只清死亡 `.pid`**：启动时仅回收已确认进程死亡的 `.pid` 标记文件；**严禁**删除 `.lock` 0 字节文件锁。

---

## 3. 并发安全测试暂存与 Maven 字节码目标测试（149 个测试类）

- **按 PID 隔离的暂存机制**：`stageTestRuntime` 在 `~/.gradle/habitrain-lottery-test-runtime/<sha256-12>/run-<pid>-<uuid8>/` 为每次测试分配独立 ASCII 目录（隔离 `tmp`/`binary-results`/`junit-xml`/`html-report` 并自动回收死亡 PID 目录），包含 `test`、`main`、`prelaunch`、`prelaunchLate` 与依赖；`cleanupStagedTestRuntime` 在文件锁 `publish-reports.lock` 下将报告回拷至 `build/test-results/test` 与 `build/reports/tests/test`。
- **Maven 上游 JAR 注入**：`test` 任务在 `doFirst` 通过 detached configuration 解析并传递 `-Dhabitrain.test.sreJar` 与 `-Dhabitrain.test.coreJar`，供 `AccountCoinRewardMixinsTargetTest` 与 `MatchDetailRecordMixinsTargetTest` 校验真实上游字节码。
- **核心测试覆盖**：`MixinPackagePurityTest`、`AccountCoinRewardMixinsTargetTest`、`MatchDetailRecordMixinsTargetTest`、`AtomicJsonFiles*Test`、`DailyShopCrashAtomicityTest`、`Crate*Recovery*Test`、`MailClaimTransactionTest`、`RewardDeliveryMatchGateAndMailSyncTest`、`CardActivationJournalTest`、`ServerMatchGateFailClosedTest`、`HabiSkinApiTest`、`IndependentSkinTest`、`PublicApiContractAndImmutabilityTest`、`ExternalApiLifecycleTest`、`Prelaunch`/`RestartHelper`/`ModpackFileAudit` 测试族。
- **独立客户端冒烟脚本（不进发布 JAR）**：`tools/{back,card-text,crate,daily,quality,warehouse}-smoke.gradle`。

---

## 4. 打包、归集与 CI

- `remapJar` 自动通过 `nestedJars.from(prelaunchJar, prelaunchLateJar)` 嵌入两个 prelaunch 子模组 JAR。
- `copyReleaseJar`（挂载 `assemble`）复制主产物到 `-PappletrainDistDir` → `../../dist`（若存在）→ `build/release`。
- CI（`.github/workflows/ci.yml`）：下载 `vendor-libs-v1`、`./gradlew build --no-daemon -Ponline`，`push` 至 `main` 时发布到 GitHub Packages。
