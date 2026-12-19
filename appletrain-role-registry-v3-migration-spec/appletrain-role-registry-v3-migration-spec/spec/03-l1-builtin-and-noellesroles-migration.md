# 03. L1 内置角色（含 `noellesroles` 132 角色、`TMMRoles` 5 角色、`SERoles` 5 角色）全量数据包化指南

## 1. L1 内置角色现状盘点

在 `star-rail-express 5.1.0` 中，共有 **142 个内置角色**仍绕过声明式流水线，直接通过静态字段与 `TMMRoles.registerBuiltin(...)` 硬编码注册：

| 模块包路径 | 注册入口文件 | 角色数量 | 关联的角色专属 Mixin 配置 | 现存核心问题 |
| :--- | :--- | ---: | :--- | :--- |
| `io.wifi.starrailexpress` | `api/TMMRoles.java` | **5** | `starrailexpress.mixins.json`（总 96 个） | `DISCOVERY_CIVILIAN`、`CIVILIAN`、`VIGILANTE`、`KILLER`、`LOOSE_END` 与底层全局 `HashMap` 耦合 |
| `org.agmas.noellesroles` | `role/ModRoles.java`（943 行） | **132** | `noellesroles.mixins.json`（**44 个**） | 132 个 `public static SRERole` 静态字段在 `<clinit>` 触发巨型初始化链；44 个单角色 Mixin 侵入原版类 |
| `pro.fazeclan.river.stupid_express` | `constants/SERoles.java` | **5** | `stupid_express.mixins.json`（**6 个**） | 静态字段注册，与外部扩展包覆盖优先级不透明 |

---

## 2. 废除 `ModRoles.java` 943 行静态实例的三步转换法

为了防止依赖 `ModRoles.JESTER` 等静态常量的既有引用在迁移瞬间全部编译报错，采用**“标识键常量保留 + 实例数据包化”**的无痛过渡法：

### 第一步：将静态 `SRERole` 实例替换为纯轻量 `ResourceKey` / `RoleKey` 常量
将 `ModRoles.java` 从 943 行带构造参数与匿名子类的重型类，瘦身为零副作用的纯 ID 索引表（完全满足无头 `<clinit>` 纯净要求）：

```java
package org.agmas.noellesroles.role;

import net.minecraft.resources.ResourceLocation;

public final class ModRoleIds {
    private ModRoleIds() {}

    public static final ResourceLocation JESTER = id("jester");
    public static final ResourceLocation MORPHLING = id("morphling");
    public static final ResourceLocation PHANTOM = id("phantom");
    public static final ResourceLocation ELF = id("elf");
    // ... 其余 128 个角色仅保留纯 ResourceLocation 常量

    private static ResourceLocation id(String path) {
        return ResourceLocation.fromNamespaceAndPath("noellesroles", path);
    }
}
```

### 第二步：运行一次性 DataGen 导出器生成 142 份标准 JSON
在迁移分支编写临时 Gradle DataGen 任务 `exportBuiltinRolesToJson`，遍历当前内存中的 142 个 `SRERole` 实例，自动反射提取其：
- `identifier()` -> 输出路径 `src/main/resources/data/<ns>/sre_roles/<path>.json`
- 阵营归属（平民 / 义警 / 杀手 / 中立独立胜利 `LOOSE_END`）
- 默认最大人数、启用所需最低玩家数、刷新权重（`defaultMax`、`defaultEnableNeededPlayerCount`、`defaultEnableChance`）
- `getShopEntries()` 商店物品、价格与限购次数 -> 写入 `"starrailexpress:shop_catalog"` 组件
- 颜色值、图标与翻译键 -> 输出至 `src/main/resources/assets/<ns>/sre_roles/<path>.json`

导出完成并通过快照比对测试（确认 142 个角色导出的 JSON 解析后与原内存属性 100% 等价）后，即可彻底删除 `ModRoles` 与 `SERoles` 中的 `TMMRoles.registerBuiltin(...)` 调用链。

### 第三步：将有主动逻辑的角色拆分为无状态 `RoleSkillHandler`
原本写在 `SRERole` 子类重写方法（`callOnAbilityUse`、`callOnKill`、`callServerTick`）中的代码，提取为独立的无状态处理器类，并在 `NoellesRolesBootstrap`（声明于 `fabric.mod.json` 的 `"sre:role_bootstrap"` 入口点）中集中注册：

