# Role, Modifier, Skill & Compatibility Contracts (`star-rail-express`)

### 3.4 附属仓读取伪装、复位语音和迁移生成配置

| 调用场景 | 接口与输入 | 结果和异常边界 |
| --- | --- | --- |
| Lottery 在服务端解析阿蒙的显示身份 | `AmonPlayerComponent.KEY.getNullable(subject)` 后调用 `UUID getDisguiseTarget()` | 组件缺失或返回 `null` 表示没有该伪装。禁止反射读取私有字段或为只读查询分配状态。 |
| 复活后退出观战语音组 | `TrainVoicePlugin.resetPlayerVoiceState(ServerPlayer player)` | 传入实际复活玩家。语音 API 未就绪或玩家无连接时直接返回。有连接时清空语音组。将语音作为软依赖的调用方应先检查 `isModLoaded("voicechat")`，再通过独立类调用。 |
| 附属仓更名后载入旧生成配置 | 在 `fabric.mod.json` 的 `custom` 下声明 `"starrailexpress:legacy_spawn_ids": {"roles":["noellesroles:nun"],"modifiers":[]}` | `RoleSpawnInfoEntriesAdapter` 只迁移明确列出的旧 ID，目标由声明方模组 ID 和原路径组成。旧 ID 仍注册时保留原归属，目标未注册时忽略。 |

例如仅安装新角色时，`noellesroles:nun` 的历史生成上限可迁至 `fengliang:nun`。两键并存时，无论读取顺序如何，显式的新配置均优先。用 `RoleSpawnInfoEntriesAdapterTest` 覆盖缺失目标、旧键仍注册和两种顺序。联调另验伪装启停后的皮肤归属、复活后的语音组与无连接分支。

> 源码与测试依据：`mods/star-rail-express/src/main/java/io/wifi/starrailexpress/{api,event,game,shop}/**`、`org/agmas/harpymodloader/**`、`org/agmas/noellesroles/{init/RoleShopHandler,events/OnRoleSkillUse}.java`、`src/test/java/io/wifi/starrailexpress/{Overhaul500VerificationTest,RoleReviewWaveFixesRegressionTest}.java`、`src/test/java/org/agmas/noellesroles/events/OnRoleSkillUseCompatTest.java`。

---

## 1. 角色体系与 `TMMRoles` 契约

- **继承树（`io.wifi.starrailexpress.api`）**：`SREAbstractInfoClass` → `SRERole` → `NormalRole` → `OriginalRole` / `EggRole` / `ExtraEffectRole` / `CustomWinnerRole` / `LooseEndRole`。
  - `NormalRole` 构造器自动推导 `setPassiveIncome(canUseKiller)` 与 `setNeutrals(!isInnocent && !canUseKiller)`。
  - `CustomWinnerRole`（抽象类）需覆写 `checkWin(ServerPlayer, WinStatus)`、`win(ServerPlayer)`（调 `RoleUtils.customWinnerWin`）与 `didPlayerWin(ServerPlayer, boolean, WinStatus)`。
- **全局注册表（`TMMRoles`）**：维护 `ROLES`、`COMPONENT_KEYS`、`SPARSE_SLOT_KEYS`、`CACHE.MAFIA_ROLES` 及内置基础角色（`DISCOVERY_CIVILIAN`、`CIVILIAN`、`VIGILANTE`、`KILLER`、`LOOSE_END`）。
- **角色注册** 使用 `sre:role_bootstrap` 与成对的 `data/`、`assets/` 下的 `<namespace>/sre_roles/<path>.json`。`TMMRoles.ROLES` 是只读目录视图。参见 [v3 接入](../../../../mods/habitrain-core/docs/role-registry-v3.md)。
- **翻译键约定**：角色与词条翻译键只使用 `ResourceLocation` 的 `path`（不含命名空间），例如 `announcement.star.role.<path>`、`announcement.star.goals.<path>`、`info.screen.roleid.<path>`、`announcement.star.modifier.<path>`；严禁凭本地化文本反推角色 ID。
- **生命周期分派（`RoleMethodDispatcher`）**：统一分发 `onInit`、`onDeath`、`onDeathWithBody`、`onKill`、`allowDeath`、`afterShieldAllowDeath`、`onFinishQuest`、`onPickUpItem`、`onDropItem`、`rightClickEntity`、`leftClickEntity`、`onItemUse`、`onUseBlock`、`onAbilityUse`。

