# 渲染入口、联网与服务端特效

## 1. 生产客户端入口

- 仅保留原版 Camera 的 ClawCameraMixin，入口为 setup 尾部。第一人称镜头微动服从 SRE 的关闭抖动选项。预览专用的五个 Mixin 由工作台独立装配。
- SkinRenderBindings 在客户端初始化时注册到 Lottery 1.3.0 的 CustomSkinRenderPipeline。武器使用 type/id 唯一键，重复键会被拒绝。手持、物品和网格按第一个成功绘制的监听器决定归属，无匹配时回退原版。
- HOLDER 以 try/finally 恢复嵌套物品绘制的持有者。弹簧帽通过 HEAD 接入 SRE 的单次 renderItem 调用，保留外层矩阵配对。Pifu 通过 HIDE_HEAD_ITEM、HIDE_VIRTUAL_HAT、HIDE_BACK 追加隐藏规则。披风隐藏和背部偏移由 SkinVisualAttributes 控制，鞘翅只平移 0.125 格。
- PlayerPoseRenderRegistry 与 PlayerLayerEvents 处理身体偏航、重复手臂、袖子、盔甲和手持物。ClientWeaponEffectEvents.SHOT 在 SRE 收到消息且校验玩家后发出，第一人称与第三人称都触发。SOUND 在 Core 声音适配器执行，FLASH 在 SRE 枪口粒子入口执行。禁止独立拦截网络接收器。

## 2. 服务端权威入口

- HabitrainSkinsMod 监听 PlayerEliminationEvents.BEFORE_STANDARD_REQUEST 来识别法棍接触，监听 AFTER_KILL 来触发爪刃与魔法棒。保留原有伤害钩子、同 tick 去重和服务端发包范围。

## 3. 纯 S2C 服务端权威网络与同 Tick 去重命中特效

本模组**零 C2S 封包**；所有他人可见的同步与命中演出均由服务端权威驱动，发送前检查 `ServerPlayNetworking.canSend`：

| 载荷 ID | 定义类 | 核心契约 |
| --- | --- | --- |
| `habitrain_skins:hat_visibility` | `network/HatVisibility.SyncPayload` | 每 5 tick 差量检测 `HabiSkinPlayerApi.equipped(uuid, "hat")` 变化才广播；`JOIN` 经 `server.execute` 延迟发快照（假玩家安全）；`DISCONNECT` 清理并播空串；`SERVER_STOPPED` 清空 |
| `habitrain_skins:astral_wand_kill` | `network/AstralWandEvents.KillPayload` | 仅由服务端 `AFTER_KILL` 确认 `knife_stab` 击杀触发，广播给同维度 96 格内支持该通道的玩家 |

- **`effect/BaguetteEffects`**：监听 `AFTER_DAMAGE` / `AFTER_DEATH` 与 `BEFORE_STANDARD_REQUEST`（`bat_hit`），仅直接近战 `PLAYER_ATTACK` 生效，按攻击者 `gameTime` 同 tick 去重（`LAST_HIT`），喷发 10 枚 `bread_crumb`。
- **`effect/EmeraldClawHit`**：监听 `AFTER_DAMAGE` / `AFTER_DEATH` 与 `AFTER_KILL`（`knife_stab`），按受击者 `UUID + gameTime` 同 tick 去重（`RECENT`），32 格内喷发 4 层粒子（含精准初速度 `emerald_shard`）。
- **`effect/BlackHoleImpact`**：挂 `SkinEffects.registerImpact` 抑制原版爆炸粒子，仅发 1 枚 `black_hole_core` 导演粒子，通过 `context.schedule(RELEASE_DELAY_TICKS, ...)` 定时触发释放音效。

---

## 4. 只读调试指令（`HabitrainSkinsCommand`）

- `/habitrain_skins list | stats | own | model <type> <id> [in_hand]`（纯只读查询；皮肤解锁/撤销/重放入口点统一归 `habitrain-lottery` 的 `/hlt skins ...`）。
