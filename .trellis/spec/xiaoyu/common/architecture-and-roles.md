# `xiaoyu` — Architecture & Roles（Common / Server）

> 目标：让接手的人（或 AI）在改角色前，先知道**入口点在哪、注册契约怎么走、状态往哪存、配置怎么刷新**。细节以源码为准，这里只写「不看源码就会踩」的部分。

---

## 1. 装配：4 个入口点

| 入口点 | 类 | 什么时候跑 | 只许做什么 |
| --- | --- | --- | --- |
| `main` | `net.xiaoyu.addon.XiaoyuAddon` | 双端启动 | 注册事件/命令/物品/实体/音效；**不碰客户端类** |
| `client` | `net.xiaoyu.addon.client.XiaoyuAddonClient` | 客户端 | HUD / 渲染器 / 按键 / 客户端 Mixin 之外的一切客户端注册 |
| `habitrain:role_extensions` | `net.xiaoyu.addon.role.catalog.HabitrainRoleProvider` | 角色注册批次 | 只**声明**：`registrar.add(RoleDefinition)` |
| `preLaunch` | `net.xiaoyu.addon.XiaoyuPrelaunch` | 启动最早期 | 只做 classpath/资源探测，禁任何游戏状态操作 |

**注册红线**：
- 只能用回调参数 `RoleExtensionRegistrar`，**禁止**自己 `RoleExtensionApi.instance().registrar()`，**禁止**直接 `TMMRoles.registerRole(...)`。
- 批次是事务：provider 里**不要 catch** 异常，让整批回滚暴露问题。
- 注册期**零玩法副作用**（不许在注册里挂 tick / 开 Screen / 发网络包）。
- `requiresClient()` 本工程角色都是 `false`（客户端表现自己写，不走 Core 受管 HUD）。

---

## 2. 包结构（`net.xiaoyu.addon`）

| 包 | 职责 | 注意 |
| --- | --- | --- |
| `role.catalog` | 角色定义 + provider + 技能声明 | 一角色一文件；`AddonRoles.registerViaHabitrain()` 是**唯一**注册入口 |
| `role.state` | `SimpleRoleData` 子类 | 只在服务端写；`sync()` 只在重要变更时调 |
| `role.behavior` | 角色机制主体（太渊/游魂/酒狐/荒/倒戈者/重生） | 大文件，改动前先看对应设计文档 |
| `role.action` | 技能实现（准星射线、棋盘放置、变声切换） | 冷却/次数都在这里 |
| `role.config` | 刷新配置 v2（`AddonSpawnInfoConfig`） | 5 份 JSON，见 §5 |
| `block` / `entity` / `item` | 墓碑方块与方块实体、酒狐渲染实体、棋盘方块/实体、蛋糕物品 | 方块实体 `serverTick` 里别做重活 |
| `event` | 事件总线注册（死亡拦截、伤害接管、右键、tick、会话） | `register()` 在 `XiaoyuAddon` 里调一次 |
| `network` | 14 个 C2S/S2C | 见 §6 |
| `admin` / `compat` | 装填终端（两阶段账本）、跨模组兼容桥 | `DispatchTerminalAdmin` 有 revision 冲突检测 |
| `mixin` / `mixin.client` | 22 个公共 Mixin + 14 个客户端 Mixin | `XiaoyuMixinPlugin` 仅在可选语音接口可用时加载 `VoiceIsolationMixin` |

---

## 3. 角色总表（8 个，path 全局唯一）

| path | 名字 | 类 | 阵营 | 刷新 | 一句话机制 |
| --- | --- | --- | --- | --- | --- |
| `xiaoyu:changhong_xian` | 长虹仙 | `EggRole` | 警长（vigilante） | 彩蛋门 + 3000 | 特殊警长：可查身份、警棍/左轮体系 |
| `xiaoyu:yaoji` | 妖姬 | `NormalRole` | 杀手 | -1（必过概率门）/ max 1 | 变身动物、双形态技能 |
| `xiaoyu:youhun` | 游魂 | `NormalRole` | 杀手 | -1 / max 0（不随机） | 太渊的中间形态：附身、读秒、夺舍 |
| `xiaoyu:taiyuan_shangqing` | 太渊上卿 | `NormalRole` | 杀手 | -1 / max 1 | 标记 3 人、远距离附身、里世界、疯魔 |
| `xiaoyu:huang` | 荒 | `EggRole` | 中立定义 + **杀手侧判定** | 彩蛋门 + 2500（≥10 人） | 阵亡即转真杀手侧；驱动「倒戈者」名单 |
| `xiaoyu:gao_xiaodi` | 高小弟 | `EggRole` | 乘客 | 彩蛋门 + 0 | 绑定主人的跟班角色 |
| `xiaoyu:jiuhu` | 酒狐 | `NormalRole` | 乘客 | 5000 / ≥8 人 / max 1 | 绑定主人、喂食好感、五子棋、墓碑重生、变声 |
| `xiaoyu:huang_thrall` | 荒的从属 | `NormalRole` | 中立（`neutral`+`neutralForKiller`） | 0（不出） | **仅保留给回放/存档兼容**，已无 `changeRole` 调用点 |