---

## 2. 玩家职业数据：`RoleData` vs `SparseRoleSlotKey` vs CCA

### 2.1 新职业首选：`RoleData`（宿主：`SRERoleDataPlayerComponent`，`starrailexpress:role_data`）
- 接口：`io.wifi.starrailexpress.api.data.RoleData`
- 上下文：`io.wifi.starrailexpress.api.data.RoleDataContext(Player player, @Nullable SRERole role, @Nullable Runnable syncFunc)`
- 便捷基类：**`io.wifi.starrailexpress.api.impl.SimpleRoleData`**
  - > **仓内文档勘误**：`mods/star-rail-express/CreateExtention.md` 误写为 `io.wifi.starrailexpress.api.data.SimpleRoleData`，实际包路径是 `api.impl`。
- 绑定与读取：`role.setRoleData(MyRoleData::new)`；读取用 `RoleData.getNullable(MyRoleData.class, player)` / `RoleData.getOptional(...)` / `RoleData.getOrCreate(...)`。
- 生命周期：分配角色时自动新建并调 `init()`，仅对局运行时执行 `serverTick`/`clientTick`，状态变化调 `ctx.sync()` 同步，角色移除时自动 `clear()`（不跨重启持久化）。

### 2.2 稀疏组件槽位：`SparseRoleSlotKey<C extends AutoSyncedComponent>`
- 用于承载大量按需挂载的角色/词条组件（如 `noellesroles`、`stupid_express`、`pathsrole`），统一托管在 `SRERoleDataPlayerComponent` 内，支持增量帧同步（`MODE_FULL=0` / `MODE_SLOTS_DELTA=1` / `MODE_CLEAR_ALL_SLOTS=2` / `MODE_REMOVE_SLOT=3`）与每 tick 末脏槽批量刷新，避免在 `fabric.mod.json` 中堆积大量独立 CCA。
- **双端预加载要求**：必须在服务端与客户端初始化期触发 `SparseRoleSlotKey.getOrCreate(...)` 静态注册，确保 `SparseRoleSlotKey.REGISTRY` 在首个同步帧到达前就绪。
- **高频踩坑（读写语义分离）**：
  - **Wrong**：在只读判断/渲染/HUD 中调用 `KEY.get(player)` 或 `KEY.maybeGet(player)` —— 二者会在槽位缺失时**隐式构造并插入槽位**，造成内存与同步膨胀。
  - **Correct**：只读查询一律使用 `KEY.getNullable(player)` 或 `KEY.maybePeek(player)`。

### 2.3 传统 CCA 与冷却同步红线
- 除非状态需要跨角色切换保留或挂载在 `Level`（世界级）上，否则不要新增独立 CCA。
- 禁止每 tick / 每秒全量同步 `cooldown--`；推荐记录目标游戏刻 `level.getGameTime() + durationTicks` 仅在触发和状态变化时同步（必须同步倒计时时降频至约每 10 秒校时）。

---

## 3. 统一技能/被动系统与 4.x 兼容桥

- **`RoleSkill`（`io.wifi.starrailexpress.api.RoleSkill`）**
  - 还原胶囊在服务端先分派 `PlayerRuleEvents.HANDLE_SUIKA_PILL`。首个返回 true 的职业接管恢复，物品统一消耗一次，无接管时保留旧行为。临时物品冷却可保存 `ItemCooldownModifierApi.startOwned` 返回的释放动作，退出时传回玩家，仅当冷却实例未被替换时移除。
  - 使用 `RoleSkill.skill(id, nameKey, handler)` 构建 `Definition`（支持 `cooldownTicks`/`cooldownSeconds`、`charges`、`continuous`、`toggleable`、`shifted`、`modeSwitch`、`showOnHud`、`withTarget`、`announceToSelf`）。
  - `beginUse(...)` 统一校验旁观限制（`SKILL_FREEZED`、`SKILL_BANED`、`TIME_STOP`、`canUseSkillWhileSpectator`）、`SAFE_TIME`、`SpellbreakerPlayerComponent`，并按序派发 `OnRoleSkillUse.BEFORE` → handler → `SREAbilityPlayerComponent.markSkillUsed` → 播报 → `OnRoleSkillUse.AFTER`。
  - 无 `Definition` 时仅 `PRESS` 进入旧处理器。`SkillExecutionService` 依次尝试 `SkillExtensions` 中按职业 ID 匹配的非空目标处理器、`RoleMethodDispatcher.callOnAbilityUseResult` 和有序后备处理器。只有 `UNHANDLED` 继续路由。`SRERole.onAbilityUseResult(ServerPlayer)` 默认将旧 `onAbilityUse` 的 `false` 映射到 `UNHANDLED`。需要明确拒绝时返回 `REJECTED`。
  - 保持 `beginUse(ServerPlayer, UUID, int, Phase, boolean, boolean)` 与 `handlerWithTarget(ServerPlayer, UUID, boolean)` 的原描述符。Core 在这两个入口过滤目标，并在 `useUnified` 内包裹 `Handler.use` 记录回放。业务调用应从 `RoleSkill.beginUse` 进入。

