# 02. 角色权限组件规范与受控特权上下文（`DataComponentMap` & `RoleActionContext`）

## 1. 核心原则：用“引擎单点拦截 + 声明式权限组件”取代向上 Mixin

角色扩展层之所以会出现“权限不够，被迫往上游写 Mixin”，根本原因是旧版 `SRERole` 采用**面向对象继承分发**（只暴露了 `onKill`、`onDeath`、`onServerTick` 等十余个固定虚方法），一旦某个角色需要“禁止活着时被改身份”、“所有枪械冷却减半”或“屏蔽发疯背景音乐”，虚方法表里没有对应入口，作者就只能自己写 Mixin 去注入 `RoleChangeServiceImpl`、`ItemCooldowns` 或 `BackgroundAmbience`。

在 v3 架构中，采用 **组件组合（Composition over Inheritance）+ 控制反转（IoC）**：
1. **L1 核心引擎独占底层拦截权**：每个原版/引擎子系统在 L1 内部只维护**唯一一处**高质量拦截点。
2. **角色通过 `DataComponentMap` 挂载权限**：L1 拦截点执行时，仅以 $O(1)$ 开销查询当前玩家角色的 `role.components().get(COMPONENT_TYPE)`。未挂载该组件的角色零开销跳过。
3. **主动技能通过 `RoleActionContext` 行使受控特权**：Java 技能处理器不直接接触底层私有组件或反射内部单例，所有高权限动作通过 `RoleActionContext` 的受检接口完成。

---

## 2. 十大标准权限与能力组件清单（`sre:role_component_type`）

以下 10 个内置组件直接覆盖了本次跨 13 仓审计发现的全部越权 Mixin 与 AccessWidener 场景：

### 2.1 `starrailexpress:role_change_policy`（身份锁定与变更否决）
- **解决痛点**：消除 `qihai` 的 `LastHopeRoleChangeApiLockMixin` 与 `LastHopeRoleChangeLockMixin`。
- **L1 引擎改造**：将 `org.agmas.noellesroles.utils.RoleUtils#changeRole` 彻底重构为纯委托方法，内部强制路由至统一的 `RoleChangeService`；在 `RoleChangeService` 的 `assign` / `transform` / `remove` 入口统一读取目标当前角色的 `role_change_policy`。
- **JSON 字段定义**：
  ```json
  "starrailexpress:role_change_policy": {
    "locked_while_alive": true,
    "immune_reasons": ["GAMBLER_SWAP", "PUPPETEER_CONTROL", "SCRIPTED_TRANSFORM"],
    "veto_predicate": "qihai:last_hope_active_guard"
  }
  ```

### 2.2 `starrailexpress:cooldown_rule`（统一物品冷却缩放与豁免）
- **解决痛点**：消除 `qihai`、`western_cowboy`、`fengliang` 三个仓库各自重复拓宽 `net/minecraft/world/item/ItemCooldowns` 的 AccessWidener，以及 `fengliang` 的 `ItemCooldownsMixin`。
- **L1 引擎改造**：在 L1 唯一一处 `ServerItemCooldowns` 钩子中读取持有玩家角色的 `cooldown_rule` 列表，自动对匹配的物品 ID 或物品 Tag 应用倍率（包括不走 `GunShootPayload` 的自定义武器），并在 `RoleActionContext` 中提供公开的剩余冷却只读查询方法。
- **JSON 字段定义**：
  ```json
  "starrailexpress:cooldown_rule": {
    "modifiers": [
      { "item_tag": "starrailexpress:guns", "multiplier": 0.5 },
      { "item": "minecraft:ender_pearl", "multiplier": 1.25 }
    ]
  }
  ```

### 2.3 `starrailexpress:movement_input_rule`（移动、跳跃与输入封锁）
- **解决痛点**：消除 L1 `noellesroles` 中的 `SplitPersonalityServerInputBlockMixin`、`SplitPersonalityInputBlockMixin`、`EntityCantUpdatePositionMixin`、`BanSpectatorGuiMove`、`RoleLivingActionMixin`。
- **L1 引擎改造**：L1 服务端移动校验与客户端输入适配器统一检查该组件（或由该组件授权的动态状态位 `RoleStateFlags.INPUT_FROZEN`）。
- **JSON 字段定义**：
  ```json
  "starrailexpress:movement_input_rule": {
    "speed_multiplier": 1.0,
    "jump_multiplier": 1.0,
    "allow_sprint": true,
    "allow_container_walk": false,
    "respect_dynamic_freeze_flag": true
  }
  ```

