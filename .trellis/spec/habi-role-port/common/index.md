# `habi-role-port` — Common / Server Layer Index

> **模块**：`habi-role-port`（Mod ID：`habi_role_port`）· 层级 **L3** · 目录 `mods/habi-role-port` · 版本 `1.1.0` · Maven `com.habi.roleport:habi_role_port:1.1.0` · 许可证 `GPL-3.0-only`
> **仓库**：`Appletrain/habi-role-port`（分支 `main`）
> **依赖**：强依赖 `starrailexpress >= 5.1.0`（Maven `:api` 与 `:legacy-api`）、`habitrain_core >= 2.2.0`、`cardinal-components >= 6.1.3`、`wathe`、`ratatouille`；可选 `voicechat`

---

## 模块概览

- **职责**：将旧版哈比列车完全自制角色与词条移植到 StarRailExpress 5.1.0 的独立扩展包（12 个自定义角色 + 词条；修改原版角色留给上游 / `vanilla-override`）。
- **入口点**：
  - `main`: `com.habi.roleport.HabiRolePort`（注册音效、网络包、`PortModifiers`，并在 `SERVER_STARTING` 兜底调用 `ForeignRoleCleanup.stripFromRegistry()`）
  - `client`: `com.habi.roleport.HabiRolePortClient`
  - `voicechat`: `com.habi.roleport.voice.HabiRolePortVoicePlugin`
  - 角色扩展入口 habitrain:role_extensions 由 PortRoles 提交 12 个角色及状态声明。提交后安装 PortRoleRules 和配对关系。12 个玩家状态由 SRE 的 SparseRoleSlotKey 托管，月决的 ROUND 状态和只读视图使用 Core RoleStateApi。
- **构建与验证**：
  ```bash
  cd mods/habi-role-port
  ./gradlew build publishToMavenLocal --no-daemon
  ```
  - `check` 自动执行 `validateResources`（校验 `LICENSE`、无 BOM、`zh_cn`/`en_us` 键与占位符完全一致、`habi_role_port.mixins.json` `defaultRequire == 1`、声明的 Mixin 文件存在）以及 6 组 JUnit 5 测试。
  - `assemble` / `build` 自动归集 `dist/habi_role_port-1.1.0.jar`。

---

脑震荡倒地和复起由 PortModifiers 管理。ConcussionMoveBan 只清理由本次倒地施加且未加强或刷新的效果。config/habi-role-port.properties 可设置 modifierRevealDelayTicks（1 到 59，默认 1），控制起义军反杀通知及反杀时机，复活仍在第 60 tick。联动更新 vanilla-override，避免加载旧词条补丁。

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Role Contracts, Mixins & Guard Tests](./role-contracts.md) | AI 移植/修改红线、12 角色机制与数值契约表（重点锁定黑警常驻消音器/禁手铐、饕餮消化 +60s）、Mixin 红线（禁 `@Redirect(ordinal=...)`）与 5 套守卫测试 | **改动任何移植角色逻辑、商店价格、翻译键或 Mixin 前必读** |
