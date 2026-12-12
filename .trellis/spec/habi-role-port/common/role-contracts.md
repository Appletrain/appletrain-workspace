# Role Contracts, Mixins & Guard Tests (`habi-role-port`)

> 源码依据：`mods/habi-role-port/src/main/java/com/habi/roleport/role/{PortRoles.java,catalog/*,shop/PortShops.java,component/*,event/*}`、`src/main/java/com/habi/roleport/mixin/*`、`src/test/java/com/habi/roleport/**`。

---

## 1. AI 移植与修改红线（门禁 #1 & #3）

1. **先查表再写代码**：修改任何角色的商店、价格、冷却、加减时、禁物品或胜负条件前，必须先核对下方「核心角色机制与数值契约表」。
2. **语义冲突必须停下来问**：若口头需求、历史提交或旧版设计出现冲突（例如“常驻消音器开关 vs 一次性消耗弹药”、“消化加时 +60s vs 刀杀加时 +30s”），**禁止擅自脑补或把两套机制缝合在同一份代码中**；必须先向维护者确认后再改。
3. **代码 + 多语言 + 删死代码原子闭环**：凡修改或删除一条机制，**必须在同一次提交中**同步更新 `zh_cn.json` 与 `en_us.json` 的角色介绍/物品 Lore/提示文案，彻底删除废弃代码路径与废弃翻译键，并补齐/更新契约单测与本表。

---

## 2. 核心角色机制与数值契约表

### 2.1 高优先级回归锁定角色

| 角色 ID | 中文名 | 阵营 | 核心机制与数值契约（禁止漂移） | 商店与禁令契约 | 守卫测试 |
| --- | --- | :---: | --- | --- | --- |
| `habi_role_port:corrupt_cop` | 黑警 | 中立 | 开局自带左轮，2 倍冲刺体力；**消音器为常驻可装卸附件**：购买后默认装上，开枪**不消耗次数**；装上态静音扳机声与枪声、屏蔽枪口火光包（`ShootMuzzleS2CPayload`）与弹道，同时保留开枪后冷却 | 仅 3 项：乘务员钥匙 `20g`、常驻消音器 `250g`（单局限购 1 次，`!isSuppressorOwned()`）、切换消音器 `0g`（已购买后免费装/卸）。**全链路禁手铐**：商店无手铐、无空手拆铐收进背包事件、`cantPickupItem`/`onPickUpItem` 禁拾取、`CorruptCopHandcuffBlockMixin` 拦截 `use`/`interactLivingEntity` | `RoleContractsTest` |
| `habi_role_port:taotie` | 饕餮 | 中立 | 吞噬者，无限体力；**游戏加时唯一触发条件为「消化淘汰」**（`deathReason.equals(TaotieHandler.DIGESTED_REASON)` 即 `habi_role_port:digested`），固定 `+60s`（`TaotieHandler.DIGESTION_TIME_BONUS_TICKS = 1200`）。**明文禁止**：刀杀加时、直接击杀加时、`+30s`、语音频道人数轮询加时（已彻底移除旧方法与 7 个死翻译键） | 商店仅 1 项：乘务员钥匙 `20g` | `RoleContractsTest` |

### 2.2 其余 10 个移植角色速查