### 2.4 `starrailexpress:interaction_audit`（服务端确认交互快照与实体钩子）
- **解决痛点**：消除 `fengliang` 的 `PerformerInteractionMixin`（需捕获服务端接受后的 `stack.copy()` 并跳过 `FakePlayer`）、`habi-role-port` 的 `AnglerFishingMixin`（`FishingHook#retrieve` `priority=1500`）以及 `noellesroles` 中的弓箭/三叉戟/相框/成书专属 Mixin。
- **L1 引擎改造**：L1 在 `ServerPlayerGameMode#{useItem,useItemOn}`、`FishingHook#retrieve`、`AbstractArrow#onHit` 提供标准分发器，自动过滤 `FakePlayer` 并在调用前保留不可变物品快照传给角色处理器。
- **JSON 字段定义**：
  ```json
  "starrailexpress:interaction_audit": {
    "capture_accepted_item_use": true,
    "ignore_fake_players": true,
    "on_accepted_use_handler": "fengliang:performer_record_item",
    "on_fishing_retrieve_handler": "habi_role_port:angler_catch"
  }
  ```

### 2.5 `starrailexpress:combat_rule`（伤害修正、护盾与击杀管线扩展）
- **解决痛点**：补齐 `GameMode#killPlayer` 六步管线之外的原版伤害拦截、门破坏（L2 `WrathDoorAttackMixin`）与爆炸物物品推力（`fengliang` `WindChargeCenterKnockbackMixin`）。
- **JSON 字段定义**：
  ```json
  "starrailexpress:combat_rule": {
    "outgoing_damage_multiplier": 1.0,
    "incoming_damage_multiplier": 0.85,
    "can_break_locked_doors": false,
    "death_guard_handler": "starrailexpress:default_shield_check"
  }
  ```

### 2.6 `starrailexpress:shop_catalog`（声明式角色商店目录）
- **解决痛点**：修复 `RoleShopHandler#shopRegister()` 在 `onInitialize` 与 `SERVER_STARTED` 两次执行时清空 `customEntries` 导致外部商店静默丢失的问题，并消除 `western_cowboy` 对 `SREPlayerShopComponent.KEY` 的反射。
- **L1 引擎改造**：商店目录不再依赖可变全局列表拼装，直接从当前生效的 `RoleCatalogSnapshot` 中每个角色的 `shop_catalog` 组件只读投影生成。
- **JSON 字段定义**：
  ```json
  "starrailexpress:shop_catalog": {
    "initial_coins": 0,
    "entries": [
      { "item": "starrailexpress:knife", "cost": 100, "max_purchases": 1 },
      { "item": "starrailexpress:lockpick", "cost": 75, "max_purchases": 3 }
    ]
  }
  ```

### 2.7 `starrailexpress:container_policy`（背包与特殊槽位策略）
- **解决痛点**：消除 L1/L2 的 `GreedPouchInsertMixin`、`DroneBatteryInventoryMixin`、`AbstractContainerMenuMixin`。
- **JSON 字段定义**：
  ```json
  "starrailexpress:container_policy": {
    "max_hotbar_weapons": 2,
    "restricted_item_tags": [],
    "custom_slot_handler": "habitrain_core:greed_pouch_policy"
  }
  ```

### 2.8 `starrailexpress:voice_and_audio_rule`（语音频道与环境音过滤）
- **解决痛点**：消除 `CheeseRolePack` 的 `RatatouillePsychoDroneMixin`（`@Pseudo(require=0)` 静默失效隐患）、`fengliang` 对 `TrainVoicePlugin.SERVER_API` 的 35 处反射以及 `ReplayVoiceGameModeMixin`、L1 `GhostSoundMixin`。
- **L1 引擎改造**：在 L1 封装正式的 `RoleVoiceService` 公共接口（暴露频道创建、旁观者录音过滤与幽灵听觉掩码），并在客户端环境音播放器中读取当前角色挂载的 `suppress_ambience_ids`。
- **JSON 字段定义**：
  ```json
  "starrailexpress:voice_and_audio_rule": {
    "voice_channel_policy": "DEFAULT_PROXIMITY",
    "audible_to_ghosts_only": false,
    "suppress_ambience_ids": ["wathe:ambient.psycho_drone"]
  }
  ```

