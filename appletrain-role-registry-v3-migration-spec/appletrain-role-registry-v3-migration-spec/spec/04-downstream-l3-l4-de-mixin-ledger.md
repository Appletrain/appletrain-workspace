# 04. 下游 L3/L4 十仓逐项迁移台账（18 个残留 Mixin + 99 处反射清零清单）

基于 2026-12-19 对 `Appletrain` 组织全部 10 个公开下游仓库 `HEAD` 代码的实测审计，本台账列出每个仓库当前的注册写法、残留 Mixin、反射调用点与 AccessWidener，并给出精确到类的 v3 替换方案。

---

## 1. 全景审计与目标基线总表

| 仓库名（分支） | `mod_id` | 现有注册方式 | 现有生产 Mixin | 现有反射点 | 现有 `.EVENT.register` | v3 迁移目标状态 |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| `Bing` (`main`) | `b_js` | `fromRole(BingSuikaRole)` | **0** | 0 | 3 | **0 Mixin**：转 JSON + `sre:role_bootstrap`，修复跨模组翻译键 |
| `Paths-Role-Addon` (`main`) | `pathsrole` | `fromRole`（6 角色） | **0** | 17（可选 3D 皮肤兼容） | 91 | **0 Mixin**：6 角色转 JSON，91 处全局事件收拢至角色生命周期钩子 |
| `vanilla-override` (`main`) | `vanilla_override` | v2 `RoleReplacement` / `RolePatch` | **0** | 0 | 9 | **0 Mixin**：转为 `load_mode: "merge"` / `"replace"` 高优先级内置数据包 |
| `CheeseRolePack` (`master`) | `cheeserolepack` | `fromRole`（3 角色） | **1**（客户端） | 0 | 23 | **0 Mixin**：用 `sre:voice_and_audio_rule` 替换 `@Pseudo` 背景音 Mixin |
| `habi-role-port` (`main`) | `habi_role_port` | v2 `builder`（12+ 角色） | **1**（通用） | 0 | 42 | **0 Mixin**：用 `sre:interaction_audit` 钓鱼钩子替换 `AnglerFishingMixin` |
| `Train-double-kghua` (`main`) | `western_cowboy` | v2 `builder`（Warden 等） | **3**（客户端） | 42 | 75 | **0 角色 Mixin / 0 核心反射**：替换 3 个渲染/相机 Mixin、42 处反射及 `ItemCooldowns` AW |
| `Train-Military-Technology-Invasion-DLC` (`main`) | `qihai` | v2 `builder`（7+ 角色） | **4**（3 通用 + 1 客户端） | 3 | 86 | **0 Mixin / 0 反射**：替换双身份锁 Mixin、假人存档 Mixin、图鉴过滤 Mixin 及 `ItemCooldowns` AW |
| `fengliang` (`main`) | `fengliang` | v2 `builder`（12 角色） | **4**（3 通用 + 1 兼容） | 35 | 62 | **0 角色 Mixin / 0 核心反射**：替换冷却/交互/风弹 Mixin 与 35 处语音反射及 `ItemCooldowns` AW |
| `habitrain-skins` (`main`) | `habitrain_skins` | `habitrain_lottery_skins` | **1**（客户端） | 1 | 2 | 饰品相机震动接入统一客户端 `CameraImpulseApi` |
| `More-miscellaneous-modifications-for-the-Train` (`main`) | `habitrain_lottery` | 抽奖与皮肤基础库 | **4**（客户端渲染库） | 1 | 19 | L3 皮肤渲染底层库（非角色包），仅移除 `MatchReplayTableBridge` 反射 |

---

## 2. 残留角色 Mixin 逐个拔除作战表