### 3.1 旧技能迁移与验证

在 `sre:role_bootstrap` 回调中通过 `context.registerSkillHandler(id, action -> ...)` 绑定实际返回成功状态的技能，再把 ID 写入角色文件的 `skills[].handler`。

| 请求 | `beginUse` | 成功事件与后备行为 |
| --- | --- | --- |
| `BEFORE` 否决或前置校验失败 | `false` | 不执行技能，不发 `AFTER` |
| 布尔处理器拒绝，例如目标无效、余额不足 | `false` | 不发 `AFTER`，不回退 |
| `COOLDOWN`、`INVALID_TARGET`、`BLOCKED`、`INSUFFICIENT_RESOURCES` | `false` | 禁止继续路由。`BEFORE` 返回后复核世界、职业、技能状态和显式目标 |
| `RELEASED` | `false` | 即使被冻结也应结束持续施放，不扣充能、不播报 |
| 已确认成功 | `true` | 触发一次 `AFTER`，沿用 4.x 事件桥 |


`SkillExecutionGameTest` 验证拒绝、未处理、监听器改变冷却与冻结松键。`BuiltinSkillGameTest` 检查实际扣款、材料、目标、感染写入和切换行为。禁止在有提前返回分支的 `void` 调用后无条件返回成功，应让业务处理器返回实际结果并保留旧签名作为适配入口。

**专用技能包**　`InsaneKillerAbilityC2SPacket` 由独立的收包回调处理。`BEFORE` 返回后再次核对世界、职业及技能限制，冷却中禁止开启。保留 `toggleAbility()V`，收包端按 `tryToggleAbility()Z` 的实际切换结果触发 `AFTER`，同步由组件完成。`BuiltinSkillGameTest.insaneToggleOnlyReportsStateChanges` 通过 Fabric 收包入口验证濒死、冷却、前置回调换职时成功通知均为零，开启和关闭时 5.0 事件与 4.x 桥各收到一次。

**下游注入**　迁移时检查原方法体中的调用点。Core `WrathNoisemakerKnockbackMixin` 要求 `NoiseMakerPlayerComponent.useAbility()V` 内保留 `Player.push(DDD)V`、`markShockwavePushed` 各一次。让 `tryUseAbility()` 先复用校验再调用原方法。仅保留空壳并搬走调用会导致联合服启动失败。用 `RoleAssignmentContractTest.noiseMakerKeepsCoreRedirectsInTheOriginalAbility` 和 Core 联合测试验证。

### 3.2 被动与旧版桥接
- **`RolePassive`**：`RolePassive.register(role, RolePassive.passive(id, nameKey, intervalTicks, tickHandler))`，按 `gameTime % intervalTicks == 0` 执行并自动渲染于 `UnifiedSkillHud`。
- **SRE 4.x `OnRoleSkillUse` 兼容桥（Appletrain 团队版维护，`OnRoleSkillUseCompatTest` 守卫）**：
  - 规范 5.0 事件：`io.wifi.starrailexpress.event.OnRoleSkillUse`（`BEFORE` / `AFTER`，`UseSkillEventInterface#onUse(Player, SRERole)`）。
  - 兼容 4.x 桥接：`org.agmas.noellesroles.events.OnRoleSkillUse`（`@Deprecated(forRemoval = false)`，`boolean onUse(ServerPlayer, SRERole)`），当 `player instanceof ServerPlayer` 时由 5.0 事件自动转发，保障旧 4.x 附属包（如 `western_cowboy`）二进制兼容。修改或移除前必须全工作区核查。

