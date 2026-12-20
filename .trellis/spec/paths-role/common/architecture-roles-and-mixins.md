# Architecture, Roles & Mixins (`paths-role`)

> 源码与测试依据：`mods/paths-role/src/main/java/org/agmas/pathsrole/PathsRoleMod.java`、`init/*`、`cca/PathsroleComponents.java`、`compat/HabiCoreTargetGuardCompat.java`、`game/roles/paths/**`、`network/*`、`src/main/resources/fabric.mod.json`、`src/test/java/org/agmas/pathsrole/PathsRoleAuditTest.java`。

---

## 1. 架构概览、无独立 CCA 约束与跨模组桥接

- 通过 sre:role_bootstrap 的 RoleProvider 绑定六个数据包角色，事务提交后安装跨角色规则，客户端入口安装展示。没有独立 CCA 和语音入口。
- PathsroleComponents 使用 SparseRoleSlotKey.registerSafe 为六个原有同步 ID 建立 SafeSparseRoleSlotKey。HUD、渲染和物品查询调用 peek。服务器主线程写入才用 getOrCreate。角色绑定和发包通过 registered 找回同一底层键，灵梦自定义数据保留接收人过滤。
- Core 是必需依赖。HabiCoreTargetGuardCompat 为灵梦结界和坐碗紫苑注册目标守卫。
- **冲突告警**：`SPARKITEM_LOADED = isModLoaded("litte_huaitem")` 会在 `JOIN` 时向玩家发送兼容告警。
- **公共内容注册规模**：6 个方块（`donation_box`、`shrine_donation_box`、`flower_doll`、`bowl_block`、`cane_block`、`player_doll`）、4 个 BlockEntity、20 个物品（`target_revolver` 登记在 `guns.json`/`cooldown_guns.json` 标签）、3 个实体（`yin_yang_orb`、`thrown_flower_doll`、`sheer_heart`）、1 个词条（`pathsrole:reimu_curse`）、4 个音效。

---

## 2. 六大角色清单与核心机制（`init/ModRoles`、`game/roles/paths/`）

概率语义（上游 `SRERole.getRoundMaxCount`）：`-1` 必出、`0` 永不出、`1` 为 `1/10000`、`6000` 为 `60%`、`10000` 为 `100%`。当前全部 6 个角色均保持 `canSetSpawnInfoInConfig = true`（支持服务端配置覆写）；若某角色设为 `false`，将不会写入服务端配置。

