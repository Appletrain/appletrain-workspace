# Architecture & Subsystems (`star-rail-express`)

> 源码依据：`mods/star-rail-express/src/main/resources/fabric.mod.json`、`StarRailExpress.accesswidener`、`src/main/java/io/wifi/starrailexpress/SRE.java`、`CLAUDE.md`、`ai_doc.md`。

---

## 1. 源码布局、Access Widener 与依赖约束

- **契约与实现**　`src/api/java/io/wifi/starrailexpress/contract/` 由 `compileApiJava` 独立编译，只依赖外部类路径。`src/main/java` 和测试可以使用该输出。原有 `io.wifi.starrailexpress.api` 中依赖引擎类型的 `SRERole`、`RoleCatalog`、`RoleSkill` 等仍由主制品提供。打包与下游选型见[构建说明](./build-publish-and-testing.md)。
- **双端边界**　保留 `src/main/resources`、`src/main/generated` 和 `src/test/java`，没有独立的 `src/client/`。客户端专有实现由客户端入口安装。`SREGameTimeComponent.getTime()` 仅在逻辑客户端调用 `BuiltinRoleClientHooks.displayTime`，集成服仍读服务端计时。`SREDlcCodeReviewRegressionTest` 对公共代码做专用服字节码审计。
- **Access Widener**：`src/main/resources/StarRailExpress.accesswidener`（v2 named），放开 `ItemCooldowns`、`AbstractContainerMenu#doClick`、`Inventory#compartments`、`GuiGraphics`、`Gui`、`Camera`、`Screen`/`PauseScreen`、`SkinManager`/`SkullBlockEntity` 缓存、`ClientLevel#getEntities`、`LoadingOverlay`、`ReceivingLevelScreen`、`LevelLoadingScreen`、`FogData` 等。
  - 皮肤缓存清理使用 `SkinManager.skinCache`，音频处理读取 `SoundBuffer.data` 和 `format`。仅对需修改的原版 final 字段（如 `PlayerList.maxPlayers`）分别声明 `accessible field` 和 `mutable field`。
  - 装饰方块通过 `BlockState.useItemOn` 和 `useWithoutItem` 转交交互，传入 `hit.withPosition(behindBlockPos)`，无需扩大 `BlockBehaviour` 访问权限。
- **Loom 注入接口**：`BlockBehaviour$Properties` 注入 `io/wifi/starrailexpress/util/BlockSettingsAdditions`。
- **强制依赖与冲突（`fabric.mod.json`）**：
  - `depends`：`minecraft 1.21.1`、`wathe`、`cloth-config`、`voicechat`、`architectury`、`exposure`、`sre_resource`。
  - `suggests` 仅列 `modmenu`。保留客户端配置入口，专用服应能在未安装 Mod Menu 时完成依赖解析。
  - `provides` 同时声明 `starrailexpress_coin_api`、`noellesroles`、`stupid_express`。发布及回退时与已更名为 `fengliang` 的风凉仓配套操作，避免旧包继续占用 `noellesroles`。
  - `recommends`：`exposure_polaroid`、`sodium >=0.8.2`、`sodium-extra`。
  - `conflicts`：`customskinloader`；`breaks`：`sodiumoptionsapi`、`sodiumextras`、`sodium <0.8.2`。
  - 运行期隐式依赖：`datasync-minecraft`（`0.10.2`，由 `habitrain-core` 显式声明兜底）。

---

## 2. 六大聚合根包与 26 个 Entrypoint

单一 Mod ID `starrailexpress` 内部聚合了 6 个根包（`modPacketVersion = "5.0.0"`）：

| 根包 | Entrypoints | 核心职责 |
| --- | --- | --- |
| `io.wifi.starrailexpress` | `main`: `SRE`；`client`: `SREClient`；`cardinal-components`: `SREComponents`；`voicechat`: `TrainVoicePlugin` | SRE 主引擎：角色/技能/被动、`RoleData` / `SparseRoleSlotKey`、游戏模式与 `GameUtils`、商店与价格表同步、`SREPayloadRegister`（94 包）、`SRECommandRegister`（~50 命令）、`NetworkStatistics`、`ReplayApiInitializer`、`BackpackManager`、`RoleRosterManager` |
| `org.agmas.harpymodloader` | `main`: `Harpymodloader`；`client`: `HarpymodloaderClient`；`cardinal-components`: `HarpyModLoaderComponents` | 角色/词条分配池、权重与禁用框架（`RoleAssignmentManager`、`PlayerRoleWeightManager`、`SREDisableManager`、`WorldModifierComponent`、`FORCED_MODDED_ROLE`） |
| `org.agmas.noellesroles` | `main`: `Noellesroles`；`client`: `NoellesrolesClient`；`cardinal-components`: `ModComponents`, `NRComponents`；`voicechat`: 5 个音效插件；`fabric-datagen`: `NoellesrolesDataGenerator` | 主体角色/词条/道具/方块/Fumo/场景方块/商店内容包（`ModRoles`、`NRModifiers`、`RoleShopHandler`、`ModPackets` 104 包 + `RicePacketTypeRegister` 27 包、`~100+` 稀疏槽位） |
| `pro.fazeclan.river.stupid_express` | `main`: `StupidExpress`；`client`: `StupidExpressClient`；`cardinal-components`: `SEComponents`；`voicechat`: `StupidExpressVoiceChatPlugin` | 内置扩展包：5 角色（`amnesiac`/`arsonist`/`avaricious`/`necromancer`/`initiate`）、17 词条（含 `lovers`/`refugee`/`feather`/`magnate`/`jeb_`/`cursed`/`split_personality` 等）、2 个世界 CCA 与 8 个稀疏槽位 |
| `net.exmo.sre` | `server`: `ModWhitelistServer` | 服务端安全与演出：模组/资源包/光影白名单与 `JarAuthCore` 挑战、会议系统（`meeting/`）、高级运镜（`camera/`）、对局记录（`record/`）、称号（`nametag/`）、字幕（`subtitle/`）、对话与标题界面 |
| `io.wifi.ConfigCompact` | `modmenu`: `StarRailConfigEntry` | Cloth Config 封装与 `@ConfigSync` 远程同步（`ConfigClassHandler`、`SyncConfigPayload`、`RoleEnableInfoPacket`、`SettingMenuScreen`） |

