# `xiaoyu` — Death, Faction & Revive（Common / Server）

> 本文件的「死亡」**一律指阵亡**（官方 `GameUtils.killPlayer` 判死 → `SPECTATOR`），不是原版血量死亡。
> 沾死亡/击杀/复活/胜负/附身/墓碑的改动，先过 §1 的自检，再动代码。

---

## 1. 三条路径（只有这三种）

| 路径 | 谁触发 | 挂什么事件 | 用来做什么 |
| --- | --- | --- | --- |
| **A 官方判死** | 刀右键、枪、警棍、处决、巫毒 → `GameUtils.killPlayer(...)` | `AllowPlayerDeathWithKiller` / `AllowPlayerDeath`（`false` = 不让死）、`OnPlayerDeathWithKiller` / `OnPlayerDeath`（死已成定局） | 拦截、改判、转形态、善后 |
| **B 原版血量伤害** | 左键近战、摔伤、火、范围伤害 | `ServerLivingEntityEvents.ALLOW_DAMAGE` | 免伤、伤害转发、状态判定；**不要在这里判死** |
| **C 被绕过的 `die()`** | 外部插件直接 `player.die(...)` | `@Mixin(ServerPlayer)` 拦 `die` HEAD + `ci.cancel()`（`TaiyuanDeathGuardMixin`） | 兜底，把绕过 A 的死法拉回 A 的效果 |

**禁止**：`player.die` / `setHealth(0)` / `kill()` / `discard()` 当「本局阵亡」；`AFTER_DEATH` 当阵亡回调（永不触发）；`getHealth() <= 0` / `isDeadOrDying()` 判阵亡；在 `ALLOW_DAMAGE` 里判死/转形态。

**顺序（踩过）**：
- `killPlayer` 是**同步触发事件**的 → 先把角色状态改成「已处理」，再调 `killPlayer`，否则事件里读到旧状态会重复触发。
- 护盾扣减发生在 `AllowPlayerDeath*` **之后**、`AfterShieldAllowPlayerDeath*` **之前** → 要「有盾先碎盾再转形态」就挂 **AfterShield** 两个事件，别自己判 `SREArmor`/`SREWeakArmor`/`Psycho`。
- `GameUtils.isPlayerAliveAndSurvival(...)` 把 `SPECTATOR` 当死 → 自己的 `POSSESSING` / `GHOST` / `REALM` 状态必须单独算「活着」（`PossessingAliveCheckMixin` 已经在做）。

---

## 2. 游魂 / 太渊（同角色族，别改串）

- **太渊附身**：`POSSESSING` + `setGameType(SPECTATOR)` + 每 tick 把相机/位置挂到宿主 + `SCALE × 0.45`；**必须**同时有 `PossessingAliveCheckMixin`（算活着）+ 客户端不被当旁观者 + 服务端 `UseEntityCallback`/`AttackEntityCallback` 拒绝作弊包。
- **里世界**：G 主动脱离进入，保持 `ADVENTURE`（**不要**跟着改成旁观），禁击杀/技能/道具（烟雾弹除外）。
- **游魂**：隐身 25 秒（附身期间暂停）；一直不附身 → 阵亡；右键活人/尸体附身 30 秒；宿主阵亡 → 游魂跟着死；**非附身阵亡要先扣完护盾、仍会死才转游魂**（挂 `AfterShieldAllowPlayerDeath*`）；`forceKillPlayer`（会议/冻饿/处决）强制真死，不变游魂。
- **夺舍**：30 秒未被驱逐 → 普通杀手 + 一把刀 + 金币清零 + 继承皮肤；`changeRole(KILLER)` **不发刀**，`usurp` 里 `add(KNIFE)` 那行不能删。

---

## 3. 荒与「倒戈者」——三套口径，动一处要三处一起看

| 口径 | 实现 | 位置 | 当前语义 |
| --- | --- | --- | --- |
| **胜负判定** | `TraitorFactionMixin`（`@WrapMethod` 改写 `SREGameWorldComponent`）：`canIncreaseSurvivingInnocents`→false、`canIncreaseSurvivingKillers`→true、`isKillerTeam(UUID/Player/static)`→true、`isInnocent(...)`→false | `mixin/TraitorFactionMixin.java` | 倒戈者按**杀手侧**结算胜利 |
| **身份展示** | `TraitorDisplayRoleMixin` + `TraitorDisplayRole`（复制原 role，`isInnocent=false`、`canUseKiller=false` → 中立） | `mixin/client/` + `role/behavior/TraitorDisplayRole.java` | 圆桌/HUD 显示**中立**（「杀手中立」） |
| **名单** | `TraitorListS2C` + `Traitors`（静态集合，开局清空） | `network/` + `role/behavior/Traitors.java` | 聊天栏「X 加入杀手侧」 |

**已知不一致（有意保留，2026-12-03 拍板）**：判定走杀手侧、展示走中立——用户明确要「杀手中立」；改判定前先确认展示与名单同步改，否则会出现「名单说中立、结算按杀手」。

其他细节：
- `TraitorXiaoNaoMixin` 改的是 `SRERole#canXiaonao`（**角色级，无玩家参数**）→ 倒戈者这一角色对所有玩家生效，改动前想清楚是否泄漏。
- 荒阵亡后只做三件事：记录 `DIED_THIS_ROUND`、打诊断日志、`GunDropGuard` 补掉枪；**不**改职业/阵营/金币/发刀（2026-12-03 修过反复触发）。

---

## 4. 万业真血（荒换命）

- 触发：`UseEntityCallback` 右键尸体/玩家，要求 coin ≥ 100、目标阵营是好人、距离达标、**同一目标每局一次**（`hasBloodTarget`）。
- 原子性：`REVIVING` 按死者 UUID 加锁 → 先 `addBloodTarget` + `addToBalance(-100)` → 再 `GameUtils.revivePlayer(...)`；revive 抛异常自动退款。**不要**把扣钱放在 revive 之后（复活了没扣钱/重复扣，2026-12 修过）。
- 复活后：清背包、金币清零、给刀+收纳袋+商店货、按「倒戈者」口径挂名单。
- **SRE 5.0.0 的复活限制**：玩家必须站在墓碑 **6 格以内**才能复活（官方后加的限制，不是我们写的）；`revivePlayer` 不满足会失败，UI 要提示「靠近墓碑」。

---

## 5. 酒狐（`xiaoyu:jiuhu`）的死亡与重生

- 阵亡 → 生成墓碑实体（`JiuhuTombstoneEntity`，碰撞箱 0.8×1.2），**不留尸体**；主人可右键墓碑复活（回满血 + 重置背包），消耗品按设计扣。
- 主人阵亡/退服 → 酒狐**真死**、墓碑失效；主人不能换绑（除非主人死/退服）。
- 被蛋糕变成酒狐：清空原职业物品，**只留房间钥匙与信**；金币不动、墓碑功能保留。
- `forceKill`（会议/处决）同样留墓碑（预期行为，2026-11-30 确认）。
- 棋盘方块被破坏/回收 → 结算取消，别让 `GomokuManager` 留下孤儿对局。

---

## 6. 自检四问（回答不了就别写代码）

1. 这次死亡来自 A / B / C 哪条？
2. 我拦的是「判死前」（改判）还是「判死后」（善后）？
3. 目标状态改在 `killPlayer` **之前**还是之后？
4. 非致死伤害（摔一下、被打退）会不会误触发？
