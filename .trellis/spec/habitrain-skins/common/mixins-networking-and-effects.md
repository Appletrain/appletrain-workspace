# Mixins, Networking & Server Effects (`habitrain-skins`)

> 源码依据：`mods/habitrain-skins/src/main/resources/habitrain_skins*.mixins.json`、`src/main/java/com/mike/habitrainskins/{mixin,network,effect,command}/**`、`tools/verify-{release,pistol}-mixins.gradle`。

---

## 1. Mixin 清单与优先级契约（共 21 个）

- **`habitrain_skins.mixins.json`（`"required": true`，2 个公共 `@Pseudo` 上游钩子）**：
  1. `AstralKillMixin` → `@Pseudo` `io.wifi.starrailexpress.game.GameUtils`（`remap = false`）：`@Inject("recordPlayerKill", HEAD)` 同时驱动 `EmeraldClawHit.confirmed(...)` 与 `AstralWandEvents.killed(...)`（仅在 `actuallyDead` 且 `reason` 匹配 `knife_stab` 时触发）。
  2. `BaguetteHitMixin` → `@Pseudo` `io.wifi.starrailexpress.game.GameUtils`（`remap = false`）：`@Inject("killPlayer(Lnet/minecraft/world/entity/player/Player;ZLnet/minecraft/world/entity/player/Player;Lnet/minecraft/resources/ResourceLocation;)V", HEAD, remap = true)` —— **方法级必须显式 `remap = true`** 让 Loom 重映射原版参数类型。
- **`habitrain_skins.client.mixins.json`（`"required": false`，19 个客户端 Mixin）**：
  - **3 个 `@Pseudo` 上游 Mixin（`remap = false`）**：
    - `HatEquipmentApiInvoker` → `io.wifi.starrailexpress.hat.HatEquipmentApi`（`@Invoker("isConcealedByFixedSkin")`）
    - `PistolShotPayloadAccessor` → `io.wifi.starrailexpress.network.original.ShootMuzzleS2CPayload`（`@Accessor("shooterId")`）
    - `UspVanillaFlashMixin` → `RevolverItem` / `StandardRevolverItem` / `DerringerItem`（`spawnHandParticle`，`require = 0`）
  - **16 个原版 / Lottery 客户端 Mixin**：
    - 物品渲染接管：`BaguetteItemRendererMixin`（`ItemRenderer`, `priority = 840`）、`AstralItemRendererMixin`（`ItemRenderer`, `priority = 850`）
    - 第一人称持握：`UspItemInHandMixin` / `McsKnifeItemInHandMixin`（`ItemInHandRenderer`, `priority = 850`）
    - 手枪封包与音效：`PistolClientPacketListenerMixin`（`ClientCommonPacketListenerImpl`, **`priority = 900`**，必须早于 Fabric 可取消的 `onCustomPayload`，切回渲染线程前复核 `client.getConnection() == listener`）、`PistolSoundManagerMixin`（`SoundManager`）
    - 帽子与背饰：`CustomHeadLayerMixin`（`CustomHeadLayer`）、`ElytraBackLayerMixin`（`BackSkinLayer`，只 `translate(0,0,0.125F)` 不叠加躯干变换）、`ElytraBackCapeMixin`（`CapeLayer`）
    - 镜头与 FirstPerson 兼容：`ClawCameraMixin`（`Camera`，含私有内部类 `UpstreamCameraPrefs` 读取 SRE `disableScreenShake`）、`ClawFirstPersonViewMixin`（`PlayerRenderer`）、`FirstPersonBodyArmsMixin`（`PlayerModel`, `priority = 3000`）、`FirstPersonBodyItemsMixin`、`FirstPersonBodyArmorMixin`
    - 衣柜预览去晃动：`SkinWardrobeScreenMixin`、`SkinAnimationBobMixin`（`SkinAnimationModels$AnimatedItemTransform`）

---

## 2. 高危 Mixin 红线（Wrong vs Correct）

1. **`CustomHeadLayerMixin` 禁止在 `render` HEAD 直接取消**：
   - **Wrong**：`@Inject("render", HEAD, cancellable = true)` 直接 `ci.cancel()` 会跳过 `pose.popPose()`，破坏后续所有实体渲染矩阵。
   - **Correct**：使用 MixinExtras `@WrapOperation` 仅包裹 `ItemInHandRenderer#renderItem(...)` 单次调用，保留外层 `pushPose/popPose` 配对。
2. **`@Pseudo` 目标方法签名含原版类型时必加 `remap = true`**：
   - 改动后必须用 `./gradlew -I tools/verify-release-mixins.gradle build --no-daemon` 核验生产 Intermediary JAR 不残留 `Lnet/minecraft/world/`。
3. **受管 Mixin 包纯净**：业务逻辑一律放在 `client/*`、`effect/*`、`network/*`，Mixin 包仅留 `@Mixin` 类与 `@Accessor`/`@Invoker` 接口。

---

## 3. 纯 S2C 服务端权威网络与同 Tick 去重命中特效

本模组**零 C2S 封包**；所有他人可见的同步与命中演出均由服务端权威驱动，发送前检查 `ServerPlayNetworking.canSend`：

| 载荷 ID | 定义类 | 核心契约 |
| --- | --- | --- |
| `habitrain_skins:hat_visibility` | `network/HatVisibility.SyncPayload` | 每 5 tick 差量检测 `HabiSkinPlayerApi.equipped(uuid, "hat")` 变化才广播；`JOIN` 经 `server.execute` 延迟发快照（假玩家安全）；`DISCONNECT` 清理并播空串；`SERVER_STOPPED` 清空 |
| `habitrain_skins:astral_wand_kill` | `network/AstralWandEvents.KillPayload` | 仅由服务端 `AstralKillMixin` 确认 `knife_stab` 击杀触发，广播给同维度 96 格内支持该通道的玩家 |

- **`effect/BaguetteEffects`**：监听 `AFTER_DAMAGE` / `AFTER_DEATH` 与 `BaguetteHitMixin`（`bat_hit`），仅直接近战 `PLAYER_ATTACK` 生效，按攻击者 `gameTime` 同 tick 去重（`LAST_HIT`），喷发 10 枚 `bread_crumb`。
- **`effect/EmeraldClawHit`**：监听 `AFTER_DAMAGE` / `AFTER_DEATH` 与 `AstralKillMixin`（`knife_stab`），按受击者 `UUID + gameTime` 同 tick 去重（`RECENT`），32 格内喷发 4 层粒子（含精准初速度 `emerald_shard`）。
- **`effect/BlackHoleImpact`**：挂 `SkinEffects.registerImpact` 抑制原版爆炸粒子，仅发 1 枚 `black_hole_core` 导演粒子，通过 `context.schedule(RELEASE_DELAY_TICKS, ...)` 定时触发释放音效。

---

## 4. 只读调试指令（`HabitrainSkinsCommand`）

- `/habitrain_skins list | stats | own | model <type> <id> [in_hand]`（纯只读查询；皮肤解锁/撤销/重放入口点统一归 `habitrain-lottery` 的 `/hlt skins ...`）。