---

### 3.3 技能和对局收尾扩展

- **注册**：公共 `onInitialize()` 按表调用 `SkillExtensions.registerRestrictions(id, rules)`、`registerTarget(roleId, handler)`、`registerFallback(id, handler)` 或 `RoundCleanup.register(id, listener)`。同表重复 ID 抛 `IllegalArgumentException`，缺可选目标继续分发，SRE 检查缺必需注册时抛 `IllegalStateException`。不在服务器启动或回调中写注册表，不缓存玩家或世界。内置 NoellesRoles、Harpy 入口先于 SRE；不改变 `SREGameModes` 的 `put` 语义。
- **限制**：`blocksInput`、`blocksCast` 在 `BEFORE` 前后均可运行，不得扣资源。`consumeFailure` 只在原先可消耗的按下点执行。禁止把破法者消耗塞进纯检查，或让 `RELEASE` 经技能禁用门控。核心不得硬编码职业类或重复调用 `AbilityHandler`。
- **收尾**：`RoundCleanup.Listener.onWorld` 各阶段与 `onPlayerReset` 分开，后者仅通知该玩家。`BEFORE_SETTLEMENT` 先于 `OnGameEnd`，不可清除个人判胜依赖；`FINISH_WORLD` 才清空并同步 Harpy 词条。保留独立的状态变更与回滚路径。
- **回归**：`ContentExtensionTest` 守卫重复/缺失、后备短路及类依赖；`SkillExecutionGameTest` 核对附身、时停、一次性失败和松键。`LifecycleGameTest` 的停后结算、直接结算、淡入回滚分别为每人 6、4、1 个停止通知，直接结算的排除玩家为 3 个。详见 `mods/star-rail-express/docs/phase3-compatibility.md`。

## 4. HarpyModLoader 词条、商店同步与核心事件

### 4.1 词条修饰符（`org.agmas.harpymodloader`）
- `SREModifier` 支持 `cannotBeAppliedTo`、`canOnlyBeAppliedTo`、`killerOnly`、`civilianOnly`、`notVigilante`、`spawnInfo`、`setHidden(bool)`（写 `"inner.hidden"` 标记）及双端 tick 回调。
- 通过 `HMLModifiers.register(...)` 注册，世界存储位于 `WorldModifierComponent.KEY.get(level)`（`harpymodloader:modifier`）。
- 巨化的写入必须在服务器线程调用组件。`claimModifier` 与 `releaseModifier` 使用同一提供者和授予 UUID，首次生效与最后移除才同步。普通 `addModifier`、`setModifiers` 与旧 NBT 表示兼容来源。随机分配走 `beginRandomAssignment`、`assignRandomModifier` 与批末同步，管理命令走 `setAdminModifier`，独占规则或强制清空才用 `clearModifier`。直接写集合会绕开来源表。
- 关键事件（`org.agmas.harpymodloader.events`）：`ModdedRoleAssigned`、`ModdedRoleRemoved`、`ModifierAssigned`、`ModifierRemoved`、`GameInitializeEvent`、`OnGamePlayerRolesConfirm`、`ResetPlayerEvent`。
- **分配顺序** 先写新职业映射，再触发一次 `ModdedRoleAssigned.EVENT.invoker().assignModdedRole(player, role)`。`RoleAssignmentService` 依次发物品、重置通用能力、写初始冷却和余额，然后分发职业 `onInit`、`RoleData`、自动重置的稀疏槽位或 CCA，最后才调用事件监听器。通用 `SREAbilityPlayerComponent.KEY` 即便同时挂为职业组件也只初始化一次。
- **监听器边界** 监听器保留职业特例与同步。重复 `init()` 会抹掉职业已写入的状态，雇佣兵等自动槽位由分发器独占初始化。`setAutoReset(false)` 的槽位由职业维护。`RoleAssignmentContractTest` 检查调用点与次数，`LifecycleGameTest.roleAssignment` 检查物品、能力、余额、数据和移除。

#### 原生写入与跨层回滚

服务端换角通过 `SRERoleWorldComponent.stageRole` 暂存当前玩家的一次变更。赋值、移除与回滚都经过组件写入，更新代次并撤销旧可见性授权。初始化和模式校验成功后才可 `commit()`，再由 `publish(...)` 触发统计、移除和分配事件。提交后不能回滚。令牌过期或已被后续写入取代时拒绝重放。同 ID 重派也需要新的代次。

