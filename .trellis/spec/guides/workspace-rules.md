# Workspace Rules（工作区硬性约定）

> 事实源：顶层 [AGENTS.md](../../../AGENTS.md)、[README.md](../../../README.md)、[workspace.manifest.json](../../../workspace.manifest.json)、[sync.sh](../../../sync.sh) / [sync.ps1](../../../sync.ps1) 与 [build-all.sh](../../../build-all.sh) / [build-all.ps1](../../../build-all.ps1)。

---

## 1. 目录与编码铁律

- **纯 ASCII 路径**：工作区内的所有新目录名、文件名、脚本路径必须严格使用 ASCII 字符（禁止空格、中文或其他非 ASCII 字符），防止 Gradle / Fabric Loom、Java `.properties` 及 Windows PowerShell / cmd 编码异常。
- **禁止在共享文档中写死本机绝对路径**：如 `/home/<user>/...`、`C:\Users\<user>\...`、`..\TestServer\`；一律使用工作区相对路径（例如 `mods/habitrain-core`、`shared-libs/`、`dist/`）。
- **脚本跨平台规范**：
  - `.bat` / `.cmd` 脚本中不要写中文（Windows `cmd` 按系统代码页解析 UTF-8 会乱码）。
  - 顶层同步与构建脚本保持 `.sh` 与 `.ps1` 成对维护，统一 UTF-8 无 BOM。

---

## 2. 公共技术栈基线

| 项目 | 基线 | 说明 |
| --- | --- | --- |
| Minecraft | `1.21.1` | Official Mojang Mappings（`loom.officialMojangMappings()`） |
| Java | `21` | `options.release = 21` |
| Fabric Loom | `1.17.13` | 全部 19 个活跃模组统一（含 `star-rail-express`） |
| Fabric Loader | `0.18.2+` | L1 `star-rail-express` 为 `0.19.3`，各仓按自身 gradle.properties 选择兼容版本 |
| Fabric API | `0.116.13+1.21.1` | 全部 19 个活跃模组统一 |

---

## 3. 同步、依赖与构建流程

### 3.1 同步工作区

```bash
# Linux / macOS
./sync.sh [--configure-maven] [--ssh] [--skip-vendor]

# Windows PowerShell
.\sync.ps1 [-ConfigureMaven] [-UseSsh] [-SkipVendor]
```

- 顶层仓库与子仓库均采用**脏工作树保护**：本地有未提交改动时，`sync` 会跳过该仓库的 `git pull --ff-only`。
- 外部第三方 JAR（`wathe`、`voicechat`、`TACZ`、`sodium`、`sre-lib`、`automodpack`、`exposure`、`fabric-carpet`、`ratatouille`、`architectury`、`ForgeConfigAPIPort`、`lambdynamiclights-api`）统一存放在顶层 `shared-libs/`（由 GitHub Release `vendor-libs-v1` 分发），**不再**在各子仓库 `libs/` 中重复提交。
- `paths-role` 通过 Maven 获取 `com.habi.roleport:habi_role_port:1.1.0`、`com.kghua.doubletrain:western_cowboy:3.5.2`。两个构建入口都以 `depends_on` 排序，L1–L3 发布后只清理直接下游的对应 Loom 映射缓存。
- 全量构建需要 Python 3.9+，非 Windows 环境还需 `pwsh` 执行 pifu 校验。`sync` 会从 Gradle 缓存或上游 Maven 补齐 GeckoLib 4.9.2 并校验 SHA-256。
- 如不想本地编译 L1–L3，可通过 `--configure-maven` / `-ConfigureMaven` 或在 `~/.gradle/gradle.properties` 配置 `gpr.user` 与 `gpr.key`（含 `read:packages` 权限的 GitHub PAT），直接从 `Appletrain` GitHub Packages 拉取上游包。

### 3.2 本地构建与发布

```bash
# 全量按拓扑顺序构建并发布到 Maven Local（L1 -> L2 -> L3 -> L4）
./build-all.sh          # Linux / macOS
.\build-all.ps1         # Windows PowerShell

