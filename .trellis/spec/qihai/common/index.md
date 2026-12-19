# `qihai` — Common / Server Layer Index

> **模块**：`qihai`（Mod ID：`qihai`）· 目录 `mods/qihai` · 版本 `2.3`（固定发布产物 `qihai3.4.1.jar`）· 许可证 `GPL-3.0-only`
> **仓库**：`Appletrain/Train-Military-Technology-Invasion-DLC`（`main`）
> **上游依赖**：`star-rail-express` `5.1.0`（编译使用 `:api` 与 `:role-api`）、`habitrain-core` `2.2.0`（`:api`）、`shared-libs/`（`wathe`、`sre-lib`、`ratatouille`、`voicechat`）

---

## 1. 入口点与角色注册契约

- **Fabric Entrypoints**（`src/main/resources/fabric.mod.json`）：
  - `main`：`io.qihai.QihaiMod`（物品、实体、声音、词条、处理器、55+ 自定义 Payload 与训练场系统）
  - `client`：`io.qihai.client.QihaiClient`
  - `sre:role_bootstrap`：`io.qihai.role.QihaiRoleExtensionProvider`（提交 11 个角色的行为绑定，在 onCommitted 安装回调）
  - `sre:role_client_bootstrap`：`io.qihai.role.QihaiRoleClientExtensionProvider`（直觉与名牌颜色）
  - `voicechat`：`io.qihai.voice.QihaiVoiceChatPlugin`（小黑屋语音频道）
- 角色数据放在 `data/qihai/sre_roles/`，展示资源放在 `assets/qihai/sre_roles/`。角色行为只通过上述两个专用入口绑定。
- **11 个角色与机制归属**：
  - 安德森体系：`anderson_employee`（`EggRole`，中立独立胜）、`anderson_lurking_disguise_robot`、AR 猎鹰五职业（`ar_falcon_{assault,deadshot,thunder,blitz,recon}`）
  - 其他中立/杀手：`goc_agent`、`eleven_merchant`、`last_hope`（由「最后的希望？」修饰符复活登场）、`older_trapper`（杀手，覆写 `SRERole#getShopEntries()` 复用默认刀店）
- **Habitrain Core 2.2.0 原生能力对接**：
  - 最后的希望通过 GameLifecycleEvents.ALLOW_STOP 审核直接停局及自定义胜者，常规结算仍通过 AllowGameEnd 判断希望时刻。
  - **禁止自选卡**：`anderson_employee` 与 `last_hope` 通过 `RoleCompatibilityProfile.builder().canBeSelfSelected(false)` 原生拦截（替代旧版侵入 `RoleForceServiceImpl` 的私有 Mixin，且自动在抽奖自选卡 UI 中隐藏）。
  - **技能目标免疫**：`LastHopeSkillImmunityHandler` 通过 `SkillTargetGuardApi.registerServerGuard(...)` 接入核心统一守卫（替代 11 个重复服务端目标拦截 Mixin，自动继承核心 `8e97218` 非定向技能防误吞修复）。
  - **稀疏组件读写边界**：`AndersonSpectatorIdentityRestrict#clearAndersonPenalties` 使用 `ModComponents.DEATH_PENALTY.getNullable(spectator)` 只读判空，避免为无惩罚旁观者隐式分配稀疏槽位。

---

## 2. Mixin 与构建交付红线

- 训练假人实现 `TransientDummyMarker`，通过 `RoleActionContext.spawnTransientDummy` 设置初始位置并免除存档。下游发布物不包含 Mixin。
- `anderson_employee.json` 的 `spawn.min_players` 控制自然抽取的人数门槛，默认 30。保留管理员预约和强制分配。
- `last_hope.json` 的 `role_change_policy` 指向 `qihai:last_hope_active_guard`。服务端通过 `RoleChangeGuard.registerVeto` 绑定 `LastHopeRoleChangeGuard.denial`。存活时拒绝移除或改为其他身份，管理面板须先检查服务端授权，`runAllowed` 仅覆盖实际换角调用。救赎退款使用 `ADMIN_OR_REFUND`，检查点已恢复的玩家不重复退款。
  - 严禁针对 `com.habitrain.core.*` 私有实现类写 Mixin（由 `QihaiAdaptationAuditTest` 守卫）。
  - SREMurderGameMode.registerBeforeAssignment 在分配前接入管理员预约，RoleForceApi.applyReservation 只处理已授权的预约。失败时保留预约。
  - `AdminPanelPrebookHandler`、`RandomInnocentCivilianPicker`、`AndersonEmployeeSpawnHandler` 通过 `RoleSelectionRules.drawAdditional` 追加抽取，沿用当前上限、互斥关系和权重。
- **训练假人**通过 `src/main/resources/qihai.accesswidener` 开放 `Connection.channel` 与 `ServerCommonPacketListenerImpl.connection`。修改 `DummyClientConnection`、`DummyPlayPacketListener` 或 `TrainingDummyFakePlayer` 时同步检查这两项字段映射。
- **发布 JAR 保留依赖声明**。Fabric Loader 读取 `fabric.mod.json` 的 `depends`，其中包括 `fabricloader >=0.18.2`、`minecraft ~1.21.1`、`java >=21`、`fabric-api *`、`starrailexpress >=5.1.0`、`habitrain_core >=2.2.0`。已移除 `stripModDepends`。
- **交付**时保留 `mod_version=2.3` 与固定文件名 `qihai3.4.1.jar`。`assemble` 通过 `copyReleaseJar` 直接复制 `remapJar` 产物，优先使用 `-PappletrainDistDir` 指定的目录，默认写入已有的工作区 `dist/`，否则写入 `build/release/`。
- 在 `mods/qihai` 执行 `./gradlew clean build --no-daemon`。`test` 依赖 `stageTestRuntime` 和 `remapJar`。`QihaiAdaptationAuditTest` 检查发布包依赖、Access Widener、角色引导入口、客户端隔离和训练假人契约，拒绝残留 Mixin 和 `com/habitrain/` 桩。