保留旧签名的 `getRoles()` 返回独立副本。高频读取使用 `roleView()`，不能依靠该实时只读视图冻结一局。原生关系通过 `RoleRelations.capture(role)` 读取。它只含直接链接，不包含数据包临时冲突。恢复关系时要覆盖所有受影响的对象及反向链接，不能仅还原目标角色。

同一次目录编译用 `RolePackView.current()` 获取一个版本的别名与默认值。仅原生对象本身可继承数据包默认值，同 ID 替代对象不受此写入影响。组件刷新、规则编译、快照与清单必须共享同一次成功提交。用工作区双模组探针检查旧版本读取和激活失败。

#### 分配、复活与恢复的边界

| 入口 | 必须保持的行为 |
| --- | --- |
| `RoleUtils.changeRole(player, role, record, addStats, clearOldItems, noEventCall)` | 原角色存在时先处理可选回放、清物品和移除事件，再计可选统计、写新映射、分配。`noEventCall=true` 跳过移除与分配事件，不等于禁止写映射。自动槽位随移除释放，手动槽位由职业管理。 |
| `GameUtils.revivePlayer` / `revivePlayerToItsRoom` | 复活本身不是分配。同实体保留原有余额、冷却、充能和职业数据。改变职业的复活由调用方先执行一次转职，例如 `RevivalSelectionHandler`，不可在复活入口再发一次物品。 |
| 同 UUID 换实体 | 非大厅的普通 `ACTIVE` 局，`PlayerJoinUtils` 将新实体置为旁观者，NoellesRoles 的 `DecServerJoinPlayer` 清包。世界职业映射仍可读取；通用能力和余额只写同步 NBT，不从磁盘恢复，不能靠重发分配事件补齐。附属的专项恢复逻辑另计。 |
| `SRERoleWorldComponent.readFromNbt` | 仅恢复 UUID → 职业映射，不创建职业槽位。`SRERoleDataPlayerComponent.restoreServerSnapshot` 是独立的显式快照恢复，使用已有检查点回填进度，不是自动读档。 |
| 傀儡师 `returnToBody` / `onBodyDeath` | 当前临时职业的自动槽位由移除事件清理，手动槽位或不再是当前职业的组件才额外处理。不得重复初始化通用能力。`RoleRecoveryGameTest.puppeteerRetainsProgressAcrossTemporaryRole` 检查本体进度及临时职业仅清理一次。 |
| 赌徒 `GamblerPlayerComponent.init()` | 自动槽位首次初始化时按模式选取 300 或 2400 刻，监听器能读到最终间隔。分配结束后再调 `initWithDrawInterval` 会丢掉计时和候选。首抽留到 `SREGamblerGameMode.gameStarted`，仅处理候选为空且仍符合抽取条件的赌徒。`InitializationGameTest.gamblerKeepsAssignmentAndDrawsOnStart` 验证监听器写入保留、只首抽一次及普通模式默认间隔。 |

**反例**：全局按 UUID 或相同职业去重会拦截下一局合法分配和显式调试重放。应在调用方区分是否真的分配。`LifecycleGameTest.roleChangesAndReassignment` 检查两局、回放及统计，`RoleRecoveryGameTest` 检查两类复活、同 UUID 换实体和映射/快照往返。重连时仅检查背包为空不足以排除重复发奖，还需检查生成次数与事件次数。

### 4.2 商店与价格表哈希同步
- `ShopContent#getShopEntries(ResourceLocation role)` 解析顺序：`sreRole.getShopEntries()` → `ShopContent.customEntries.get(role)` → 杀手默认刀店。
- `RoleShopHandler#shopRegister()` 会在 `Noellesroles#onInitialize()` 与 `SERVER_STARTED` 执行两次，每次先填充内置商店再触发 **`io.wifi.starrailexpress.event.OnShopRegister.EVENT`**。下游自定义商店必须覆写 `SRERole#getShopEntries()` 或在 `OnShopRegister.EVENT` 注册，防止被 `customEntries.clear()` 清空。
- 价格同步（`io.wifi.starrailexpress.shop`）：`ShopPriceTable` 生成确定性 SHA-256 哈希，玩家加入时通过 `ShopPriceHandshakeS2CPayload` →（未命中缓存则）`ShopPriceRequestC2SPayload` → `ShopPriceDataS2CPayload` 同步。

