# 01. 三层混合角色注册架构规范（Loader Entrypoint + Static Registries + Pack Pipeline）

## 1. 设计背景与替代关系

在 `star-rail-express 5.1.0`（L1）与 `habitrain_core 2.2.0`（L2）的现状中，角色注册分裂为三条路径：
1. **L1 静态字段初始化**：`ModRoles.java`（132 个角色）与 `SERoles.java`（5 个角色）在 `<clinit>` 阶段调用 `TMMRoles.registerBuiltin(...)`，直接写死在 Java 类加载时序中，无来源模组元数据，不支持热重载。
2. **L3/L4 旧版子类包装**：`Bing`、`CheeseRolePack`、`Paths-Role-Addon` 仍继承 `SRERole` 并通过 `RoleDefinition.fromRole(role)` 注册，并在 `onCommitted()` 回调中补绑技能。
3. **L3/L4 v2 Builder 注册**：`fengliang`、`qihai`、`western_cowboy`、`habi-role-port`、`vanilla-override` 使用 `RoleDefinition.builder(RoleKey.of(...))`。

**v3 架构重构目标**：参照 Minecraft 1.21.1 原版 `Item` 体系（`BuiltInRegistries.ITEM` + `DataComponentMap` + `data/` 数据包 + `assets/` 资源包），将“底层特权代码能力”、“服务端角色数值/权限拼装”与“客户端 UI/音效/本地化表现”彻底解耦为三层。

---

## 2. 第一层：Fabric 自定义入口点与静态同步注册表（启动期冻结）

### 2.1 Mojang 1.21.1 官方映射类型约定
所有 L1/L2/L3/L4 代码必须严格使用 Mojang 1.21.1 官方映射类名（禁止混用旧版或 Yarn 命名）：
- 注册表键：`net.minecraft.resources.ResourceKey<Registry<T>>`
- 资源路径：`net.minecraft.resources.ResourceLocation.fromNamespaceAndPath(namespace, path)`（禁止调用已废弃构造器）
- 注册表构建器：`net.fabricmc.fabric.api.event.registry.FabricRegistryBuilder.createSimple(ResourceKey<Registry<T>>)`
  - **版本避坑**：`fabric-api 0.100.1+1.21` 起已废弃 `createSimple(Class<T>, ResourceLocation)` 重载，严禁在新代码中使用。
- 组件容器：`net.minecraft.core.component.DataComponentType<T>` 与 `net.minecraft.core.component.DataComponentMap`

### 2.2 三个核心静态同步注册表
在 L1 `SreRoleRegistries.init()` 中创建并附加 `RegistryAttribute.SYNCED`（由 Fabric `fabric-registry-sync-v0` 在玩家进服握手阶段自动校验并重映射数字 ID）：

| 注册表 `ResourceLocation` | Java 值类型 | 职责说明 |
| :--- | :--- | :--- |
| `starrailexpress:role_component_type` | `DataComponentType<?>` | 定义角色可挂载的权限、冷却、商店、感知、移动等强类型组件 Schema（含 `Codec` 与 `StreamCodec`） |
| `starrailexpress:role_skill_handler` | `RoleSkillHandler` | 定义主动技能（`G` / `Shift+G` / 物品触发）与复杂被动钩子的无状态 Java 处理器实例 |
| `starrailexpress:win_predicate` | `RoleWinPredicate` | 定义特殊阵营或独立胜利角色（原 `CustomWinnerRole`）的结算判定函数 |

### 2.3 确定性入口点发现与模组溯源（`sre:role_bootstrap`）
废除在 `ModInitializer#onInitialize` 中各自随意调用角色注册表的做法，统一由引擎按拓扑顺序拉起自定义入口点：

1. **双端通用入口点 `sre:role_bootstrap`**（接口 `RoleBootstrap`）：
   - 仅用于向上述三个静态注册表注册**新增的组件类型、技能处理器、胜利判定器与状态槽位 (`SparseRoleSlotKey`)**。
   - 引擎通过 `FabricLoader.getInstance().getEntrypointContainers("sre:role_bootstrap", RoleBootstrap.class)` 遍历调用。
   - 引擎自动从 `EntrypointContainer#getProvider()` 提取 `ModMetadata`（`id`、`version`、`name`）以及实现类全限定名，写入 `RoleProvenanceRegistry`，无需扩展包手工填写 `providerId`。
2. **物理客户端入口点 `sre:role_client_bootstrap`**（接口 `RoleClientBootstrap`）：
   - 仅在 `EnvType.CLIENT` 下由客户端初始化器发现并调用。
   - 用于将 `ResourceLocation` 渲染键绑定到具体的 HUD 小部件绘制器、相机演出控制器或自定义投射物渲染层，彻底隔绝专用服务端加载客户端类的风险。

---

## 3. 第二层：服务端数据包角色组装流水线（`PackType.SERVER_DATA`）

