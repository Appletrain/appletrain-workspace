# Build, Publish & Testing (`star-rail-express`)

> 源码依据：`mods/star-rail-express/build.gradle`、`settings.gradle`、`gradle.properties`、`.github/workflows/build.yml`、`src/test/java/`。

---

## 1. 工具链、依赖与 `shared-libs/` 解析

- **坐标与版本**：`org.agmas:star_rail_express:5.0.0`（`rootProject.name = 'star_rail_express'`）。
- **工具链**：Fabric Loom `1.17.13`、Java `21`、Minecraft `1.21.1`（Official Mojang Mappings）、Fabric Loader `0.19.3`、Fabric API `0.116.13+1.21.1`、`org.gradle.jvmargs=-Xmx4G`、`configuration-cache=false`、`caching=true`、`parallel=true`。
- **内嵌 JiJ（`include`）**：`mixinsquared-fabric:0.3.7-beta.1`、`tinypinyin:2.0.3`。
- **第三方外部 JAR（`resolveVendorJar`）**：按 `-PappletrainSharedLibs` → `$APPLETRAIN_SHARED_LIBS` → `libs/` → `../../shared-libs/` 解析 5 个 JAR：`ratatouille-1.4.3-1.21.1.jar`、`wathe-1.3.2.jar`、`sre-lib-1.0.3.jar`、`fabric-carpet-1.21-1.4.147+v240613.jar`、`exposure-fabric-1.21.1-1.9.11.jar`。
- **注意**：`gradle.properties` 中遗留的 `midnightlib_version`、`yacl_version`、`janksonVersion`、`ratatouille_version` 均未被 `build.gradle` 引用（Ratatouille 文件名在 `build.gradle` 中显式指定）。

---

## 2. 构建、双成品发布与 CI

```bash
cd mods/star-rail-express
./gradlew build publishToMavenLocal --no-daemon
```

- **Maven 双制品发布（`mavenJava`）**：
  - 同时发布重映射成品 JAR + `sourcesJar` **以及**未重映射的 named `:dev` classifier JAR（`artifact(tasks.named("jar")) { classifier = "dev" }`）。
  - 凡修改 L1 代码且需本地联调 L2–L4，**必须**执行 `publishToMavenLocal`，确保 `habitrain-core`、`habitrain-skins`、`paths-role` 消费的 `:dev` 与 `habitrain-lottery` 消费的主 JAR 同步更新。
- **成品归集与校验和**：
  - `copyDistJar`（挂载 `assemble`）：复制 `remapJar` 到 `-PappletrainDistDir` → `../../dist`（若存在）→ `build/release`。
  - `generateSha256`（`build.finalizedBy`）：输出 `<jar>.sha256` 并滚动维护最近 20 条哈希至 `hashes/hash-list.txt`（上限 `max-hashes-caches=20`）。
- **CI（`.github/workflows/build.yml`）**：JDK 21 Temurin，从 `Appletrain/appletrain-workspace` 下载 `vendor-libs-v1` 到 `libs/`，运行 `./gradlew build --no-daemon -Ponline`，`push` 至 `main` 时发布到 `Appletrain/star-rail-express` GitHub Packages。

---

## 3. 9 个单测与字节码回归套件（`src/test/java`，JUnit 5）

| 测试类 | 守卫范围 |
| --- | --- |
| `Overhaul500VerificationTest` | 5.0.0 架构不变量：单次令牌、限流、`SparseRoleSlotKey` 注册、无损画板、`ShopPriceTable` 确定性 SHA-256、已删 MySQL/旧冗余类缺席确认 |
| `SREDlcCodeReviewRegressionTest` | JSON 无 BOM 校验、`fabric.mod.json` 与 Mixin 双端隔离、ASM 专用服无客户端描述符检查、C2S 解码边界、`modPacketVersion == "5.0.0"` |
| `RoleAuditFixesRegressionTest` | 语言文件 BOM/占位符、Voodoo 同步、已删 CCA 缺席、稀疏槽位预加载、公告文本查表 |
| `RoleReviewWaveFixesRegressionTest` | `SRERole` 占位/杀手缓存、`RoleSkill.unregister` 清理、血迹距离、专用服/日志字节码与强杀 Mixin 一致性 |
| `CollisionPerformanceOptimizationTest` | ASM 校验热点碰撞/规则类零 `Stream#anyMatch`、尸体不推动、`TrackedRuleList` 缓存与空间 AABB 等价性 |
| `CreativeGunShootingRegressionTest` | 创造模式开枪防护字节码回归 |
| `org/agmas/noellesroles/events/OnRoleSkillUseCompatTest` | 4.x `org.agmas.noellesroles.events.OnRoleSkillUse` 接口二进制签名与 5.0 事件转发 |
| `org/agmas/noellesroles/client/ClientDisguiseSkinSyncTest` | 伪装皮肤优先级（`role/psycho > jeb > insane/split/morphling`） |
| `org/agmas/noellesroles/game/roles/innocence/singer/SingerMusicTest` | 歌手音乐包编解码与距离衰减 |