#### 局内金币显示与转移

消费端在 `fabric.mod.json` 的 `depends` 声明 `"starrailexpress_coin_api": "*"`。旧版同为 5.0.0 的 SRE 未提供该能力，部署时同步更新 SRE、Core 和牛仔附属。

- **客户端** 在客户端入口注册 `CoinDisplayApi.registerMask`，按玩家当前状态求值，任一规则命中即遮蔽。主 HUD、背包、售票处和售货机统一调用 `TrainHudChrome.walletBalance(player)`，命中时立即清除共享滚动数字。文字提示用 `CoinDisplayApi.getDisplayedBalance`（空值表示隐藏或不可用）或 `isMasked`，同时隐藏购后余额及可反推余额的精确差额。保留职业显示权限、真实购买力判断与小游戏代币。
- **服务端** 在目标校验后、读取余额反馈及移动任一侧物品或金币前调用一次 `CoinOperationApi.isBlocked(operation, owner, initiator)`。首个阻止者负责拒绝反馈。小偷、强盗、存折存入、敛财和强制交易分别对应 `THEFT`、`LOOT`、`DEPOSIT`、`FORCED_DEBIT`、`FORCED_EXCHANGE`。付款者为 owner，敛财场景是击杀者。主动消费、技能费、奖励及代币不经过该拦截。存折取款入账且物品消耗后派发一次 `AFTER_WITHDRAWAL`，强运只排除实取金额。
- **回归** `CoinDisplayContractTest` 检查钱包入口和动画清除，`BuiltinSkillGameTest` 验证双人转移、敛财与存折，牛仔 `gameplayAndAssetsSelfTest` 检查强运和已退役的 Mixin。新增界面或扣款入口须复用相应策略，避免下游再次针对私有渲染方法或字段序号注入。