### 3.1 文件路径与命名空间约定
所有角色（包含 `starrailexpress`、`noellesroles`、`stupid_express`、`habitrain_core` 以及全部 L3/L4 扩展包）均存放在各自模组 JAR 或外部数据包的以下路径：

```text
data/<role_namespace>/sre_roles/<role_path>.json
```

解析后生成的规范角色 ID 为 `<role_namespace>:<role_path>`（例如 `data/noellesroles/sre_roles/jester.json` 对应 `noellesroles:jester`）。

### 3.2 覆盖模式（`replace` vs `merge`）— 原生替代 Java `RolePatch`
为兼容 `vanilla-override` 及服主自定义平衡性数据包，角色 JSON 顶层支持可选字段 `"load_mode"`：
- `"replace"`（默认）：完整定义或整角色替换底层同名角色（等效于原 L2 `RoleReplacement`）。
- `"merge"`：按字段增量覆写底层低优先级数据包中的同名角色（等效于原 L2 `RolePatch` / `RoleSkillPatch`）。`components` 字典按组件键逐项合并；若某组件值设为 `null`，则显式移除底层角色原本挂载的该项权限组件。
- `"disabled"`：彻底停用底层同名角色，使其不进入发牌池与图鉴。

### 3.3 1.21.1 重载监听器与 L2 快照状态机无缝衔接
1. **监听器实现**：在 Minecraft `1.21.1` 中，`SimpleJsonResourceReloadListener` 仍使用 `(Gson gson, String directory)` 非泛型构造器（泛型 `Codec` 构造器在 1.21.2 才引入）。L1/L2 使用实现了 Fabric `IdentifiableResourceReloadListener` 的 `RoleDataPackReloadListener` 扫描 `"sre_roles"` 目录，并在 `apply(...)` 内统一执行 `RoleFileDefinition.CODEC.parse(JsonOps.INSTANCE, jsonElement)`。
2. **交叉引用校验**：解析完成后立即校验：
   - 所有 `components` 中的组件键均存在于 `SreRoleRegistries.ROLE_COMPONENT_TYPE`；
   - 所有 `skills[].handler` 均存在于 `SreRoleRegistries.ROLE_SKILL_HANDLER`；
   - 所有 `shop_catalog[].item` 均存在于 `BuiltInRegistries.ITEM`。
3. **对局安全的原子切换**：
   - 服务器启动完成或管理员执行 `/reload` 时，若当前处于 `lobby`（大厅等待）阶段，直接原子切换活跃 `RoleCatalogSnapshot` 并广播 `ClientboundRoleCatalogSyncPayload`；
   - 若当前处于 `round`（对局进行中）或 `settlement`（结算中），新快照存入 L2 状态机的 `pending` 槽位，待回到 `lobby` 时自动晋升并向全服客户端同步，彻底杜绝热重载破坏进行中对局或触发 `Registry is already frozen`。
4. **内置角色包可选开关**：对于 `noellesroles`、`stupid_express` 或大型主题包，可通过 `ResourceManagerHelper.registerBuiltinResourcePack(id, modContainer, displayName, ResourcePackActivationType.DEFAULT_ENABLED)` 注册为内置数据包，服主直接在世界 `datapacks` 目录或服务器配置中即可一键启停整套角色包。

---

## 4. 第三层：客户端资源包表现流水线（`PackType.CLIENT_RESOURCES`）

### 4.1 文件路径与职责边界
客户端表现层文件存放在模组 JAR 或 `.zip` 材质包中：

```text
assets/<role_namespace>/sre_roles/<role_path>.json
```

仅承载纯客户端表现数据，服务端完全不读取：
- **视觉配色与徽章**：阵营/角色主色、Nocturnal Sleeper Express 票根印章倾角与双黄铜描边高亮色、角色图标与立绘贴图路径。
- **音效与环境音策略**：角色专属触发音效、死亡音效、HUD 提示音贴图绑定。
- **HUD 组件绑定**：引用 `sre:role_client_bootstrap` 中注册的 `hud_widget` `ResourceLocation`（需遵守 `< 8` Alpha 阈值 `drawSafeString` 守卫以及 `F6` 低动效 `Spring1D <= 2ms` 桥接规范）。

### 4.2 本地化翻译键命名空间规范化
修复现有 `announcement.star.role.<path>` 丢弃命名空间导致的跨模组同名冲突，以及 `Bing`（`b_js`）借用 `skill.noellesroles.suika.*` 的跨包耦合：
- 角色名称：`role.<namespace>.<path>.name`
- 角色简介：`role.<namespace>.<path>.intro`
- 阵营结算公告：`announcement.sre.role.<namespace>.<path>`（客户端查找时若新键不存在，自动回退查找一次旧键 `announcement.star.role.<path>`，保留一个大版本的兼容期）
- 技能名称与提示：`skill.<namespace>.<skill_id>.name`、`skill.<namespace>.<skill_id>.tooltip`