另有冲突阻断入口：`preLaunch`（`io.wifi.WatheBlocker`）与 `mixinsquared`（`io.wifi.WatheMixinBlocker`、`io.wifi.SodiumExtraLightOptionMixinBlocker`）。

---

## 3. 34 个 Cardinal Components 与 7 个 VoiceChat 插件

- **World CCA（16 工厂，对应 `fabric.mod.json` 声明）**：`harpymodloader:modifier`、`noellesroles:config`、`noellesroles:c4_back`、`stupid_express:necromancer`、`stupid_express:refugee`、`starrailexpress:{train,game,roles,areas,blackout,monitor,time,murder_time_events,autostart,participation,round_end}`。
- **Entity CCA（18）**：`noellesroles:ability`、`starrailexpress:role_data`（统一托管所有 `RoleData` 与 `SparseRoleSlotKey`）、`starrailexpress:{armor,weak_armor,extra_slots,body_entity,mood,task,minigame_task,shop,dynamic_shop,poison,psycho,afk,note,nametag_inventory,player_nunchuck,player_damage_tracker}`（仅 `nametag_inventory` 为 `ALWAYS_COPY`，其余 `NEVER_COPY`）。
- **VoiceChat 插件（7）**：
  - 服务端/双端：`TrainVoicePlugin`（观战公开组 `"Train Spectators"`）、`NoellesrolesVoiceChatPlugin`（禁言/鹈鹕隔离/入殓师变声）、`StupidExpressVoiceChatPlugin`（双重人格语音路由）。
  - 客户端专用音效：`HeliumBuzzVoicechatPlugin`、`BeepRobotVoicechatPlugin`、`VoiceEffectsOpenALPlugin`（OpenAL EFX 回声）、`VoiceExtraEffectsPlugin`（多效果 DSP + `VoiceEffectSync`）。

---

## 4. 5.1.0 的引擎扩展边界

| 入口 | 归属与约束 |
| --- | --- |
| `RoleCatalogBridgeSpi`、`RoleCatalog.active()` | 未安装 Core 时沿用 SRE 原有角色实现。Core 在启动时安装目录，按角色实例读取当前覆盖。技能由 `RoleSkill.beginUse` 委托 `SkillExecutionService` 校验目标，未解析为实体的 UUID 仍须经过服务端保护。练习场用 `SREGameWorldComponent.isGameRunning(entity)` 按实体判断，不能全局改写对局状态。 |
| `GameLifecycleEvents`、`PlayerEliminationEvents` | 开局许可、确认、失败、结算和复活由引擎派发。四参数击杀的 `BEFORE_STANDARD_REQUEST` 与五参数的 `BEFORE_KILL` 各有用途，完成淘汰后才由 `GameMode` 发送 `AFTER_KILL`。维修排除走 `PlayerParticipationFilter`，休息区查询走 `IS_RESTING`。 |
| `EconomyEvents`、`WeaponCombatEvents`、`QuestEvents` | 原有商店、武器、任务入口保留供未升级的附属包调用。内置角色收益、战斗与任务调整注册到事件或 `BuiltinRoleModuleHooks`，避免同仓再注入。 |
| `PlatterSubstanceRegistry`、`PlateTrayBlockEntity` | 附着数据随餐盘存档及同步，取餐时通过 `transferTo` 转入食物。换手后由实际食用者消费，旧存档缺键按空表处理。客户端角色粒子与自定义附着物回调分别执行。 |
| `ReplayTelemetryEvents`、`MatchRecordStorageSpi` | 引擎提供录制事件与战绩落盘前的 ID 选择，Core 负责录制、归档与关联。避免对同一事件同时订阅和注入。 |

## 5. Appletrain 团队开发红线（来自仓内 `CLAUDE.md` & `ai_doc.md`）

1. **尽量不改动他人已有核心逻辑，优先走 API / Event**；若必须改动公共签名或核心流程，先评估全部 L2–L4 下游影响。
2. **严禁擅自修改 `mod_version`**（版本号由维护者统一变更）；构件版本为 `5.1.0`，本次未改变线协议。`modPacketVersion` 保持 `5.0.0`，由 `SREDlcCodeReviewRegressionTest` 校验，不能跟随构件版本自动递增。
3. **尽量不引入新依赖**；禁止直接向子仓库提交外部第三方 JAR（统一放顶层 `shared-libs/`）。
4. **所有新增文本使用翻译键，优先补全 `zh_cn.json`**；无 BOM、合法 JSON（受单测校验）。
5. **仓内 `docs/*.md` 与 `CreateExtention.md` 可能滞后于代码**，开发与写 Mixin 前一律以 `src/api/java` 契约和 `src/main/java` 实现为准。
