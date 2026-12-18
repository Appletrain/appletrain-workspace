# Client Rendering, Animations & State Isolation (`habitrain-skins`)

> 源码依据：`mods/habitrain-skins/src/main/java/com/mike/habitrainskins/client/`、`src/main/resources/assets/habitrain_skins/motion/`、`docs/emerald-claw-animation.md`。

---

## 1. 客户端子系统布局（`com.mike.habitrainskins.client`）

- **内置资源包**：`HabitrainSkinsClient` 注册 `habitrain_skins:mipmap_fix`（`ALWAYS_ENABLED`）修复高分贴图 mipmap。
- **独立网格渲染分发（`StandaloneMeshRenderDispatcher`）**：通过 Fabric WrapperBakedModel 解包 Continuity `WrapperBakedModel` 与 `SkinAnimationModels$AnimatedBakedModel`（上限 16 层防循环），通过 `RenderType.entityCutoutNoCull` 直绘 `AwpBackModels` 与 `UspPistolModels`，避免高分武器/瞄准镜图集塞爆 `blocks.png-atlas`。
- **武器与背饰子系统**：
  - `client/motion/`：`MotionProfile` / `MotionProfiles`（监听 `CLIENT_RESOURCES` 热重载 + 原子 `revision` 驱动时间轴缓存失效）
  - `client/claw/`：翠影爪刃（`ClawTimeline`、`ClawKeyframes`、`ClawArmPose`、`ClawMeshModel`、`ClawRenderer`、`ClawPlayerAnimation` priority `895`、`ClawAnimation`、`ClawShardParticle`）
  - `client/wand/`：苍星织梦（4 部件渲染、`WandTimeline`、`WandMagicGeometry`、`AstralWandPlayerAnimation`）
  - `client/knife/`：MCS2 匕首（`McsKnifeRig`、`McsKnifeTimeline`、`McsKnifeThirdPersonPose`、`McsKnifePlayerAnimation`）
  - `client/usp/` & `client/pistol/`：USP-S 与沙漠之鹰共用骨骼/动画/枪声运行时（`UspRig`、`UspAnimation`、`UspRenderer`、`UspGunshotSound`）
  - `client/hat/` & `client/spring/`：`HatClientState`、`HatAppearanceResolver`、`HatDisplayPolicy`、`HatRenderBuffers`、`HatPlayerLayer`、`SpringHatPhysics`、`SpringHatGeometry`、`SpringHatRenderer`
  - `client/back/` & `client/baguette/`：`AwpBackModels`、`BaguetteModels`、`BaguetteClient`、`CrumbBudget`

---

## 2. 双视角动画与 `MotionProfile` 契约

1. **纯数学与 OpenGL 解耦**：`*Timeline`、`*Keyframes`、`*ArmPose`、`*Rig`、`*Policy`、`PoseMath`（安全 ZYX 欧拉提取）零 OpenGL 依赖，可在纯 JUnit 中完整验证。
2. **热重载 `MotionProfile` 强校验**：
   - 路径：`assets/habitrain_skins/motion/emerald_claw.json`（固定 **18 通道**）与 `astral_wand.json`（固定 **15 通道**）。
   - `format == 1`；每轨 `1..4096` 关键帧；`tick` 有限、在 `[0, 24000]` 且严格递增；通道数精确匹配；使用二分查找 + 单调三次 Hermite 插值；重载遇非法 JSON 报错并**保留上一次可用姿态**。
   - **时间单位铁律**：`motion/*.json` 单位是 **tick（20 tick = 1 s）**；`geometry/{usp_s,deagle,t_knife,ct_knife}.json` 的 `animations` 单位是 **秒（seconds）**——严禁混用。

---

## 3. 帽子外观解析、隐身透明与弹簧物理

1. **统一决策链（`HatAppearanceResolver` + `HatDisplayPolicy`，顺序不可颠倒）**：
   1. `WardrobePreviewMotion.rendering()` 为真时：仅在物理头部槽绘制预览底物，绝不叠加虚拟帽子。
   2. 命中 `viewer == null || hideAllHats || (showOwnHatOnly && !subject.equals(viewer)) || entity.isInvisibleTo(viewer) || entity.isSpectator() || concealed`（`ModEffects.DISGUISE` / `HatEquipmentApi.isConcealedByFixedSkin`）即返回 `HIDDEN`。
   3. 仅可见时才通过 `HatEquipmentApi.resolveDisplayedOwnerUuid(player)` 解析伪装/洗牌/易容/变形/夺舍后的显示拥有者；**替换目标无帽子则隐藏，绝不回退佩戴者本人帽子防泄露身份**。
   4. 对观察者可见的普通隐身玩家以 `opacity = 0.15F` 经 `HatRenderBuffers` 半透明绘制。
2. **弹簧帽物理铁律（`SpringHatPhysics`）**：
   - 半隐式欧拉阻尼谐振子（`OMEGA = 18`、`ZETA = 0.26`、`GRAVITY = 8`、`MAX_OFFSET = 0.24`、`LIMIT_STIFFNESS = 2400`、`MAX_STEP_SECONDS = 0.004`、`MAX_SUBSTEPS = 8`）。
   - **必须在 `END_CLIENT_TICK` 按世界坐标积分，绝不可在渲染回调里积分**。
   - **`TELEPORT_DISTANCE = 4.0F` 不可随意调小**（列车高速行驶时每 tick 位移 1–2 格）；修改物理常量须同步更新 `tools/preview_spring_hat.py`。

---

## 4. 枪声替换、FirstPerson 兼容与双端同 JVM 隔离

- **枪声替换（`UspGunshotSound`）**：仅拦截 SRE/TMM/Wathe 的 `item.revolver.shoot`；先在 2 格内按眼位距离锁定真实射手，再查 `SkinSounds.isEnabled`；`SoundManager#play(HEAD)` 读取音量/音调前必须先 `sound.resolve(manager)`；本地用立体声、他人用单声道 `_3p`。
- **手枪动画（`UspAnimation`）**：纯视觉状态机，绑 `key.habitrain_skins.pistol_inspect`（`I`）与 `pistol_reload`（`R`）；装有 SRE 时由 `ClientWeaponEffectEvents.SHOT` 权威 `ShootMuzzleS2CPayload` 触发；衣柜预览走 `SkinPreviewContext` 隔离。
- **FirstPerson Model 兼容（`FirstPersonModelCompat`）**：反射探测 `firstperson` 模组，由 `PlayerPoseRenderRegistry + PlayerLayerEvents` 屏蔽第一人称身体通道重复双臂与手持物。
- **可选上游隔离**：新增客户端访问 `starrailexpress` 符号时，参照 `McsKnifeAnimation$UpstreamCharge` 用静态内部类隔离在 `FabricLoader.getInstance().isModLoaded("starrailexpress")` 之后。
- **双端同 JVM 隔离铁律**：全部客户端按玩家/实体状态缓存（`HatClientState`、`SpringHatPhysics`、`UspAnimation`、`McsKnifeAnimation`、`ClawAnimation`、`AstralWandAnimation`、`BaguetteClient`）必须在 `DISCONNECT` 与世界切换时清空；**严禁**客户端断线回调清空服务端静态表（`HatVisibility`、`BaguetteEffects`、`EmeraldClawHit` 由 `SERVER_STOPPED` 独立清理）。
