# `paths-role` — Common / Server Layer Index

> **模块**：`paths-role`（Mod ID：`pathsrole`）· 目录 `mods/paths-role` · 版本 `1.1.0` · Maven `org.agmas:Paths-Role:1.1.0`（清单坐标 `org.agmas:pathsrole:1.1.0`）· 许可证 `GPL-3.0`
> **仓库**：`Appletrain/Paths-Role-Addon`（**仅维护单分支 `main`**，不建功能分支）
> **依赖**：强依赖 `starrailexpress >= 5.0.0`、`wathe`、`cardinal-components >= 6.1.3`、`geckolib >= 4.6.3`；软依赖 `habitrain_core >= 2.1.0`、`habi_role_port >= 1.1.0`、`western_cowboy >= 3.5.0`、`voicechat`、`skinlayers3d`

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Architecture, Roles & Mixins](./architecture-roles-and-mixins.md) | `PathsRoleMod` 装配与 `SparseRoleSlotKey` 迁移（无独立 CCA）、6 大角色与概率/机制总表、花花玩偶/玩家人偶、8 条命令、16 个网络包、SSRF 皮肤校验、3 份 Mixin 清单（24 项）与已删除功能清单 | 改角色技能、网络包、命令、Mixin 或软依赖桥接前必读 |
| [Build & Testing](./build-and-testing.md) | 混合依赖解析（`libs/` + `shared-libs/` + `mavenLocal()`）、GeckoLib `4.9.2`、`stageTestRuntime`、`copyDistJar`、12 项审计单测（`PathsRoleAuditTest` + `SheerHeartModelAuditTest`）与单分支协作约定 | 构建、加测试、改依赖或提交代码前 |
