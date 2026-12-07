# Role, Modifier, Skill & Compatibility Contracts (`star-rail-express`)

> 源码与测试依据：`mods/star-rail-express/src/main/java/io/wifi/starrailexpress/{api,event,game,shop}/**`、`org/agmas/harpymodloader/**`、`org/agmas/noellesroles/{init/RoleShopHandler,events/OnRoleSkillUse}.java`、`src/test/java/io/wifi/starrailexpress/{Overhaul500VerificationTest,RoleReviewWaveFixesRegressionTest}.java`、`src/test/java/org/agmas/noellesroles/events/OnRoleSkillUseCompatTest.java`。

---

## 1. 角色体系与 `TMMRoles` 契约

- **继承树（`io.wifi.starrailexpress.api`）**：`SREAbstractInfoClass` → `SRERole` → `NormalRole` → `OriginalRole` / `EggRole` / `ExtraEffectRole` / `CustomWinnerRole` / `LooseEndRole`。
  - `NormalRole` 构造器自动推导 `setPassiveIncome(canUseKiller)` 与 `setNeutrals(!isInnocent && !canUseKiller)`。
  - `CustomWinnerRole`（抽象类）需覆写 `checkWin(ServerPlayer, WinStatus)`、`win(ServerPlayer)`（调 `RoleUtils.customWinnerWin`）与 `didPlayerWin(ServerPlayer, boolean, WinStatus)`。
- **全局注册表（`TMMRoles`）**：维护 `ROLES`、`COMPONENT_KEYS`、`SPARSE_SLOT_KEYS`、`CACHE.MAFIA_ROLES` 及内置基础角色（`DISCOVERY_CIVILIAN`、`CIVILIAN`、`VIGILANTE`、`KILLER`、`LOOSE_END`）。
- **顺序红线**：若角色挂载了传统 `ComponentKey`，必须在传给 `TMMRoles.registerRole(role)` **之前**调用 `.setComponentKey(KEY)`，否则 `TMMRoles.COMPONENT_KEYS` 会遗漏该键。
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

- **`RoleSkill`（`io.wifi.starrailexpress.api.RoleSkill`）**：
  - 使用 `RoleSkill.skill(id, nameKey, handler)` 构建 `Definition`（支持 `cooldownTicks`/`cooldownSeconds`、`charges`、`continuous`、`toggleable`、`shifted`、`modeSwitch`、`showOnHud`、`withTarget`、`announceToSelf`）。
  - `beginUse(...)` 统一校验旁观限制（`SKILL_FREEZED`、`SKILL_BANED`、`TIME_STOP`、`canUseSkillWhileSpectator`）、`SAFE_TIME`、`SpellbreakerPlayerComponent`，并按序派发 `OnRoleSkillUse.BEFORE` → handler → `SREAbilityPlayerComponent.markSkillUsed` → 播报 → `OnRoleSkillUse.AFTER`。
  - 未注册统一 `Definition` 时按序回退：`LEGACY_SKILLS` → `AbilityHandler.handlerWithTarget` → `RoleMethodDispatcher.callOnAbilityUse` → `AbilityHandler.handler`。
- **`RolePassive`**：`RolePassive.register(role, RolePassive.passive(id, nameKey, intervalTicks, tickHandler))`，按 `gameTime % intervalTicks == 0` 执行并自动渲染于 `UnifiedSkillHud`。
- **SRE 4.x `OnRoleSkillUse` 兼容桥（Appletrain 团队版维护，`OnRoleSkillUseCompatTest` 守卫）**：
  - 规范 5.0 事件：`io.wifi.starrailexpress.event.OnRoleSkillUse`（`BEFORE` / `AFTER`，`UseSkillEventInterface#onUse(Player, SRERole)`）。
  - 兼容 4.x 桥接：`org.agmas.noellesroles.events.OnRoleSkillUse`（`@Deprecated(forRemoval = false)`，`boolean onUse(ServerPlayer, SRERole)`），当 `player instanceof ServerPlayer` 时由 5.0 事件自动转发，保障旧 4.x 附属包（如 `western_cowboy`）二进制兼容。修改或移除前必须全工作区核查。

---

## 4. HarpyModLoader 词条、商店同步与核心事件

### 4.1 词条修饰符（`org.agmas.harpymodloader`）
- `SREModifier` 支持 `cannotBeAppliedTo`、`canOnlyBeAppliedTo`、`killerOnly`、`civilianOnly`、`notVigilante`、`spawnInfo`、`setHidden(bool)`（写 `"inner.hidden"` 标记）及双端 tick 回调。
- 通过 `HMLModifiers.register(...)` 注册，世界存储位于 `WorldModifierComponent.KEY.get(level)`（`harpymodloader:modifier`）。
- 关键事件（`org.agmas.harpymodloader.events`）：`ModdedRoleAssigned`、`ModdedRoleRemoved`、`ModifierAssigned`、`ModifierRemoved`、`GameInitializeEvent`、`OnGamePlayerRolesConfirm`、`ResetPlayerEvent`。