### 2.9 `starrailexpress:client_perception`（客户端相机、迷雾、着色器与按人可见性引用）
- **解决痛点**：消除 `western_cowboy` 的 `WardenCameraMixin`、`WardenShriekerRenderMixin`（`BlockDisplay` 仅拥有者可见）、`YuebingThrownItemMixin`，`habitrain-skins` 的 `ClawCameraMixin`，以及 L1 `YouluFogColorMixin`、`RoleShaderMixin`。
- **安全边界**：服务端数据包内**只存储 `ResourceLocation` 字符串**，具体相机曲线或实体可见性谓词在客户端 `sre:role_client_bootstrap` 中绑定，并自动遵守客户端 `disableScreenShake()` 与 `F6` 低动效偏好。
- **JSON 字段定义**：
  ```json
  "starrailexpress:client_perception": {
    "profile_id": "western_cowboy:warden_resonance",
    "owner_only_display_tag": "western_cowboy:warden_shrieker"
  }
  ```

### 2.10 `starrailexpress:catalog_visibility`（图鉴可见性与实验性特性门控）
- **解决痛点**：消除 `qihai` 的 `HideUnfinishedRolesIntroMixin`（依赖脆弱的 `priority=500` 在 `RoleIntroduceScreen#refreshFilter` 后置过滤）。
- **JSON 字段定义**：
  ```json
  "starrailexpress:catalog_visibility": {
    "show_in_introduce_screen": false,
    "required_config_flag": "qihai.enable_experimental_roles",
    "sort_weight": 500
  }
  ```

---

## 3. 受控特权上下文契约（`RoleActionContext`）

所有主动技能处理器（`RoleSkillHandler`）与事件钩子统一接收 `RoleActionContext`，禁止在角色代码中直接操作底层全局单例：

| 能力域 | `RoleActionContext` 提供的受控方法 | 替代的旧版危险写法 |
| :--- | :--- | :--- |
| **状态读取（零分配）** | `<C> Optional<C> peekState(SparseRoleSlotKey<C> key)` | 直接调用 `SparseRoleSlotKey.get(player)` 导致只读路径意外分配并同步空槽位 |
| **状态写入** | `<C> C editState(SparseRoleSlotKey<C> key, Consumer<C> mutator)` | 手工管理 CCA `ComponentKey` 及 `disableUpstreamAutoReset` 双重初始化防卫 |
| **身份变更请求** | `RoleChangeResult requestRoleChange(ServerPlayer target, ResourceLocation newRole, RoleChangeReason reason)` | 直接调用旧版 `RoleUtils.changeRole` 绕过目标的 `role_change_policy` 保护 |
| **经济与商店操作** | `boolean trySpendCoins(int amount, String ledgerReason)` / `void grantCoins(int amount, String ledgerReason)` | 反射读取 `SREPlayerShopComponent.KEY` 直接加减金币绕过审计账本 |
| **冷却查询与控制** | `int remainingCooldownTicks(Item item)` / `void applyScaledCooldown(Item item, int baseTicks)` | 编写 AccessWidener 暴露 `ItemCooldowns.cooldowns` 与 `CooldownInstance.endTime` |
| **目标合法性校验** | `TargetCheckResult validateSkillTarget(ServerPlayer target, SkillTargetPolicy policy)` | 缺少免疫校验导致跨阵营误伤或需在 L2 追加 inner Mixin |
| **语音频道调度** | `Optional<RoleVoiceHandle> voiceChannel()` | 反射访问 `io.wifi.starrailexpress.compat.TrainVoicePlugin.SERVER_API` |
| **临时假人生成** | `ServerPlayer spawnTransientDummy(DummySpec spec)` | 自建 `FakePlayer` 后再注入 `PlayerList#{load,save}` 阻止落盘（如 `qihai`） |
