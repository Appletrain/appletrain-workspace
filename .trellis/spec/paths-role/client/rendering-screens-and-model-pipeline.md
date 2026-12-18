# Rendering, Screens & Model Pipeline (`paths-role`)

> 源码依据：`mods/paths-role/src/main/java/org/agmas/pathsrole/PathsRoleModClient.java`、`client/**`、`input/KeyBindings.java`、`src/main/resources/assets/pathsrole/geo/`、`src/test/java/org/agmas/pathsrole/SheerHeartModelAuditTest.java`。

---

## 1. 客户端隔离模式与退服清理（`PathsRoleModClient`）

- **回调注入隔离模式（`PathsRoleAuditTest#testDedicatedServerBytecodeIsolation` 强守卫）**：
  - 所有通用物品（`DetonateButtonItem`、`TargetRevolverItem`、`BanListItem`、`DollCraftTabletItem`、`HuahuaDollCouponItem`、`ShrineItem`、`ShrineDonationBoxItem`、`WantedPosterItem`）不直接引用客户端 `Screen` 类，而是暴露静态回调槽，由 `PathsRoleModClient` 在客户端初始化时注入。
  - **警惕 `@Environment(EnvType.CLIENT)` Lambda 陷阱**：方法上的 `@Environment` 不会继承给编译器生成的 `lambda$...` 合成方法；公共类中引用客户端符号会直接被 `PathsRoleAuditTest` 拦截并在专用服引发 `NoClassDefFoundError`。
- **退服清理（`ClientPlayConnectionEvents.DISCONNECT`）**：清空 `hiddenPlayerUuids`、`SkinCache`、`BanListResponsePayload` 缓存、`DollCraftScreen` 持久化草稿、`ReimuStabilizationHud` 缓存与 `ReimuShieldBreakNotifier`。
- **可选软依赖适配**：
  - `HabiCoreClientGuardCompat`：注册客户端 `SkillTargetGuardApi` 守卫。
  - `SkinLayers3DIntegration`：反射对接 `skinlayers3d`（`dev.tr7zw.skinlayers.api.SkinLayersAPI`）；`94b2793` 已修复为在返回接口类型上查找 `create3DMesh` 而非具体实现类。

---

## 2. 渲染器、HUD 与界面总览

- **原版渲染成员**由 `src/main/resources/pathsrole.accesswidener` 开放。`LivingEntityFeatureRendererRegistrationCallback` 注册帽子图层，`PigFormRenderer` 直接调用 `LivingEntityRenderer.getAttackAnim` 并读取 `QuadrupedModel.head`。修改映射时同步核对这三处签名。
- **世界渲染（`WorldRenderEvents.AFTER_TRANSLUCENT`）**：
  - `BarrierRenderer`（64 段红色半透明圆柱，Iris/Sodium 安全）、`DonationBoxRenderer`（灵梦本能透视自身赛钱箱）、`ShrineDonationBoxTextRenderer`（每 10t 或位移 >4 格刷新，3 个及以上聚合为单标签并调用 `endLastBatch()`）。
- **实体与方块实体渲染**：
  - `YinYangOrbRenderer`（时停隐藏）、`ThrownFlowerDollRenderer`、`FlowerDollBlockEntityRenderer`（无爆炸模式 1x→4x 弹性缩放）、`ShionButterflyHatLayer`（程序化丝带蝴蝶结，对不可见观察者隐藏）。
  - **GeckoLib 渲染器**：
    - `SheerHeartEntityRenderer` + `SheerHeartEntityModel`（`MODEL_SCALE = 0.20F`、`Y_OFFSET = 0.045F`、`shadowRadius = 0.0F`、`geo/sheer_heart.geo.json`、`textures/entity/sheer_heart.png`）。
    - `DollBlockRenderer` / `DollItemRenderer`（`geo/steve.geo.json`，配合 `SkinCache`、`SkinTextureManager` 64 项 LRU 动态纹理与 `SkinLayers3DIntegration`）。
- **5 组 HUD**：灵梦好人/杀手计数、`ReimuStabilizationHud`（顶部 500t 进度条）、`BountyHunterClientHandler`（左下狩猎状态）、`KiraHudRenderer`（右下击杀进度 `{3,7,12,15}`、败者食尘次数、锚点与冷却）、`JosukeHudRenderer`（底部中央技能按键提示）。
- **客户端界面**：`BanListScreen`、`ShrineShopScreen`、`ShrineFactionSelectScreen`、`WantedPosterScreen`、`BeggingScreen`、`DollCraftScreen`、`QuickDollScreen` 及 `RoleInventoryPanelSpec` 注册到 `LimitedInventoryScreen` 的分页 `KiraPlayerWidget`。

---

## 3. 按键绑定与 `G` 键共用逻辑

- **`input/KeyBindings.RECALL_SHEER_HEART`**（`key.pathsrole.recall_sheer_heart`）：默认键位已于 `94b2793` 从 `V` 调整为 **`G`**（与 SRE `NoellesrolesClient.abilityBind` 复用同一 `G` 键，减少按键冲突）：
  - `KeyInputHandler`：吉良潜行按 `G` 发送 `RecallSheerHeartPacket` 召回未引爆枯萎穿心；仗助站立按 `G` 发送 `JosukeSkillC2SPacket` 自我净化。
  - `PathsRoleModClient#registerGKeySkills()`：同时为吉良注册 `GKeyRoleSkill`（设锚点 `ACTION_ANCHOR_MARK`）与为仗助注册 6 格准星净化。

---

## 4. 枯萎穿心 GeckoLib 模型管线

- 资产文件：`src/main/resources/assets/pathsrole/geo/sheer_heart.geo.json`（52 骨骼 / 124 方块 / 128×128 UV）与 `textures/entity/sheer_heart.png`。
- 转换脚本由外部 Blockbench 模型工具目录维护（不在本仓库内）：分组转骨骼（origin 作 pivot），普通方块保留逐面 UV，自由网格转为 `approx_` 前缀包围盒。
- 每次更新模型或贴图后，必须通过 `SheerHeartModelAuditTest` 全部 3 项校验（GeckoLib 反序列化、骨骼与方块树、贴图与渲染器装配）。
