# Prelaunch Updater & Auto-Restart (`habitrain-lottery`)

> 源码与文档依据：`mods/habitrain-lottery/build.gradle`、`src/prelaunch/`（10 类）、`src/prelaunchLate/`（10 类）、`README.md`。

---

## 1. 字典序语言适配器夹逼架构

Fabric Loader 按 **mod ID 字典序**构造语言适配器，AutoModpack 在自身语言适配器阶段完成 preload。本模组通过两个嵌套子模组将其夹在中间（均声明 `environment: "client"`）：

1. **`src/prelaunch`（mod ID：`a_habitrain_prelaunch`，字典序早于 `automodpack`）**：
   - `PrelaunchLanguageAdapter`（`languageAdapters`）+ `PrelaunchRestore`（`preLaunch` 兜底恢复）。
   - 职责：校验客户端环境、`automodpack` 4.0.* 与 `habitrain_prelaunch_late` 已加载、非 headless / 非 macOS `-XstartOnFirstThread`、存在 `servers.dat` 或已装整合包；写入恢复标记并临时关闭本次 AutoModpack 自动更新（`updateSelectedModpackOnLaunch = false`），设置系统属性 `habitrain.prelaunch.active=true`。
   - 编译依赖：仅 `fabric-loader` 与 `gson`，**零 Minecraft / AutoModpack 类依赖**。
2. **`src/prelaunchLate`（mod ID：`habitrain_prelaunch_late`，字典序晚于 `automodpack`）**：
   - `LateLanguageAdapter` → `PrelaunchUpdater.run()`。
   - 职责：立即恢复 AutoModpack 磁盘与内存标志、检查 5 分钟冷却、弹出 Swing 选择/进度窗（`PickerDialog` / `ProgressWindow`）、执行 SRV 解析（`SrvResolver`）与登录握手（`McLoginClient`），调用 `PrelaunchModpackUpdater` 与 `ModpackFileAudit` 完成整合包更新与审计。
   - 编译依赖：`prelaunch.output`、`fabric-loader`、`gson` 与 `resolveVendorJar("automodpack-mc1.21.1-fabric-4.0.6.jar")`（`prelaunchLateCompileOnly`，运行期未装 AutoModpack 时安全跳过）。

### 强约束

- **绝不在两个 prelaunch 源码集导入 `net.minecraft.*`、`net.fabricmc.fabric.*` 或主模组业务类**：此阶段 Minecraft 类尚未重映射或加载，引用会直接导致启动崩溃。
- `build.gradle` 通过 `remapJar { nestedJars.from(prelaunchJar, prelaunchLateJar) }` 嵌入两个子模组 JAR。

---

## 2. 更新校验与冷却不变量

- **SHA-1 真实内容校验（`ModpackFileAudit`）**：直接核验文件内容 SHA-1，拒绝路径穿越并识别全局相同哈希模组；安装前后对比真实内容与路径。
- **无实际变化不重启**：未发生真实文件、整合包选择或游戏/加载器版本变更时直接继续进游戏。
- **5 分钟免弹窗冷却**：仅在成功安装完成时写入 `config/habitrain_prelaunch_state.json`；无需更新、取消或失败绝不刷新冷却；总开关受 `config/habitrain_prelaunch.json` 的 `enabled` 控制（默认 `autoContinueSeconds = 20`）。

---

## 3. 自动重启与凭证安全规则

- **允许自动重启条件**：仅当为标准 Fabric `KnotClient` 入口、未附加调试器且未发生 Minecraft/Fabric Loader 版本变更时启用；其余情况一律回退为提示玩家手动重启后正常退出。
- **凭证安全**：提取纯 JDK 独立 `RestartHelper` 至 `config/habitrain-restart-helper.jar`，PID/启动时间/重启命令一律通过**匿名管道**传递，**严禁**将含登录凭证的命令行写入磁盘脚本或明文日志；拉起新 JVM 时使用 `@argfile` 并剥离 `JAVA_TOOL_OPTIONS` / `JDK_JAVA_OPTIONS` / `_JAVA_OPTIONS`。
- **进程监督上限**：最多等待旧进程退出 90 秒（同时核对 PID + `startInstant` 防 PID 复用 TOCTOU）；拉起新进程后监测前 10 秒非零退出，绝不无限循环重启；日志超过 2 MiB 自动轮换（`logs/habitrain-restart.log`、`logs/habitrain-restarted-game.log`）。