### 2.1 `Train-Military-Technology-Invasion-DLC` (`qihai`) — 拔除全部 4 个 Mixin
1. **`LastHopeRoleChangeApiLockMixin`**（注入 `RoleChangeServiceImpl#{transform,assign,remove}`）与 **`LastHopeRoleChangeLockMixin`**（注入 `RoleUtils#changeRole`）：
   - **拔除动作**：L1 将 `RoleUtils.changeRole` 改为直接调用 `RoleChangeService`；`qihai` 在 `data/qihai/sre_roles/last_hope.json` 中声明 `"starrailexpress:role_change_policy": { "locked_while_alive": true }`，直接删除这两个 Mixin 类。
2. **`HideUnfinishedRolesIntroMixin`**（`priority=500` 注入 `RoleIntroduceScreen#refreshFilter`）：
   - **拔除动作**：未完工角色在各自 JSON 中设置 `"starrailexpress:catalog_visibility": { "show_in_introduce_screen": false, "required_config_flag": "qihai.dev_roles" }`，删除该客户端 Mixin。
3. **`PlayerListTrainingDummyMixin`**（注入 `PlayerList#{load,save}`）：
   - **拔除动作**：改用 `RoleActionContext#spawnTransientDummy(...)`（L1 原生支持带 `TransientDummyMarker` 的实体跳过 `PlayerList` 存档落盘并在加载时修正坐标），删除该 Mixin。
4. **附加清理**：
   - 删除 `qihai.accesswidener` 中针对 `ItemCooldowns` 的拓宽条目，改用 `RoleActionContext` 冷却接口；
   - 删除反射探测 `RoleCompatibilityProfile.Builder` 的 3 处兼容胶水代码；
   - 将 `gradle.properties` 中的 `loader_version=0.19.3` 与工作区其余仓库对齐为统一基线（如 `0.18.2+`）。

### 2.2 `fengliang` — 拔除角色 Mixin 与 35 处语音反射
1. **`ItemCooldownsMixin`**（`@WrapMethod` 注入 `ItemCooldowns#addCooldown` 实现怯懦者/镇静剂 `0.5x` 枪械冷却）：
   - **拔除动作**：在对应角色 JSON 中声明 `"starrailexpress:cooldown_rule": { "modifiers": [{ "item_tag": "starrailexpress:guns", "multiplier": 0.5 }] }`（若为镇静剂临时 Buff，通过 `RoleActionContext#addTemporaryCooldownModifier(...)` 施加），同步删除 `fengliang.accesswidener` 中的 `ItemCooldowns` / `ServerItemCooldowns.player` 拓宽。
2. **`PerformerInteractionMixin`**（`@WrapMethod` 注入 `ServerPlayerGameMode#{useItem,useItemOn}` 录制使用前 `stack.copy()` 并跳过 `FakePlayer`）：
   - **拔除动作**：在 `data/fengliang/sre_roles/performer.json` 中启用 `"starrailexpress:interaction_audit": { "capture_accepted_item_use": true, "ignore_fake_players": true, "on_accepted_use_handler": "fengliang:performer_record" }`，删除该 Mixin。
3. **`WindChargeCenterKnockbackMixin`**（注入 `Explosion#{explode,finalizeExplosion}` 推动中心静止掉落物）：
   - **拔除动作**：下沉为 L1 投射物/爆炸公共开关或风弹专属实体行为钩子，从角色包 `mixins.json` 移除。
4. **`ReplayVoiceGameModeMixin` 与 35 处 `TrainVoicePlugin.SERVER_API` 反射**：
   - **拔除动作**：L1/L2 正式公开 `RoleVoiceService`（提供创建修女/加密语音频道、旁观者回放静音与 `EntitySound -> LocationalSound` 转换策略），`fengliang` 改为直接调用编译期强类型接口，清零全部 35 处反射，并修正 GitHub 仓库简介中残留的 `（noellesroles）` 误导描述。

### 2.3 `Train-double-kghua` (`western_cowboy`) — 拔除 3 个客户端 Mixin 与 42 处反射
1. **`WardenCameraMixin`**（注入 `Camera#setup` 实现 155 Tick 共鸣镜头剪切）：
   - **拔除动作**：L1 客户端暴露 `ClientCameraCutRegistry`（内置遵守 `ClientCosmetics.disableScreenShake()` 与 `F6` 低动效开关），`western_cowboy` 在 `sre:role_client_bootstrap` 注册 `western_cowboy:warden_resonance_cut`，同时 `habitrain-skins` 的 `ClawCameraMixin` 也一并迁入该接口。
