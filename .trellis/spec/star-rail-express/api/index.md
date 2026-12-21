# `star-rail-express` — API & Extension Contracts Index

> **模块**：`star-rail-express`（Mod ID：`starrailexpress`，短 ID `sre`）· 目录 `mods/star-rail-express` · 版本 `5.1.0` · Maven `org.agmas:star_rail_express:5.1.0`（含 `:api`、`:role-api` 和 `:dev` classifier）· 许可证 `GPL-3.0-only`
> **适用范围**：在 L1 本体内或 L2–L4 下游模组中注册/扩展 `SRERole`、`RoleData` / `SparseRoleSlotKey`、`RoleSkill` / `RolePassive`、`SREModifier`、商店、击杀管线事件或兼容旧 4.x 桥接时阅读。

---

## 5.1.0 契约包

`src/api/java/io/wifi/starrailexpress/contract` 提供战斗与击杀、经济与任务、角色与目标验证、生命周期与回放、客户端展示等事件和服务接口。编译时可用 `modCompileOnly("org.agmas:star_rail_express:5.1.0:api")`。需要原生角色继承、组件键和事件类型时，追加 `modCompileOnly("org.agmas:star_rail_express:5.1.0:role-api") { transitive = false }`。该包由 `src/roleApi/*.api` 独立编译，`verifyRoleApi` 将重映射结果和游戏包逐成员比对。格式见 `mods/star-rail-express/src/roleApi/README.md`。

- 存活判定使用 `PlayerParticipation.isActive`，由 SRE 安装含休息和分裂人格的判定。时间转换使用 `RoundTime.ticks`。帽子、蓄力和镜头偏好由 `ClientCosmetics.current()` 实时读取。两个皮肤仓不依赖角色声明包。
- 原生角色仓用 `RoleRuntime` 查询当前服务端、回放和大厅状态，用 `RoleClient` 查询当前客户端世界、角色和本能。禁止长期持有世界和服务端，禁止向下游暴露初始化器和缓存表。

- 增减金币用 `award(delta, category)`，指定绝对余额用 `replaceBalance(amount, category)`，开局用 `initializeBalance(amount)`。需要对手方或来源 ID 时直接调用 `mutateBalance`。账本只记实际提交的差额。旧 `setBalance(int)`、`addToBalance(int)` 与 `classify` 仅为已发布二进制保留。
- 客户端选人按钮实现 `contract.client.PlayerSeat`，按需提供玩家资料、UUID、实体、标签或图标。服务端和公共入口不得加载这些客户端类型。
- 战斗守卫在结算前返回否决，命中统计与回放订阅结算后事件。角色目标先过 `RoleCatalogBridgeSpi`，客户端判断只用于显示。
- 新槽位读操作使用 `SafeSparseRoleSlotKey.peek` 或 `getOrDefault`，写操作限服务端主线程。现有 `SparseRoleSlotKey` 新增 `peek(Player)`。

SafeSparseRoleSlotKey.forRegistered 仅用于已注册的玩家绑定槽位，没有通用默认实例。查询用 peek，服务器写入用 getOrCreate。PlayerRuleEvents 提供拾取、目标与体力倍率回调。QuestEvents.TASK_FULFILLED 在服务端确认任务完成时触发。GameLifecycleEvents.ALLOW_STOP 在提交自定义胜利信息前检查，直接停局时胜者 ID 为空。MatchCheckpointApi 与 MatchCheckpointEvents（`contract.match`）提供统一的时刻/技能时间回溯检查点，默认覆盖地面 `ItemEntity`（全 NBT 保真 + 剥离 UUID 防冲突）、容器、光标/2×2 合成格与 `ExtraSlotComponent`，并在 L2 `MatchEventBridge` 自动桥接至 `MatchRollbackEvents`。

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Role, Modifier, Skill & Compat Contracts](./role-modifier-and-compat-contracts.md) | 角色类继承树与 `TMMRoles`、`RoleData`/`SimpleRoleData`（真实包名 `api.impl`）与 `SparseRoleSlotKey` 读写陷阱、`RoleSkill`/`RolePassive` 与 4.x `OnRoleSkillUse` 兼容桥、伪装身份查询、复活语音复位、旧生成配置迁移、HarpyModLoader 词条、击杀 6 步管线、商店 `OnShopRegister.EVENT` 与价格哈希同步、核心事件总表 | 新增角色/技能/词条/商店或修改 L1 公开契约前必读 |

---

## 核心红线速览

1. **优先 `RoleData` / `SparseRoleSlotKey`，禁止滥增独立 CCA**：新单职业状态绑定 `role.setRoleData(MyRoleData::new)`（`SimpleRoleData` 在 **`io.wifi.starrailexpress.api.impl.SimpleRoleData`**，非 `api.data`）；只读查询 `SparseRoleSlotKey` 必须用 `peek` / `getNullable` / `maybePeek`，禁止调用会隐式分配槽位的 `get` / `maybeGet`。
2. **自定义角色商店必须抗 `customEntries.clear()`**：`RoleShopHandler#shopRegister()` 在 `onInitialize` 与 `SERVER_STARTED` 均会执行；下游须覆写 `SRERole#getShopEntries()` 或订阅 `io.wifi.starrailexpress.event.OnShopRegister.EVENT`。
3. **保护 L2–L4 兼容桥接**：修改或移除公开签名（含团队版保留的 `org.agmas.noellesroles.events.OnRoleSkillUse`）前，必须全工作区检索下游调用并执行 `publishToMavenLocal` 联调验证。