### 4.2 商店与价格表哈希同步
- `ShopContent#getShopEntries(ResourceLocation role)` 解析顺序：`sreRole.getShopEntries()` → `ShopContent.customEntries.get(role)` → 杀手默认刀店。
- `RoleShopHandler#shopRegister()` 会在 `Noellesroles#onInitialize()` 与 `SERVER_STARTED` 执行两次，每次先填充内置商店再触发 **`io.wifi.starrailexpress.event.OnShopRegister.EVENT`**。下游自定义商店必须覆写 `SRERole#getShopEntries()` 或在 `OnShopRegister.EVENT` 注册，防止被 `customEntries.clear()` 清空。
- 价格同步（`io.wifi.starrailexpress.shop`）：`ShopPriceTable` 生成确定性 SHA-256 哈希，玩家加入时通过 `ShopPriceHandshakeS2CPayload` →（未命中缓存则）`ShopPriceRequestC2SPayload` → `ShopPriceDataS2CPayload` 同步。

### 4.3 游戏模式、6 步击杀管线与核心事件总表
- **游戏模式生命周期（`SREGameModes` / `GameMode` / `GameUtils`）**：`beforeInitializeGame` → `initializeGame` → `afterInitializeGame` → `gameStarted`（安全时间 + 执行函数 `harpymodloader:start_game_<mapName>`）→ `tickServerGameLoop`（安全时间结束触发 `OnGameTrueStarted`）→ `finalizeGame` → `recordWinStats`/`showReplay` → `stopGame`。
- **`GameMode#killPlayer` 6 步管线**（`forceDeath=true` 时跳过第 1 步拦截与第 3–5 步护盾/否决）：
  1. `EarlyKillPlayer.FIND_KILLER_EVENT` → `OnKillPlayerTriggered`
  2. `OnPlayerKilledPlayer` / `OnPlayerKilledPlayerIdentifier` + Derringer 装填检查（`ShouldReloadDerringer`）
  3. 盾前否决：`role.allowDeath` → `AllowPlayerDeath` → `AllowPlayerDeathWithKiller`
  4. 护盾消耗：`SREArmorPlayerComponent`（`ArmorRules.matchesCanStickArmor`）→ `SREWeakArmorPlayerComponent` → `SREPlayerPsychoComponent`（触发 `OnShieldBroken`、`BreakArmorPayload`）
  5. 盾后否决：`role.afterShieldAllowDeath` → `AfterShieldAllowPlayerDeath` → `AfterShieldAllowPlayerDeathWithKiller`
  6. 击杀落定：统计 + `killerRole.onKill` + `OnTeammateKilledTeammate` + `victimRole.onDeath` + 尸体生成（`OnDeathWithBody`）+ 切 `SPECTATOR` + `PlayerDeathPayload` + `OnPlayerDeath*` + 杀手赏金（`ShouldGiveKillerBalance`/`OnGiveKillerBalance`）+ 掉落（`ShouldDropOnDeath`）+ 观战语音组（`TrainVoicePlugin.addPlayer`）。
- **其他高频事件（`io.wifi.starrailexpress.event`）**：
  - 生命周期：`OnGameInitialized`、`OnGameStarted`、`OnGameTrueStarted`、`OnGameEnd`、`AllowGameEnd`、`OnRoundStartWelcomeTimmer`、`OnTrainAreaHaveReseted`、`AllowSpectatorPlayerInAreas`、`AllowOobImmunity`
  - 交互与战斗：`OnGunHitEntity`、`OnRevolverUsed`、`IsShootBackFire`、`AllowShootRevolverDrop`、`AllowPlayerPunching`、`IsPlayerPunchable`、`AllowPlayerOpenLockedDoor`、`DisallowPlayerOpenDoor`、`CanCollideWith`、`AllowPlayerDevoured`、`AllowPlayerMarked`、`AllowPlayerControlled`、`CanSeePoison`、`Meeting{Start,VoteOut,End}Event`
  - 客户端：`client/OnGameStartedClient`、`client/OnGameFinishedClient`、`client/OnConfigSynced`、`client/CommonInstinctEvents`、`client/RoleInstinctEvents`、`client/OnRenderRoleName`、`OnGettingPlayerSkin`、`OnResolveDisplayedSkinOwner`、`AllowNameRender`、`AllowItemShowInHand`、`AllowOtherCameraType`、`RenderClientLightLevel`、`ClientHeldItemSwitchEvent`、`OnOpenInventory`。