| 角色 ID | 中文名 | 关键商店 / 绑定契约（以当前源码为准） |
| --- | --- | --- |
| `habi_role_port:shadow_guard` | 暗影守卫 | 独立角色组件 `habi_role_port:shadow_guard`，仅熄灯期间免盲/夜视并发放击退 II 木锄 |
| `habi_role_port:angler` | 垂钓者 | 商店：木/银/金钓竿（`110g` / `220g` / `330g`，附魔饵钓 II，统一耐久 1）；奖池严格对齐 v4.3.0（木竿 7 项纯辅助、银竿 8 项、金竿 5 项） |
| `habi_role_port:instant_killer` | 瞬杀者 | 背包瞬移 `100g`/次、整局固定 `3` 次上限（对齐 v4.3.0，击杀不加次数）；商店：巫毒刀 `130g`、撬棍 `30g`、闪光弹 `50g`、开锁器 `75g`、手雷 `330g`、停电 `200g` |
| `habi_role_port:ant_man` | 蚁人 | 独立角色组件 `habi_role_port:ant_man`（8 格巨大化 1.35x / 自身缩小 0.55x，持续 45s，CD 90s） |
| `habi_role_port:dreamer` | 梦者 | 商店仅 2 项（对齐 v4.3.0）：随机护盾 `50g`（单局限购 1 次）、清醒试剂 `200g`（手持每 2s 触发 7 格梦境吸入提示光环；已移除痊愈试剂）；保留梦者死亡继承 |
| `habi_role_port:vampire` | 德古拉 | 中立池上限 1；与范海辛通过 `RoleAssignmentManager.addOccupationRole` 伴生绑定（**禁止**用 `addTwoWayOpposingRole`）；初拥 CD `60s`，定身 3s 使用 `MOVE_BANED`/`USED_BANED` 并禁丢弃物品；免疫手铐由 `VampireHandcuffImmunityMixin` 实现 |
| `habi_role_port:werewolf` | 范海辛 | **随机池上限必须为 `0`**（`Harpymodloader.setRoleMaximum(..., 0)`），仅作为德古拉伴生角色展开；100 格标记受 `hasLineOfSight` 视线遮挡约束 |
| `habi_role_port:blood_servant` | 血仆 | 转化时清背包送 3 耐久真刀并保留金币；商店：一次性刀 `150g`（耐久 1）、开锁器 `100g` |
| `habi_role_port:port_silencer` | 沉默者 | 独立角色组件 `habi_role_port:port_silencer`；一段 3 格标记起算 30s CD，二段 60s 静语立即清空真实 SAN 并通过 `SilencedMoodMixin` 全程锁死 0 心情且损失翻倍 |
| `habi_role_port:kidnapper` | 绑匪 | 商店：刀 `105g`、开锁器 `80g`、撬棍 `35g`、停电 `100g`、狂暴 `400g`、迷药手帕 `120g`、手雷 `330g`（赎金 `200g` / 救人费上限 `80g`） |

---

## 3. Mixin 红线与守卫套件

- **`habi_role_port.mixins.json`**：`injectors.defaultRequire` **必须为 `1`**（由 `validateResources` 强校验），避免上游 SRE 升级后注入静默失效。
- **零 `@Redirect` / 零 `ordinal =` 红线**：
  - `CorruptCopGunSuppressorMixin` 已改为 MixinExtras `@WrapOperation` 按语义匹配 `TMMSounds.ITEM_REVOLVER_CLICK` / `TMMSounds.ITEM_REVOLVER_SHOOT` 与 `ShootMuzzleS2CPayload`；**禁止**在 `habi-role-port` 重新引入 `@Redirect`（由 `RoleContractsTest` 与顶层 `scripts/check-upgrade-hotspots.py` 双重门禁守卫）。
  - 注意：`CorruptCopGunSuppressorMixin` 虽位于 `@Mixin(value = GunShootPayload.Receiver.class, remap = false)`，但其拦截的 `Level.playSound` 为原版 MC 方法，每次构建后应确认成品 JAR 中目标已正确重映射至 intermediary。
- **JUnit 5 守卫测试（5 套）**：
  - `RoleContractsTest`：锁定饕餮仅消化 `+60s`（零刀杀/语音死代码与死翻译键）、黑警常驻消音器开关与 NBT 往返、黑警四重禁手铐与零 `@Redirect`。
  - `ResourceAndTranslationTest`：语言文件完整度、无 BOM、占位符与翻译键校验。
  - `ForeignRoleCleanupTest`：防止外来模组重复注册同名角色导致任务书双份。
  - `RoundTaskSchedulerTest`：回合调度任务清理与隔离。
  - `VoiceRoutingTest`：语音分流路由契约。
