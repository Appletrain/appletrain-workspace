# Architecture, Roles & Mixins (`paths-role`)

> 源码与测试依据：`mods/paths-role/src/main/java/org/agmas/pathsrole/PathsRoleMod.java`、`init/*`、`cca/PathsroleComponents.java`、`compat/HabiCoreTargetGuardCompat.java`、`game/roles/paths/**`、`network/*`、`src/main/resources/{fabric.mod.json,pathsrole*.mixins.json}`、`src/test/java/org/agmas/pathsrole/PathsRoleAuditTest.java`。

---

## 1. 架构概览、无独立 CCA 约束与跨模组桥接

- **入口点**：仅 `main`（`PathsRoleMod`）与 `client`（`PathsRoleModClient`）；**刻意不声明 `cardinal-components` 与 `voicechat` entrypoint**（`PathsRoleAuditTest` 强守卫）。
- **全部 6 个职业组件走 SRE 5.0.0 `SparseRoleSlotKey`（`cca/PathsroleComponents`）**：
  - `pathsrole:{reimu,kira,bounty_hunter,shion,josuke,pig}_player`；服务端与客户端初始化期均调用 `PathsroleComponents.init()` 预加载注册表。
  - 读取必须使用 `getActiveOrRoleSlot(...)`（客户端绝不隐式创建槽位）。
- **软依赖隔离桥（`compat/HabiCoreTargetGuardCompat`）**：
  - 通过 `FabricLoader.isModLoaded("habitrain_core")` + 嵌套 `Impl` 类懒加载接入 `habitrain_core` 的 `SkillTargetGuardApi`，保护灵梦结界内玩家、灵梦本人与坐碗紫苑，未装 `habitrain_core` 时零 `ClassNotFoundException`。
- **冲突告警**：`SPARKITEM_LOADED = isModLoaded("litte_huaitem")` 会在 `JOIN` 时向玩家发送兼容告警。
- **公共内容注册规模**：6 个方块（`donation_box`、`shrine_donation_box`、`flower_doll`、`bowl_block`、`cane_block`、`player_doll`）、4 个 BlockEntity、20 个物品（`target_revolver` 登记在 `guns.json`/`cooldown_guns.json` 标签）、3 个实体（`yin_yang_orb`、`thrown_flower_doll`、`sheer_heart`）、1 个词条（`pathsrole:reimu_curse`）、4 个音效。

---

## 2. 六大角色清单与核心机制（`init/ModRoles`、`game/roles/paths/`）

概率语义（上游 `SRERole.getRoundMaxCount`）：`-1` 必出、`0` 永不出、`1` 为 `1/10000`、`6000` 为 `60%`、`10000` 为 `100%`。当前全部 6 个角色均保持 `canSetSpawnInfoInConfig = true`（支持服务端配置覆写）；若某角色设为 `false`，将不会写入服务端配置。

| 角色 | ID & 基类 | 阵营与上限 | `enableChance` | 核心机制要点 |
| --- | --- | --- | :---: | --- |
| **灵梦 `REIMU`** | `pathsrole:reimu` (`NormalRole`) | 均衡特殊中立 · 上限 `1` | `1` | 开局发御币/符卡/黑名单/+1 护甲、自动附 `FEATHER`+40% `MAGNATE`、免疫 `LOVERS`/鹈鹕/饕餮/牛仔决斗；`RoleSkill` 放赛钱箱（最多 3 个，1 金/s）/结界（100 金、r=35、12s 无敌显隐）/飞行（30s）；神社（`ShrineItem`）按阵营发 `SHRINE_DONATION_BOX` 并收 20% 税；达成金币与好人==杀手人数存活 25s 独立胜利；`RoleMethodDispatcherMixin` 固定任务奖励 `60` 金 |
| **赏金猎人 `BOUNTY_HUNTER`** | `pathsrole:bounty_hunter` (`NormalRole`) | 杀手方中立 · `>=10` 人 · 上限 `1` | `10000` | 开局左轮+100 金+常驻夜视；`WANTED_POSTER` 由杀手花 50 金签发目标，猎人激活后赠目标 4 耐久 `TARGET_REVOLVER`（仅能射该猎人）；只能击杀当前主目标或破盾反击 `forcedTarget`；持 `HUNT_TEMP_SHIELD` 狩猎自动换 1 临时护甲 |
| **紫苑 `SHION`** | `pathsrole:shion` (`CustomWinnerRole`) | 虚无独立胜利 · 占 0 位 · 上限 `1` | `6000` | 开局讨饭碗+`CURSED`/`FEATHER`/`TAXED`、禁常规正金币入账（`ShionGoldRestrictionMixin`）；乞讨可让施舍者负债至 `-100`（1% 概率庇护免死一次）；Shift 技能坐碗（免疫大部分伤害、锁移动）；每 60s 厄运光环吸周围 4 格金币；债务达 `playerCount * 50 / 3` 触发独立胜利 |
| **吉良吉影 `KIRA`** | `pathsrole:kira` (`NormalRole`) | 欢愉杀手 · `>=12` 人 · 占 2 位 · 上限 `1` | `-1` | 绑定占位生成仗助（`RoleAssignmentManager.addOccupationRole`）；空手/背包标记炸弹（最多 3 人，附静音与 10s 后 `JEB_`），90 金引爆（被挡退款保留标记）；击杀 `{3,7,12,15}` 解锁败者食尘（致死回溯锚点+全员回房+加 30s）；**枯萎穿心 `SheerHeartEntity` 在非对局状态会自动自毁（设计行为）** |
| **仗助 `JOSUKE`** | `pathsrole:josuke` (`NormalRole`) | 丰饶义警 · 上限 `0`（随吉良出现） | `-1` | 1 护甲+急迫 II+6 格内吉良雷达；空手 3 拳击杀；10s 内右键尸体复活玩家（120s 冷却，反射调用 `TrainVoicePlugin.resetPlayer`）；G 键净化炸弹标记/静音/`JEB_` |
| **丰饶猪 `PIG`** | `pathsrole:pig` (`NormalRole`) | 丰饶特殊中立 · 占 0 位 · 上限 `1` | `1` | 5 护甲、不可拾取任何物品、仅刷新吃喝睡任务、`PigEntityMixin` 眼高 `0.765F`；飞天（200s CD）与冲撞破门（42s CD）；他人生食/饮品投喂完成任务并每 4 次 +1 护甲；破盾掉 1 生猪排+反胃，累计破盾 5 次诅咒成猪；免疫外部角色覆盖 |