```java
public final class NoellesRolesBootstrap implements RoleBootstrap {
    @Override
    public void register(RoleBootstrapContext ctx) {
        ctx.registerSkillHandler("noellesroles:morphling_sample", new MorphlingSampleSkill());
        ctx.registerSkillHandler("noellesroles:morphling_shift", new MorphlingShiftSkill());
        ctx.registerSkillHandler("noellesroles:photographer_snap", new PhotographerSnapSkill());
        ctx.registerWinPredicate("noellesroles:jester_voted_out", new JesterWinPredicate());
    }
}
```

---

## 3. `noellesroles.mixins.json`（44 个）角色专属 Mixin 拆解映射表

以下为 `noellesroles` 典型单角色 Mixin 向 L1 通用引擎平面 + 权限组件的收拢对照表：

| 原 `noellesroles` 单角色 Mixin | 原本注入的原版 / 上游目标 | 收拢后的 L1 通用机制与组件配置 |
| :--- | :--- | :--- |
| `roles.elf.ArrowMixin`、`roles.elf.BowMixin`、`TridentMixin` | `AbstractArrow`、`BowItem`、`ThrownTrident` | 收拢至 L1 `SreProjectilePipelineMixin` 单一钩子；角色在 JSON 中挂载 `sre:projectile_modifier` 组件（蓄力倍率、穿透、命中回调 ID） |
| `roles.builder.ProjectileWallBlockMixin` | 方块碰撞与弹道阻挡类 | 改为标准方块注册属性，不通过角色 Mixin 侵入原版方块基类 |
| `roles.ghost.GhostSoundMixin`、`client.general.RoleSoundEngineMixin` | 声音广播与客户端 `SoundEngine` | 收拢至 `sre:voice_and_audio_rule`（`audible_to_ghosts_only: true`），由 L1 声音适配器统一按听众角色过滤 |
| `roles.jester.RoleItemEntityMixin` | `ItemEntity` 拾取与丢弃逻辑 | 收拢至 `sre:interaction_audit` 的 `item_pickup_policy` / `item_drop_policy` 组件 |
| `roles.photographer.PhotographerMixin` 及相框 Mixin | 玩家视角截图/标记与 `ItemFrame` 交互 | 相框交互改为专用物品/实体事件钩子；技能逻辑迁入 `PhotographerSnapSkill` |
| `roles.writter.WrittenBookMixin`、`SignWaxedMixin` | `WrittenBookItem`、`SignBlockEntity` | 收拢至 L1 `RoleInteractionHooks` 的文本载体交互回调，仅当角色挂载 `sre:text_artifact_handler` 时触发 |
| `SplitPersonalityServerInputBlockMixin`、`SplitPersonalityInputBlockMixin`、`SplitPersonalityVisibilityMixin` | 服务端输入包、客户端键盘鼠标、实体渲染可见性 | 拆分为 `sre:movement_input_rule`（`respect_dynamic_freeze_flag: true`）+ `sre:client_perception`（共享身体可见性规则） |
| `MorphlingCapeRendererMixin`、`LeatherPigSelfRenderMixin`、`AbstractClientPlayerSkinMixin`、`PlayerInfoSkinMixin` | 客户端披风、皮肤纹理与玩家模型渲染 | 收拢至 L1 唯一的 `SrePlayerAppearanceService`（支持伪装皮肤覆写栈），角色通过 `RoleActionContext#pushDisguise(...)` 受控调用 |
| `PhantomRattatoulieMixin`、`YouluFogColorMixin`、`RoleShaderMixin`、`FixInsaneRenderMixin` | `ratatouille` 幻影渲染、原版迷雾颜色、后处理着色器 | 在客户端 `assets/noellesroles/sre_roles/*.json` 声明 `fog_override` / `post_shader`，由 `NoellesRolesClientBootstrap` 绑定 |
| `modifier.allergist.AllergistEatMixin` | `LivingEntity#eat` 食物食用完成钩子 | 在 L1 新增 `sre:consumable_hook` 组件（修饰符 Modifier 同样复用 `DataComponentMap` 叠加机制） |

---

## 4. 内置角色包模块化启停（可选进阶收益）

完成 JSON 化后，L1 `star-rail-express` 可将 142 个角色按来源拆分为三个内置数据包目录：
- `data/starrailexpress/sre_roles/`（5 个核心基础身份，始终启用）
- `resourcepacks/noelles_roles_pack/`（132 个角色，通过 `ResourceManagerHelper.registerBuiltinResourcePack(..., ResourcePackActivationType.DEFAULT_ENABLED)` 默认启用）
- `resourcepacks/stupid_express_pack/`（5 个角色，默认启用）

这样无论是做纯净最小化回归测试、赛季轮换禁选整包，还是排查某个角色包的平衡性问题，都不再需要重新编译 L1 核心 JAR。