**已删除**：`HuangThrallSkills` / `HuangThrallRoleData`（2026-12-03 删）；`改变职业为从属` 的代码路径不要复活。

---

## 4. 注册契约（`RoleDefinition` 覆盖不了的东西都在 `roleFactory` 里）

- `RoleDefinition.builder(...)` + `.roleFactory(::buildXxx)`：工厂返回**完整配置**的 `NormalRole`/`EggRole`，声明字段必须与工厂值一致（Core 会再叠一层）。
- 技能：`RoleSkillSpec.of(...)` **一次全量**传入；分两次注册会整体替换掉前一次。
- 商店：重写 `getShopEntries()`；**禁止** `ShopContent.customEntries`（源 Mod 在 `SERVER_STARTED` 会 clear）。
- 默认物品：`getDefaultItems()`；`changeRole` 只发目标职业的默认物品，原版 `TMMRoles.KILLER` 默认物品为空——转普通杀手必须自己 `add(KNIFE)`。
- 彩蛋角色（`EggRole`）：**绝不能**挂 `specialMapRole`，否则 `applySpecialMapRoles` 把 `ROLE_MAX` 写回 `maxSpawn`，彩蛋门失效成「每局必出」。

---

## 5. 刷新配置 v2（`role.config.AddonSpawnInfoConfig`）

- `SCHEMA_VERSION = 2`，维护 5 份文件：`starrailexpress-spawninfo.json`（源 Mod 权威）、`xiaoyu-spawn-values.json`、`xiaoyu-spawninfo-prelaunch.json`、`xiaoyu-spawninfo-full.json`、`xiaoyu-spawn-meta.json`。
- `ensureEntry(id, role)` 幂等：已有手改值不覆盖；`maxSpawn` 语义 = `-1` 不刷、`0` 永不刷、`>=1` 上限。
- 概率语义：`enableChance` 是**万分比**，且摇号是**两层串联**（槽位 + 角色），最终概率 ≈ `(chance/10000)²`；要最终 p 取 `enableChance ≈ 10000×√p`。`-1` = 跳过概率门（必过）。
- 彩蛋门：`players >= 12`（`minPlayerForEggRoles`）且 `random(0..100) <= 15` 才摇号，最终 = `15% × enableChance`。
- 迁移：`migrateLegacyAutoWrittenOnce` 会把老值升级（如 `changhong 7000→3000`、`yaqi 200→-1`、`maxEnabledPlayer 0→-1`），**只在文件缺失/登记标记时跑一次**。
- 手改文件后要 `/tmm:config noellesroles reload`（或游戏重启）；`/noellesroles setmax` 只改当前局，下局会被内存配置覆盖。

---

## 6. 网络包（14 个，全部 `CustomPacketPayload`）

| 方向 | 包 | 用途 / 约束 |
| --- | --- | --- |
| C2S | `TaiyuanPossessC2S` / `TaiyuanDetachC2S` | 附身 / 脱离（`Action.AUTO` 由服务端按状态解释）；服务端重算目标有效性与距离 |
| C2S | `JiuhuBindC2S` | 选定主人；服务端校验「喂过 + 未被占用」 |
| C2S | `YaqiTransformC2SPacket` | 妖姬变身；服务端校验冷却与形态 |
| C2S | `DispatchApplyC2S` | 装填终端提交；带 `revision`，过期返回冲突 |
| S2C | `JiuhuMasterS2C` | 主人头像/好感广播 |
| S2C | `TraitorListS2C` | 倒戈者名单（开局清空、换局重发） |
| S2C | `TaiyuanFxS2C` / `TaiyuanWatchS2C` / `FalseRealmFxS2C` | 特效/观战/里世界视觉 |
| S2C | `DispatchSnapshotS2C` | 终端快照 + revision |
| S2C | `DisguiseNameS2C` / `SkinClearS2C` / `YaqiAnimalSyncPayload` | 假名、皮肤回滚、动物形态同步 |

约束：C2S 一律服务端主线程处理 + 校验发送者存活/角色/距离/冷却；S2C 只发给「有资格知道」的玩家（旁观者看不到身份类包）。

---

## 7. 命令与配置

- `/xiaoyu ...`：`spawn reload`、`spawn <role>`（刷新诊断）、`jiuhu voice <1-5|off>`、`bow` 等调试子命令（权限 2）。
- 配置文件：`config/xiaoyu-spawn*.json`（见 §5）、`config/starrailexpress-spawninfo.json`（源 Mod）。
- 诊断日志统一前缀 `[xiaoyu]`；开局会打印角色注册回执与刷新诊断，排障先 grep 这个前缀。

---

## 8. 改角色前的自检

1. 新角色有没有走 `HabitrainRoleProvider` + `roleFactory`？有没有在 `AddonRoles.registerViaHabitrain()` 里按序调用？
2. 技能是不是**一次全量**传的？商店是不是覆写 `getShopEntries()`？默认物品是否覆盖了「转职后要发刀」的情况？
3. 刷新条目有没有 `ensureEntry` 幂等补写？彩蛋角色有没有误挂 `specialMapRole`？
4. 中英文案键是否齐全（`announcement.star.role.*` / `info.screen.roleid.*` / `skill.xiaoyu.*`）？
5. 有没有在注册期做副作用（tick / 发包 / 开屏）？