2. **`WardenShriekerRenderMixin`**（注入 `DisplayRenderer#render` 实现 `BlockDisplay` 仅拥有者可见）：
   - **拔除动作**：L1 在实体同步或客户端 `DisplayRenderer` 单点适配器中支持标准实体可见性标签（`OwnerOnlyRenderComponent`），`western_cowboy` 仅需为尖啸体实体打上该组件标签。
3. **`YuebingThrownItemMixin`**（注入 `ThrownItemRenderer#render` 替换飞行手雷模型为烘焙动画）：
   - **拔除动作**：接入 L3 `habitrain_lottery` Skin API v3 的飞行投射物渲染挂点（`ProjectileSkinRendererRegistry`），不在角色扩展仓直接注入原版 `ThrownItemRenderer`。
4. **42 处反射与 `ItemCooldowns` AccessWidener 清理**：
   - 在 L1 `SREPlayerShopComponent` 与游戏计时器类上暴露正式只读/受控公共 API，清零 `western_cowboy` 内的 42 处 `getDeclaredField` / `setAccessible(true)` 反射调用，并移除 `western_cowboy.accesswidener` 中的 `ItemCooldowns` 拓宽。

### 2.4 `CheeseRolePack` — 拔除静默失效的 `@Pseudo` Mixin
1. **`RatatouillePsychoDroneMixin`**（`@Pseudo, require=0` 注入 `BackgroundAmbience#tryStarting` 屏蔽 Better Gangster 发疯背景音）：
   - **拔除动作**：在 `data/cheeserolepack/sre_roles/better_gangster.json` 中配置 `"starrailexpress:voice_and_audio_rule": { "suppress_ambience_ids": ["wathe:ambient.psycho_drone"] }`，并将 3 个角色从 `RoleDefinition.fromRole` 升级为数据包 JSON，彻底告别 `ratatouille` 改名后无报错失效的隐患。

### 2.5 `habi-role-port` — 拔除高优先级钓鱼 Mixin
1. **`AnglerFishingMixin`**（`priority=1500` 注入 `FishingHook#retrieve` 并 `@Shadow int nibble`）：
   - **拔除动作**：L1 在 `FishingHook` 单点适配器中暴露 `FishingRetrieveContext`（含 `hasNibble()` 与自定义收竿返回值覆盖），`habi_role_port:angler` 在 JSON 中绑定 `"on_fishing_retrieve_handler": "habi_role_port:angler_retrieve"`，删除该 Mixin。

### 2.6 `Bing`、`Paths-Role-Addon`、`vanilla-override` — 统一契约收尾
- **`Bing` (`b_js`)**：将 `BingSuikaRole` 转为 `data/b_js/sre_roles/suika.json`；把借用的外部翻译键 `skill.noellesroles.suika.big` / `small` 迁回自身命名空间 `skill.b_js.suika.big` / `small`，并同步修正 `SuikaRoleProvider` 中过时的 `Shift + V` 注释（实际为 `Left Shift + G`）。
- **`Paths-Role-Addon` (`pathsrole`)**：将 6 个角色从 `fromRole` 迁为 JSON，把 91 处全局 `.EVENT.register(` 按角色归属改写为 `RoleSkillHandler` / 组件回调（仅在玩家当前身份匹配该角色时由引擎定向分发，大幅降低每 Tick 全局遍历开销）。
- **`vanilla-override`**：将 `VanillaModifyDefinitions.java` 中的属性覆写迁为 `load_mode: "merge"` 数据包文件；保留其优秀的 `ProductionBoundaryTest.java` 字节码检测测试，并抽取到 `appletrain-workspace` 公共测试模板中供全部 L3/L4 角色包复用。