# 单个模组构建（务必使用仓库自带 wrapper 且加 --no-daemon）
cd mods/<mod-id>
./gradlew build --no-daemon
# 若为 L1-L3 上游且需供下游本地联调：
./gradlew build publishToMavenLocal --no-daemon
```

- **离线/联网开关**：`habitrain-core` 与 `habitrain-lottery` 的 `settings.gradle` 在检测到完整本地 Loom 缓存时默认开启离线模式，需拉取新远程依赖时传 `-Ponline`；`habitrain-skins` 需离线时显式加 `--offline`。
- **Windows 补充**：在 Windows 上遇到文件系统监听偶发报错时，附加 `--no-watch-fs`（例如 `.\gradlew.bat build --no-daemon --no-watch-fs`）。
- **成品归集**：19 个活跃模组在 `assemble` / `build` 时均会自动将发布主 JAR 复制到顶层 `dist/`（可通过 `-PappletrainDistDir=<dir>` 覆盖，独立构建时回退到模块内 `build/release/`）。
- **失败如实报告**：构建或测试失败时直接保留并报告失败退出码与日志，不得用后续命令掩盖原始失败。

---

### 3.3 正式候选

锁定提交后隔离检出重建。预设、双端清单、审计差异及预生产回退流程见[候选锁定、验证和回退](./release-candidates.md)。

## 4. Java / Gradle 进程清理

1. 始终使用 `--no-daemon`，并在命令结束后确认本次启动的 Gradle / Java 子进程已自然退出。
2. 禁止盲目删除 `~/.gradle/caches/fabric-loom` 下的 0 字节 `.lock` 文件锁；如需清理残留状态，只清理确认进程已死亡的 `.pid` 标记。
3. 如排查到残留 Gradle Daemon，先在对应模块目录执行 `./gradlew --status` 核实，确认无其他正在进行的构建任务后再执行 `./gradlew --stop`。
4. 如需终止孤立进程，必须根据命令行与父子 PID 确认归属后按具体 PID 终止；**严禁**使用 `pkill java`、`killall java`、`taskkill /IM java.exe` 批量误杀 IDE、Minecraft 客户端或测试服务端。

---

## 5. Git 与多仓库协作红线

- **元仓库 vs 子仓库边界**：
  - 顶层 `Appletrain` 仓库只跟踪工作区清单、同步/构建脚本、顶层说明文档与 `.trellis/spec/**`；
  - `mods/*` 为独立 Git 仓库（已被顶层 `.gitignore` 忽略），业务代码改动必须在各自 `mods/<id>` 仓库内提交；未经要求不要跨越无关子仓库做清理或改动。
  - 注意：`mods/paths-role`（`Appletrain/Paths-Role-Addon`）执行单分支 `main` 约定，不创建/推送功能分支。
- **本地 Trellis 运行时隔离**：`.trellis/*`（除 `.trellis/spec/**`）与各 AI 平台目录（`.agent/`、`.agents/`、`.claude/`、`.codex/`、`.cursor/`、`.dsh/`、`.gemini/` 等）均已被顶层 `.gitignore` 忽略；本地使用 Trellis 时须保持 `session_auto_commit: false`。
- **严禁提交的产物与敏感信息**：`libs/*.jar`、`shared-libs/*.jar`、`dist/*.jar`、`build/`、`.gradle/`、`run/`、`logs/`、任何服务器凭据、SFTP 密钥、GitHub PAT、私钥或个人本机路径配置。
- **禁止破坏性 Git 操作**：严禁未经确认执行 `git reset --hard`、`git clean -fd` 或覆盖无关未提交改动；单文件恢复优先用 `git restore <file>` 或 `git show HEAD:<path>`。
- **推送门禁**：未经当前开发者明确确认，AI Agent 禁止执行 `git push`。
- **提交信息风格**：沿用 Conventional Commits（`feat(scope):`、`fix(scope):`、`chore(scope):`、`docs(scope):`、`test(scope):`）。