| 角色 | ID & 基类 | 阵营与上限 | `enableChance` | 核心机制要点 |
| --- | --- | --- | :---: | --- |
| **灵梦 `REIMU`** | `pathsrole:reimu` (`NormalRole`) | 均衡特殊中立 · 上限 `1` | `1` | 开局发御币/符卡/黑名单/+1 护甲、自动附 `FEATHER`+40% `MAGNATE`、免疫 `LOVERS`/鹈鹕/饕餮/牛仔决斗；`RoleSkill` 放赛钱箱（最多 3 个，1 金/s）/结界（100 金、r=35、12s 无敌显隐）/飞行（30s）；神社（`ShrineItem`）按阵营发 `SHRINE_DONATION_BOX` 并收 20% 税；达成金币与好人==杀手人数存活 25s 独立胜利；`QuestEvents.MODIFY_QUEST_REWARD` 固定任务奖励 `60` 金 |
| **赏金猎人 `BOUNTY_HUNTER`** | `pathsrole:bounty_hunter` (`NormalRole`) | 杀手方中立 · `>=10` 人 · 上限 `1` | `10000` | 开局左轮+100 金+常驻夜视；`WANTED_POSTER` 由杀手花 50 金签发目标，猎人激活后赠目标 4 耐久 `TARGET_REVOLVER`（仅能射该猎人）；只能击杀当前主目标或破盾反击 `forcedTarget`；持 `HUNT_TEMP_SHIELD` 狩猎自动换 1 临时护甲 |
| **紫苑 `SHION`** | `pathsrole:shion` (`CustomWinnerRole`) | 虚无独立胜利 · 占 0 位 · 上限 `1` | `6000` | 开局讨饭碗+`CURSED`/`FEATHER`/`TAXED`、禁常规正金币入账（`EconomyEvents.MODIFY_BALANCE_MUTATION`）；乞讨可让施舍者负债至 `-100`（1% 概率庇护免死一次）；Shift 技能坐碗（免疫大部分伤害、锁移动）；每 60s 厄运光环吸周围 4 格金币；债务达 `playerCount * 50 / 3` 触发独立胜利 |
| **吉良吉影 `KIRA`** | `pathsrole:kira` (`NormalRole`) | 欢愉杀手 · `>=12` 人 · 占 2 位 · 上限 `1` | `-1` | 绑定占位生成仗助（`RoleAssignmentManager.addOccupationRole`）；空手/背包标记炸弹（最多 3 人，附静音与 10s 后 `JEB_`），90 金引爆（被挡退款保留标记）；击杀 `{3,7,12,15}` 解锁败者食尘（致死回溯锚点+全员回房+加 30s）；**枯萎穿心 `SheerHeartEntity` 在非对局状态会自动自毁（设计行为）** |
| **仗助 `JOSUKE`** | `pathsrole:josuke` (`NormalRole`) | 丰饶义警 · 上限 `0`（随吉良出现） | `-1` | 1 护甲+急迫 II+6 格内吉良雷达；空手 3 拳击杀；10s 内右键尸体复活玩家（120s 冷却，装有 `voicechat` 时经嵌套类 `JosukeSkillHandler.VoiceChat` 调用 `TrainVoicePlugin.resetPlayerVoiceState(ServerPlayer)`）；G 键净化炸弹标记/静音/`JEB_` |
| **丰饶猪 `PIG`** | `pathsrole:pig` (`NormalRole`) | 丰饶特殊中立 · 占 0 位 · 上限 `1` | `1` | 5 护甲、不可拾取任何物品、仅刷新吃喝睡任务、`PlayerDimensionsAndRenderApi` 眼高 `0.765F`；飞天（200s CD）与冲撞破门（42s CD）；他人生食/饮品投喂完成任务并每 4 次 +1 护甲；破盾掉 1 生猪排+反胃，累计破盾 5 次诅咒成猪；免疫外部角色覆盖 |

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

## 4. 公共回调与兼容

灵梦、赏金猎人、紫苑的初始装备由角色的 `getDefaultItems()` 声明。通过 SRE 的 `RoleInitialItems` 发放，服务端能在清醒试剂换职时收回本人的原职业装备。不要在 `onAssigned` 重复发放或按物品种类删除同款自购物品。赏金猎人常驻夜视和普通透视的增亮权限分别保留。换职只解除本人职业发放且未被其他来源延长的夜视。

PathsRules 登记灵梦的决斗、吞噬、丘比特和越界免疫以及胜利人数过滤。花花玩偶保护按死亡原因判定。赏金左轮通过开火前事件核对目标。命途不编译依赖牛仔或移植仓，不再声明 Mixin 清单。

PathsPresentation 接入心情、余额、选人面板、姿势和输入锁。吉良使用自定义头像部件处理右键引爆。修改后核对正常点击、右键、座位刷新、死亡和换角清理。

## 5. 已删除功能（勿再去代码库寻找或复活）

- 神社场景（结构文件/建造器/60 秒传送，已改为发放 `SHRINE_DONATION_BOX`）
- 神社语音（Simple Voice Chat `voicechat` entrypoint 已移除）
- 迷迷后台（界面、`/mimi` 指令与状态文件）
- 阿哈赐福（修饰符、头部缩放 Mixin 与转移逻辑）
- 旧 `shipper` 角色（观察隐身与剧情章节）
- 旧 Java 手写 13 方块穿心模型（已替换为 GeckoLib `geo/sheer_heart.geo.json`）
- 旧 `/pigform` 调参界面（指令仅保留已移除提示存根）
