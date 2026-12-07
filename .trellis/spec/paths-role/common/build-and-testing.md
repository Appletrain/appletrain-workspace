# Build & Testing (`paths-role`)

> 源码依据：`mods/paths-role/build.gradle`、`gradle.properties`、`settings.gradle`、`src/test/java/org/agmas/pathsrole/{PathsRoleAuditTest,SheerHeartModelAuditTest}.java`。

---

## 1. 工具链、混合依赖解析与构建命令

- **坐标与产物**：`maven_group = org.agmas`、`archives_base_name = Paths-Role`、`mod_version = 1.1.0` → 成品主 JAR 为 `build/libs/Paths-Role-1.1.0.jar`（`workspace.manifest.json` 登记坐标为 `org.agmas:pathsrole:1.1.0`；当前仓库无 `.github/workflows/` CI）。
- **工具链**：Java `21`（`options.release = 21`）、Minecraft `1.21.1`（Official Mojang Mappings）、Fabric Loom `1.17.13`、Fabric Loader `0.18.2`、Fabric API `0.116.13+1.21.1`、CCA `6.1.3`、GeckoLib `4.9.2`（MixinExtras 由 Loader 0.18.2 传递提供）、`org.gradle.jvmargs=-Xmx4G`。
- **混合依赖解析策略（`build.gradle` `resolveLocalJar` 先查 `libs/` 再回退 `../../shared-libs/`）**：
  - `star_rail_express`：若 `libs/star_rail_express-5.0.0.jar` 存在则用本地文件，否则走 `mavenLocal()` 的 `implementation("org.agmas:star_rail_express:5.0.0:dev")`；
  - `habitrain_core`：若 `libs/habitrain_core-2.1.2.jar` 存在则用本地文件，否则走 `mavenLocal()` 的 `modCompileOnly("com.habitrain.core:habitrain_core:2.1.2")`；
  - 第三方 JAR：`wathe-1.3.2.jar`、`voicechat-fabric-1.21.1-2.6.18.jar` 从顶层 `../../shared-libs/` 解析；
  - **占位 L3 依赖过渡说明**：`habi_role_port-1.1.0.jar` 与 `western_cowboy-3.5.0.jar` 目前所属仓库尚为 `placeholder`，构建时需存在于 `mods/paths-role/libs/` 或顶层 `shared-libs/`（均被 `.gitignore` 忽略，**严禁提交到 Git**）。

```bash
cd mods/paths-role

# Linux / macOS
./gradlew build --no-daemon

# Windows PowerShell（推荐附加 --no-watch-fs 避免文件监听偶发异常）
.\gradlew.bat build --no-daemon --no-watch-fs
```

- `assemble` 挂载 `copyDistJar`，当工作区顶层 `../../dist` 目录存在时自动复制 `Paths-Role-1.1.0.jar` 到 `dist/`。
- `stageTestRuntime`（`Sync`）将测试类与依赖暂存到 `~/.gradle/pathsrole-test-runtime-<pathHash>` 并注入 `-Dpathsrole.projectDir=<projectDir>`。

---

## 2. 12 项必过审计单测（`gradlew test`）

| 测试类 | 用例数 | 校验范围 |
| --- | :---: | --- |
| `PathsRoleAuditTest` | **9** | `SkinUrlValidator` SSRF 与超限拦截；**专用服字节码隔离**（扫描全部公共 `.class` 及 Lambda 合成方法零 `net/minecraft/client/*` 引用）；Mixin 配置与资源完整性（含确认 `fabric.mod.json` 无独立 CCA 块）；中英文语言文件合法与玩法对齐；`RoleMethodDispatcherMixin` 签名；`PigEntityMixin` 眼高；`PigPlayerComponent` 客户端 tick 与回退；花花玩偶 42 次彩蛋循环与膨胀挤压数学 |
| `SheerHeartModelAuditTest` | **3** | GeckoLib 反序列化加载 `sheer_heart.geo.json`；骨骼树与方块数结构核验；贴图/客户端资源与 `SheerHeartEntityRenderer` 装配核验 |

---

## 3. 子仓库专属 Git 分支约定

- **`Appletrain/Paths-Role-Addon` 仅维护单分支 `main`**：不创建或向远端推送功能分支；需要回滚点时使用 Git tag（如 `rollback-YYYYMMDD`）或记录 commit hash。
- 禁止破坏性回滚命令（如 `git reset --hard`）；单文件恢复优先用 `git restore` 或 `git show HEAD:<path>`。