- **隐私同步约定**：`ReimuPlayerComponent` 与 `ShionPlayerComponent` 均在 `writeSyncPacket` 中分离公开字段与仅发给角色本人的私有字段。
- **装饰/娱乐内容**：
  - **花花玩偶（`FlowerDollConfig`：`config/pathsrole/flower_doll.json`）**：默认安全模式（`explosionsEnabled = false`），点击 1x→4x 膨胀弹跳，第 42 次彩蛋重置；开启爆炸模式后通过主世界 `SavedData`（`pathsrole_flower_doll_restore`）持久化方块复原并赋 `FELL_OUT_OF_TRAIN` 短时免疫。
  - **自定义玩家人偶（`PlayerDollBlock` / `PlayerDollItem`）**：GeckoLib 渲染，皮肤 URL 经 `SkinUrlValidator` 严格防 SSRF 白名单校验（仅 HTTPS Mojang / `textures.minecraft.net`、无重定向、`<= 64 KiB`）。

---

## 3. 8 条命令与 16 个网络包

- **8 条 OP2 命令（Brigadier 实际注册名全小写）**：`/clear_donation_boxes`、`/flowerdoll`、`/forceReadyArea`、`/forceSpawnPos`、`/qr_force`、`/pigform`（已移除存根）、`/shionbowl`、`/shiondebt`。
- **16 个网络载荷（11 C2S + 5 S2C）**：
  - C2S：`begging_response`、`wanted_poster_sign`、`shrine_purchase`（服务端查 `ShrineShopCatalog` 权威价格）、`shrine_faction_select`、`craft_doll`（异步 `CRAFT_EXECUTOR` + 500ms 冷却 + 失败退券）、`reimu_barrier`、`ban_list_request`、`ban_toggle`、`recall_sheer_heart`、`kira`、`josuke_skill`。
  - S2C：`reimu_shield_break`、`shrine_purchase_count_sync`、`player_visibility_state`（上限 512）、`begging_request`、`ban_list_response`（上限 512）。

---

## 4. 三份 Mixin 清单（共 24 项，无 Mixin Plugin）

| 清单 | `required` | 数量 | 覆盖范围 |
| --- | :---: | :---: | --- |
| `pathsrole.mixins.json` | **`true`** | 7 Common + 13 Client | Common：`CupidPlayerComponent`、`FlowerDollForceKillImmunity`、`PelicanPlayerComponent`、`PigEntity`、`RoleMethodDispatcher`（priority 1500 `@WrapOperation`）、`ShionGoldRestriction`、`TargetRevolverGunShoot`；Client：输入锁/飞行跳跃、理智图标、紫苑坐碗/蝴蝶结、负债红字、吉良背包网格（priority 500）、尸体渲染、猪形态玩家渲染 |
| `pathsrole.cowboy.mixins.json` | `false` | 2 Common | 软兼容 `western_cowboy`：`CowboyDuelPacketMixin`、`WesternCowboyComponentMixin`（禁止对灵梦发起决斗） |
| `pathsrole.habi_role_port.mixins.json` | `false` | 2 Common | 软兼容 `habi_role_port`：`TaotiePlayerComponentMixin`、`PortWinEventsMixin`（饕餮禁吞灵梦、胜利人数扣除灵梦） |

- **`pathsrole.mixins.json` 为 `required: true`**：任何注入失效均导致启动崩溃，改动 Mixin 后必须跑全套审计测试并做真实服务端启动验证。

---

## 5. 已删除功能（勿再去代码库寻找或复活）

- 神社场景（结构文件/建造器/60 秒传送，已改为发放 `SHRINE_DONATION_BOX`）
- 神社语音（Simple Voice Chat `voicechat` entrypoint 已移除）
- 迷迷后台（界面、`/mimi` 指令与状态文件）
- 阿哈赐福（修饰符、头部缩放 Mixin 与转移逻辑）
- 旧 `shipper` 角色（观察隐身与剧情章节）
- 旧 Java 手写 13 方块穿心模型（已替换为 GeckoLib `geo/sheer_heart.geo.json`）
- 旧 `/pigform` 调参界面（指令仅保留已移除提示存根）
