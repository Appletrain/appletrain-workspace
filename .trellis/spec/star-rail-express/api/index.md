# `star-rail-express` — API & Extension Contracts Index

> **模块**：`star-rail-express`（Mod ID：`starrailexpress`，短 ID `sre`）· 目录 `mods/star-rail-express` · 版本 `5.0.0` · Maven `org.agmas:star_rail_express:5.0.0`（含 `:dev` classifier）· 许可证 `GPL-3.0-only`
> **适用范围**：在 L1 本体内或 L2–L4 下游模组中注册/扩展 `SRERole`、`RoleData` / `SparseRoleSlotKey`、`RoleSkill` / `RolePassive`、`SREModifier`、商店、击杀管线事件或兼容旧 4.x 桥接时阅读。

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Role, Modifier, Skill & Compat Contracts](./role-modifier-and-compat-contracts.md) | 角色类继承树与 `TMMRoles`、`RoleData`/`SimpleRoleData`（真实包名 `api.impl`）与 `SparseRoleSlotKey` 读写陷阱、`RoleSkill`/`RolePassive` 与 4.x `OnRoleSkillUse` 兼容桥、HarpyModLoader 词条、击杀 6 步管线、商店 `OnShopRegister.EVENT` 与价格哈希同步、核心事件总表 | 新增角色/技能/词条/商店或修改 L1 公开契约前必读 |

---

## 核心红线速览

1. **优先 `RoleData` / `SparseRoleSlotKey`，禁止滥增独立 CCA**：新单职业状态绑定 `role.setRoleData(MyRoleData::new)`（`SimpleRoleData` 在 **`io.wifi.starrailexpress.api.impl.SimpleRoleData`**，非 `api.data`）；只读查询 `SparseRoleSlotKey` 必须用 `getNullable` / `maybePeek`，禁止调用会隐式分配槽位的 `get` / `maybeGet`。
2. **自定义角色商店必须抗 `customEntries.clear()`**：`RoleShopHandler#shopRegister()` 在 `onInitialize` 与 `SERVER_STARTED` 均会执行；下游须覆写 `SRERole#getShopEntries()` 或订阅 `io.wifi.starrailexpress.event.OnShopRegister.EVENT`。
3. **保护 L2–L4 兼容桥接**：修改或移除公开签名（含团队版保留的 `org.agmas.noellesroles.events.OnRoleSkillUse`）前，必须全工作区检索下游调用并执行 `publishToMavenLocal` 联调验证。