### 4.3 游戏模式、6 步击杀管线与核心事件总表
- **弹道与命中** 两种假左轮均调用 `GunTracers.broadcastFake`，只广播表现。愚者和雇佣兵的处刑枪在合法扣扳机时遵守开火裁决及消音规则，激活后才以 `GunTracers.broadcastVisual` 广播射线，处决仍须通过各自的目标校验。`WeaponRaycastUtils.tracePlayers` 以眼睛到最近碰撞点为准，检查实体、方块和建造墙。毒针射程为 15 格，松手即时判定。
- **疯魔护盾与临时生命** `ArmorRules.bypassesPsychoArmor` 区分巫毒、恋人殉情与纵火。普通疯魔护盾和滞时鬼的临时生命单独均不拦截这三种死因。`vanilla_override` 在 `PlayerEliminationEvents.BEFORE_KILL` 同时检查普通及强制死亡，只有当前仍是滞时鬼、由本人中枪触发、未满 300 tick 且正在疯魔时才豁免。标记者和到期强制结算都不能获得该豁免。
- **刽子手疯魔** 原生和覆写商店在 `startFrenzy()` 成功后取 `GameConstants.ITEM_COOLDOWNS` 中 `TMMItems.PSYCHO_MODE` 的购买冷却，和普通杀手共用 90 秒默认值。覆写左轮射击间隔为 75 tick。服务端临时保管原主手物品，回收临时枪后归还，背包全满也能换枪。
- **手榴弹与假刀** 手榴弹购买、投掷分别计时，默认各 30 秒。首次升级只迁移投掷和疯魔的旧默认值 300 秒和 275 秒。假刀只提供举刀动作和音效，不能继承真刀或实现 `TrainWeapon`，双手均不能触发退伍军人被动。
- **处决者掉枪**　服务端先取得 `AllowShootRevolverDrop` 的三态结果。仅对生效的生产处决者调用 `RoleBalancePreset.decideGunDrop`，输入为是否命中、是否悬赏目标、是否狂暴和原判定。原版覆盖包声明 `providesGunDropRule()`，命中目标或处于狂暴时保留枪，命中非目标且未狂暴时掉枪。经典预设沿用原判定。生产预设缺少提供者时启动日志提示安装或更新 `vanilla_override`。短期回退可加 `-Dstarrailexpress.legacyGunDrop=true` 并重启。物品扣除与普通枪、损坏枪二选一的生成均由 `GunShootPayload` 单次执行。
- **强制答题状态** 附属用 `ServerPacketPreconditions.hasPendingForcedProblemSet(uuid, gameTime)` 只读查询。SRE 的 `ModPacketsReciever` 独占 `ProblemSetEventC2SPacket` 接收器，交卷时消费状态。重复注册会受 Fabric 初始化顺序影响，可能在类型尚未注册时中止启动。过期、交卷与重复查询由 `Overhaul500VerificationTest` 覆盖。
- **开局与结算** `beforeInitializeGame` → `initializeGame` → `afterInitializeGame` → `recordPlayerStats` → `gameStarted` → `tickServerGameLoop`。选角模式在 `isRoleSelectionPending()` 期间推迟统计。正常结算先 `OnGameEnd` → `GameMode.recordWinStats` → `RoleMethodDispatcher.onEndGame`，再清人数、调用模式 `finalizeGame`、结束回放、写战绩、展示回放。取消开局不走正常结算。
- **`GameMode#killPlayer` 6 步管线**（`forceDeath=true` 时跳过第 1 步拦截与第 3–5 步护盾/否决）：
  1. `EarlyKillPlayer.FIND_KILLER_EVENT` → `OnKillPlayerTriggered`
  2. `OnPlayerKilledPlayer` / `OnPlayerKilledPlayerIdentifier` + Derringer 装填检查（`ShouldReloadDerringer`）
  3. 盾前否决：`role.allowDeath` → `AllowPlayerDeath` → `AllowPlayerDeathWithKiller`
  4. 护盾消耗：`SREArmorPlayerComponent`（`ArmorRules.matchesCanStickArmor`）→ `SREWeakArmorPlayerComponent` → `SREPlayerPsychoComponent`（触发 `OnShieldBroken`、`BreakArmorPayload`）。`ArmorRules.isShieldPiercingShot` 命中时跳过三类盾，保留盾前和盾后否决。改版雇佣兵的独立盾也复用此判定。刽子手射击按 `psychoTicks > 0` 判定疯魔，普通悬赏确认会临时设置 `inFrenzy`。愚者须持处刑者手枪，以 `EXECUTE` 命中本人当前的异端。
  5. 盾后否决：`role.afterShieldAllowDeath` → `AfterShieldAllowPlayerDeath` → `AfterShieldAllowPlayerDeathWithKiller`
  6. 击杀落定：统计 + `killerRole.onKill` + `OnTeammateKilledTeammate` + `victimRole.onDeath` + 尸体生成（`OnDeathWithBody`）+ 切 `SPECTATOR` + `PlayerDeathPayload` + `OnPlayerDeath*` + 杀手赏金（`ShouldGiveKillerBalance`/`OnGiveKillerBalance`）+ 掉落（`ShouldDropOnDeath`）+ 观战语音组（`TrainVoicePlugin.addPlayer`）。
- **其他高频事件（`io.wifi.starrailexpress.event`）**：
  - 生命周期：`OnGameInitialized`、`OnGameStarted`、`OnGameTrueStarted`、`OnGameEnd`、`AllowGameEnd`、`OnRoundStartWelcomeTimmer`、`OnTrainAreaHaveReseted`、`AllowSpectatorPlayerInAreas`、`AllowOobImmunity`
  - 交互与战斗：`OnGunHitEntity`、`OnRevolverUsed`、`IsShootBackFire`、`AllowShootRevolverDrop`、`AllowPlayerPunching`、`IsPlayerPunchable`、`AllowPlayerOpenLockedDoor`、`DisallowPlayerOpenDoor`、`CanCollideWith`、`AllowPlayerDevoured`、`AllowPlayerMarked`、`AllowPlayerControlled`、`CanSeePoison`、`Meeting{Start,VoteOut,End}Event`
  - 客户端：`client/OnGameStartedClient`、`client/OnGameFinishedClient`、`client/OnConfigSynced`、`client/CommonInstinctEvents`、`client/RoleInstinctEvents`、`client/OnRenderRoleName`、`OnGettingPlayerSkin`、`OnResolveDisplayedSkinOwner`、`AllowNameRender`、`AllowItemShowInHand`、`AllowOtherCameraType`、`RenderClientLightLevel`、`ClientHeldItemSwitchEvent`、`OnOpenInventory`。
