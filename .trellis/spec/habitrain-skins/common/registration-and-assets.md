# Skin Registration & Asset Pipeline (`habitrain-skins`)

> 源码依据：`mods/habitrain-skins/src/main/java/com/mike/habitrainskins/{HabitrainSkinsMod,HabitrainSkinsRegistrar,HabitrainSkinsRegistry,StaticSkinSpecs,HabitrainSkinsItems,ImportedSkins}.java`、`item/VirtualHatItem.java`、`src/main/resources/fabric.mod.json`、`tools/`。

---

## 1. 三入口职责分工与注册铁律

`fabric.mod.json` 声明三个入口点，职责严格隔离：

1. **`habitrain_lottery_skins`（`HabitrainSkinsRegistrar implements SkinRegistrar`）**：
   - 按确定性顺序注册全部 **21 款**皮肤（12 个模块：`BlackHoleGrenadeSkin`、`SpringHatSkin`、`TrafficConeSkin`、`DeaglePistolSkin`、`UspPistolSkin`、`McsKnifeSkins`、`AstralWandSkin`、`EmeraldClawSkin`、`BaguetteSkin`、`ElytraBackSkin`、`AwpBackSkins`、`ImportedSkins`），以及 `SkinEffects` / `SkinItems.bindItem` / `SkinSounds` / `SkinCardText`。
   - **零 IO / 零状态 / 零客户端类引用**：`registerSkins()` 会在物理客户端与物理服务端各执行一次，严禁读配置、读世界、读玩家数据或引用客户端类。
   - **先定义后挂特效**：同一皮肤必须先 `HabiSkinApi.register(...)`，再调用 `SkinEffects.*` / `SkinSounds.*` / `SkinCardText.*`。
2. **`main`（`HabitrainSkinsMod`）**：
   - **禁止在此直接注册皮肤**；负责双端一致注册底物物品（`spring_hat`、`traffic_cone`）、粒子（`black_hole_core`、`black_hole_disk`、`bread_crumb`、`emerald_shard`）、服务端命中监听（`BaguetteEffects`、`EmeraldClawHit`）、音效（`HabitrainSkinsSounds`）、S2C 载荷（`HatVisibility`、`AstralWandEvents`）与只读指令 `/habitrain_skins`。
   - 时序说明：`SkinItems.bindItem` 仅记录 `ResourceLocation → type` 惰性映射，因此早于 `HabitrainSkinsItems.register()` 调用依然安全。
3. **`client`（`HabitrainSkinsClient`）**：
   - 注册内置必启资源包 `habitrain_skins:mipmap_fix`（`ALWAYS_ENABLED`）、`MotionProfiles`、粒子工厂、拖尾与全部 3D 模型/动画/帽子层/弹簧物理。

---

## 2. 当前 21 款皮肤全量清单（`1.1.0`）

共 **21 款**（14 款独立/移植皮肤 + 7 款 Blockbench 蓝色导入皮肤）：

