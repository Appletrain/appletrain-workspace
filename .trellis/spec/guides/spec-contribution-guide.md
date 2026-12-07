# Spec Contribution Guide（6 人团队规范维护约定）

> 目标：让 `.trellis/spec/` 长期保持**高信噪比、低冲突、零个人环境污染**，成为 6 人协作、人工查阅与各类 AI Agent 共同信赖的事实源。

---

## 1. 什么该写进 `.trellis/spec/`？什么不该写？

### 应该写（高复利知识）
- 跨模组依赖契约、公开 API 版本/能力键、Maven 与 `:dev` classifier 消费规则；
- 已验证的架构红线（服务端/客户端类隔离、Mixin 包纯净、单机同 JVM 隔离、`RoleData`/`SparseRoleSlotKey` 读写边界、两阶段账本范式等）；
- 踩过一次就不想让队友再踩的坑（附带根因与 Wrong vs Correct）；
- 模组入口点、核心守卫测试与验收命令、已删除功能的明确清单（防止 AI 反复搜索已删代码）。

### 不要写（噪音与冲突源）
- **任何个人绝对路径**（如 `/home/<user>/...`、`C:\Users\<user>\...`、`..\TestServer\`）；
- 临时任务清单、个人调试笔记、会话流水账（放入各自本地被 gitignore 的 `.trellis/tasks/` 或 `.trellis/workspace/`）；
- 随每次小提交频繁抖动的精确代码行号或琐碎实现细节；
- 未经源码验证的猜测（若必须记录待确认项，显式标注「待核实」）。

---

## 2. 避免 6 人合并冲突的分层目录约定

1. **按模组 + 架构层拆独立目录**：
   - 每个活跃模组独占 `.trellis/spec/<mod-id>/` 目录（目录名必须精确等于 `workspace.manifest.json` 中的 `id`）；
   - 目录下按职责拆分架构层子目录（如 `api/`、`common/`、`client/`、`prelaunch/`），每层放置 `index.md` 与主题文档；
   - 负责人平时只维护自己负责模组的目录，天然避免多人合并冲突，同时让本地 Trellis `get_context.py --mode packages` 自动发现每一层的 `index.md`。
2. **公共指南只追加高信号条目**：修改 `.trellis/spec/guides/*.md` 时保持精炼，每次提交聚焦单一主题。
3. **新增激活占位模组时的 4 步清单**：
   1. 将 `workspace.manifest.json` 中对应条目的 `status` 改为 `active`；
   2. 新建 `.trellis/spec/<mod-id>/common/index.md`（按需增加 `api/`、`client/` 子目录与主题文档）；
   3. 在 `.trellis/spec/index.md` 与顶层 `AGENTS.md` 中将该模组移入活跃索引表；
   4. 若本地启用了 Trellis 运行时，同步在本地 `.trellis/config.yaml` 的 `packages:` 中补登该条目（`git: true`）。
4. **子仓库内部文档与顶层 `.trellis/spec/` 的分工**：
   - 顶层 `.trellis/spec/`：存放**跨仓库契约、公共红线、工作区级索引与各模组核心分层规范**；
   - 子仓库内部文档（`mods/<id>/README.md`、`docs/`、`AGENTS.md`、`CLAUDE.md`）：归属各子仓库独立维护（多人协作时勿无故跨仓批量修改他人子仓库文档）；
   - 两处若对同一规则出现描述冲突，一律以**最新源码**为准，并优先同步修正顶层 `.trellis/spec/`。
