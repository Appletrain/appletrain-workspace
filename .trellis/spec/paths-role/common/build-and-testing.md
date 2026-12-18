# Build & Testing (`paths-role`)

> 源码依据：`mods/paths-role/build.gradle`、`gradle.properties`、`settings.gradle`、`src/test/java/org/agmas/pathsrole/{PathsRoleAuditTest,SheerHeartModelAuditTest}.java`。

---

## 1. 工具链、混合依赖解析与构建命令

- **产物**为 `build/libs/Paths-Role-1.1.0.jar`，Maven 坐标为 `org.agmas:Paths-Role:1.1.0`。`.github/workflows/ci.yml` 在构建命途前按层发布 L1、L2、`habi-role-port`、`habitrain-lottery` 和 `train-double-kghua` 到本地 Maven 仓库。
- **工具链**：Java `21`（`options.release = 21`）、Minecraft `1.21.1`（Official Mojang Mappings）、Fabric Loom `1.17.13`、Fabric Loader `0.18.2`、Fabric API `0.116.13+1.21.1`、CCA `6.1.3`、GeckoLib `4.9.2`（MixinExtras 由 Loader 0.18.2 传递提供）、`org.gradle.jvmargs=-Xmx4G`。
- **内部依赖**先从 `mavenLocal()` 解析，配置凭据后可回退到 Appletrain GitHub Packages。本地联编先按层执行 `publishToMavenLocal`。
  - 编译依赖 SRE 5.1.0 的 :api 和过渡签名 :legacy-api、Core 2.2.0 的 :api。运行时加载两个主包。命途不再编译依赖 L3。
- **第三方文件**由 `resolveLocalJar` 解析 `wathe-1.3.2.jar` 和 `voicechat-fabric-1.21.1-2.6.18.jar`。优先查找 `-PappletrainSharedLibs` 指定的目录（未指定时取 `APPLETRAIN_SHARED_LIBS`），然后依次查找 `libs/` 和 `../../shared-libs/`。本地 JAR 不入库。

```bash
cd mods/paths-role

# Linux / macOS
./gradlew build --no-daemon

# Windows PowerShell（推荐附加 --no-watch-fs 避免文件监听偶发异常）
.\gradlew.bat build --no-daemon --no-watch-fs
```

- `assemble` 挂载 `copyDistJar`，将 `Paths-Role-1.1.0.jar` 复制到已有的工作区 `dist/`，否则写入 `build/release/`。可用 `-PappletrainDistDir` 覆盖。
- `stageTestRuntime`（`Sync`）将测试类与依赖暂存到 `~/.gradle/pathsrole-test-runtime-<pathHash>` 并注入 `-Dpathsrole.projectDir=<projectDir>`。

---

## 2. 13 项必过审计单测（`./gradlew test --no-daemon`）

| 测试类 | 用例数 | 校验范围 |
| --- | :---: | --- |
| `PathsRoleAuditTest` | **10** | 仗助复活的可选语音重置接口、皮肤 URL 的 SSRF 与响应大小限制、专用服公共字节码隔离（含 Lambda）、无 Mixin 声明与 Access Widener 资源、无独立 CCA 注册、中英文文案、角色分派签名、猪形态眼高与客户端回退、花花玩偶 42 次彩蛋循环及缩放动画 |
| `SheerHeartModelAuditTest` | **3** | GeckoLib 反序列化加载 `sheer_heart.geo.json`；骨骼树与方块数结构核验；贴图/客户端资源与 `SheerHeartEntityRenderer` 装配核验 |

单独验证仗助复活的语音调用可运行 `./gradlew test --tests '*PathsRoleAuditTest.josukeUsesTheOptionalVoiceResetApiWithoutReflectiveLookup' --no-daemon`。

---

## 3. 子仓库专属 Git 分支约定

- **`Appletrain/Paths-Role-Addon` 仅维护单分支 `main`**：不创建或向远端推送功能分支；需要回滚点时使用 Git tag（如 `rollback-YYYYMMDD`）或记录 commit hash。
- 禁止破坏性回滚命令（如 `git reset --hard`）；单文件恢复优先用 `git restore` 或 `git show HEAD:<path>`。