| 类型 / ID | 实现类 | 品质 | 核心特性与绑定 |
| --- | --- | :---: | --- |
| `grenade/black_hole` | `BlackHoleGrenadeSkin` | `RED` | `restrictToItems` 仅限普通手雷；含 `SkinAnimation`、服务端 `BlackHoleImpact` 与客户端 `BlackHoleTrail` |
| `hat/spring_hat` | `SpringHatSkin` | `RED` | 绑定非盔甲底物 `habitrain_skins:spring_hat`；`SkinAnimation` 排除 `Slot.HEAD`；世界头顶走 `SpringHatPhysics` |
| `hat/traffic_cone` | `TrafficConeSkin` | `PURPLE` | 绑定非盔甲底物 `habitrain_skins:traffic_cone`；`SkinAnimation` 排除 `Slot.HEAD`；刚体复用 `display.head` |
| `revolver/deagle`、`revolver/usp_s` | `DeaglePistolSkin` / `UspPistolSkin` | `RED` | `SkinSounds.register` + `SkinCardText`（`StaticSkinSpecs.MCS2_AUTHOR`）；MCS2 骨骼动画与独立枪声 |
| `knife/t_knife`、`knife/ct_knife` | `McsKnifeSkins` | `RED` | `SkinCardText`；MCS2 阵营匕首双视角骨骼动画与左右手镜像 |
| `knife/astral_wand` | `AstralWandSkin` | `RED` | 4 部件拆分渲染 + `motion/astral_wand.json` + 服务端确认击杀星环演出 |
| `knife/emerald_claw` | `EmeraldClawSkin` | `RED` | `ClawMeshModel` + `motion/emerald_claw.json` + 镜头微动 + 服务端确认命中碎晶迸发 |
| `bat/baguette` | `BaguetteSkin` | `RED` | 6 阶段破损模型（`baguette_stage_0..5`）+ `CUSTOM_DATA` 磨损计数 + 客户端面包屑预算 |
| `back/elytra` | `ElytraBackSkin` | `WHITE` | 复用 `habitrain_lottery` 背部同步；`CustomSkinRenderPipeline.registerBackRenderer` + `SkinVisualAttributes.suppressCapeWhenEquipped` |
| `back/awp`、`back/awp_dragon_lore`、`back/awp_fade` | `AwpBackSkins` | `RED` | `SkinCardText`；双图集静模 `geometry/back/*.json` + `StandaloneMeshRenderDispatcher` |
| 7 款导入皮肤（`grenade/{astro_grenade,tech_core}`、`revolver/{dark_spear,plasma_lance_gun,sci_fi_pistol}`、`knife/{lava_blade,scimitar}`） | `ImportedSkins` | `BLUE` | 目录来源 `tools/blockbench-skins/catalog.json`；几何按翠影爪刃长度对齐 |

> **常见漏改**：自有皮肤权威清单位于 **`StaticSkinSpecs.REGISTERED_OWN_KEYS`**（`StaticSkinSpecs.ownKeys()`，由 `SkinAuditRegressionTest` 核对 21 项；`HabitrainSkinsRegistry` 为只读查询门面）。新增非 `ImportedSkins` 皮肤时必须同步更新 `StaticSkinSpecs`、中英翻译三键与 `build.gradle` 的 `verifySkinAssets` 必填清单。

---

## 3. 关键物品与外观数据契约

1. **帽子底物必须是非盔甲的 `Equipable` 物品（`VirtualHatItem`）**：
   - 原版 1.21.1 `CustomHeadLayer#render` 会跳过 `ArmorItem`，必须继承 `VirtualHatItem extends Item implements Equipable`（返回 `EquipmentSlot.HEAD`，无护甲值/耐久/配方），并同时在 `SkinItems.bindItem` 与 `data/habitrain_lottery/tags/item/skin_items/hat.json` 登记（`verifySkinAssets` 强校验）；`SkinAnimation` 必须通过 `.slots(GUI, HELD, FIXED, THROWN)` 显式排除 `Slot.HEAD`。
2. **外观与数值绝对边界**：
   - 法棍磨损阶段（`0..5`）仅存于 `DataComponents.CUSTOM_DATA` 键 `"habitrain_skins:baguette_wear"`；**严禁**写入 `DataComponents.DAMAGE`、改堆叠数、属性修饰符、伤害/弹药/射速或冷却，也严禁引入 TACZ / MCS2 运行时依赖。

---

## 4. 资产生成流水线（`mods/habitrain-skins/tools/`）与翻译三件套

- 改动几何/UV/头顶落点时优先修改对应生成脚本并重新生成：`generate_{astral_wand,emerald_claw,baguette,black_hole,spring_hat,traffic_cone}_assets.py`、`import_{usp_s,deagle,mcs2_knives,awp_back}.py`、`import_blockbench_skins.ps1`、`claw_mesh.py`。
- 每款皮肤在 `assets/habitrain_skins/lang/{zh_cn,en_us}.json` 维护完整三键：`skin.habitrain_lottery.<type>.<id>`、`screen.sre.skins.<type>.<id>.name`、`screen.sre.skins.<type>.<id>.desc`。
