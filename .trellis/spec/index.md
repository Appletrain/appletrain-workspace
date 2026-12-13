# Appletrain Shared Specs Index (`.trellis/spec/`)

> **定位**：本目录是 `Appletrain` 6 人团队共享的**纯 Markdown 分层规范知识库**（不依赖特定 AI 平台或本地脚本，兼容 Antigravity、Claude Code、Codex、Cursor、Gemini CLI、DeepSeek Harness 及人工协作）。
> **事实优先级**：当前源码与 [workspace.manifest.json](../../workspace.manifest.json) > 本规范库 > 子仓库历史文档；若发现过时，按 [Spec Contribution Guide](./guides/spec-contribution-guide.md) 顺手更新。

---

## 1. 按需阅读路由（Staged Reading）

开发前**不要整目录全读**，只按本次任务涉及的模组与分层读取对应入口：

### 公共指南（`guides/`）

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [guides/index.md](./guides/index.md) | 跨模组指南总览、跨层触发器、Pre-Dev 与 Quality Check 清单 | 每次跨仓库或复杂任务前 |
| [guides/workspace-rules.md](./guides/workspace-rules.md) | ASCII 路径铁律、`sync`/`build-all`、Maven 本地发布、`shared-libs/`、`dist/`、Java 进程清理、Git 红线 | 涉及构建、同步、依赖或首次接入工作区 |
| [guides/cross-mod-boundaries.md](./guides/cross-mod-boundaries.md) | L1→L4 15 模组拓扑、Maven 坐标与 `:dev` classifier、公开 API 边界、单机双端同 JVM 隔离 | 修改公开 API、升级依赖版本、跨模组联调或引入新模组 |
| [guides/fabric-1.21.1-pitfalls.md](./guides/fabric-1.21.1-pitfalls.md) | 团队高频踩坑库（`@Environment` lambda 泄漏、Mixin 红线、`RoleData`/`SparseRoleSlotKey` vs CCA、`OnShopRegister`、HUD 避让、跨平台坑点） | 写 Mixin、跨端代码、网络包、角色或跨平台脚本前 |
| [guides/code-reuse-thinking-guide.md](./guides/code-reuse-thinking-guide.md) | 多模组/Java/Fabric 场景下的代码复用与单一真相源思考清单 | 新增工具类、常量表、校验器或重复模式出现前 |
| [guides/cross-layer-thinking-guide.md](./guides/cross-layer-thinking-guide.md) | L1→L4 跨模组、服务端↔线缆↔客户端↔JSON 持久化↔Mixin 跨层边界思考清单 | 改动跨越多个模组、双端协议或持久化边界前 |
| [guides/spec-contribution-guide.md](./guides/spec-contribution-guide.md) | 6 人团队如何维护分层 `.trellis/spec/`（防冲突、零个人路径、激活占位模组流程） | 需要补充/修改规范或激活新模组时 |

### 活跃模组分层规范（与 [workspace.manifest.json](../../workspace.manifest.json) `status: "active"` 一一对应）

每个活跃模组对应一个同名目录 `.trellis/spec/<mod-id>/<layer>/index.md`（与本地 Trellis `config.yaml` `packages:` 原生自动发现对齐）：

| 层级 | 模块 ID（目录） | Maven 坐标 / 版本 | 分层规范入口 |
| :---: | --- | --- | --- |
| **L1** | `star-rail-express`（`mods/star-rail-express`） | `org.agmas:star_rail_express:5.0.0`（含 `:dev`） | [api](./star-rail-express/api/index.md) · [common](./star-rail-express/common/index.md) · [client](./star-rail-express/client/index.md) |
| **L2** | `habitrain-core`（`mods/habitrain-core`） | `com.habitrain.core:habitrain_core:2.1.2`（API `2.5` / Role `2.0`） | [api](./habitrain-core/api/index.md) · [common](./habitrain-core/common/index.md) · [client](./habitrain-core/client/index.md) |
| **L3** | `habitrain-lottery`（`mods/habitrain-lottery`） | `com.habitrain.lottery:habitrain_lottery:1.2.1` | [common](./habitrain-lottery/common/index.md) · [client](./habitrain-lottery/client/index.md) · [prelaunch](./habitrain-lottery/prelaunch/index.md) |
| **L3** | `habi-role-port`（`mods/habi-role-port`） | `com.habi.roleport:habi_role_port:1.1.0`（12 移植角色 + 契约单测） | [common](./habi-role-port/common/index.md) |
| **L4** | `habitrain-skins`（`mods/habitrain-skins`） | `com.mike.habitrainskins:habitrain_skins:1.1.0` | [common](./habitrain-skins/common/index.md) · [client](./habitrain-skins/client/index.md) |
| **L4** | `paths-role`（`mods/paths-role`） | `org.agmas:pathsrole:1.1.0`（成品 `Paths-Role-1.1.0.jar`） | [common](./paths-role/common/index.md) · [client](./paths-role/client/index.md) |
| **L4** | `qihai`（`mods/qihai`） | `io.qihai:qihai:2.3`（成品 `qihai3.4.1.jar`，`GPL-3.0-only`；11 角色） | [common](./qihai/common/index.md) · [client](./qihai/client/index.md) |
| **L4** | `xiaoyu`（`mods/xiaoyu`） | `Appletrain/xiaoyu-addon` · `1.1.0`（LGPL-3.0；8 角色） | [common](./xiaoyu/common/index.md) · [client](./xiaoyu/client/index.md) |

### 已激活但待补充 `.trellis/spec/` 的模组

以下 7 个模组在 `workspace.manifest.json` 中已激活（`status: "active"`），尚待负责人新建 `.trellis/spec/<id>/<layer>/index.md` 并移入上表：

- **L3**：`train-double-kghua`（`build: false`，待迁移 Scheme A）
- **L4**：`pifu-mod`、`vanilla-override`、`tulpa-addon`、`fengliang`（`1.1.0`，已纳入 `build-all`）、`cheese-role-pack`（`build: false`，待迁移 Scheme A）、`bing`（`build: false`，待迁移 Scheme A）

---

## 2. 关于本地 Trellis 运行时（个人可选，Git 隔离）

顶层仓库采用 **“共享纯规范层、个人运行时隔离”** 模式：
- Git **只跟踪** `.trellis/spec/**`；
- `.trellis/` 下的其余文件（`tasks/`、`workspace/`、`scripts/`、`agents/`、`config.yaml`、`workflow.md`、`.runtime/`、`.developer`）以及个人 AI 平台目录（`.agent/`、`.agents/`、`.claude/`、`.codex/`、`.cursor/`、`.dsh/`、`.gemini/`、`.kiro/`、`.opencode/`、`.trae/`、`.windsurf/`）均已被顶层 [.gitignore](../../.gitignore) 忽略；
- 个人在本地启用 `trellis init` 时，务必在 `.trellis/config.yaml` 中设置 `session_auto_commit: false` 并按 `workspace.manifest.json` 活跃 ID 配置 `packages:`（`git: true`），执行 `python3 .trellis/scripts/get_context.py --mode packages` 即可自动发现全部模组分层索引，且不会干扰顶层 `./sync.sh` / `.\sync.ps1` 快进同步。
