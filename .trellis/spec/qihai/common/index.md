# `qihai` — Common / Server Layer Index

> **模块**：`qihai`（Mod ID：`qihai`）· 目录 `mods/qihai` · 版本 `2.3`（固定发布产物 `qihai3.3.5.jar`）· 许可证 `GPL-3.0-only`
> **仓库**：`Appletrain/Train-Military-Technology-Invasion-DLC`（`main`）
> **上游依赖**：`star-rail-express` `5.0.0`（Scheme A `:dev` classifier）、`habitrain-core` `2.1.2`（Role Extension API `2.0` + `SkillTargetGuardApi`）、`shared-libs/`（`wathe`、`sre-lib`、`ratatouille`、`voicechat`）

---

## 1. 入口点与角色注册契约

- **Fabric Entrypoints**（`src/main/resources/fabric.mod.json`）：
  - `main`：`io.qihai.QihaiMod`（物品、实体、声音、词条、处理器、55+ 自定义 Payload 与训练场系统）
  - `client`：`io.qihai.client.QihaiClient`
  - `habitrain:role_extensions`：`io.qihai.role.QihaiRoleExtensionProvider`（注册全部 11 个角色）
  - `habitrain:role_client_extensions`：`io.qihai.role.QihaiRoleClientExtensionProvider`（直觉与名牌颜色）
  - `voicechat`：`io.qihai.voice.QihaiVoiceChatPlugin`（小黑屋语音频道）
- **11 个角色与机制归属**：
  - 安德森体系：`anderson_employee`（`EggRole`，中立独立胜）、`anderson_lurking_disguise_robot`、AR 猎鹰五职业（`ar_falcon_{assault,deadshot,thunder,blitz,recon}`）
  - 其他中立/杀手：`goc_agent`、`eleven_merchant`、`last_hope`（由「最后的希望？」修饰符复活登场）、`older_trapper`（杀手，覆写 `SRERole#getShopEntries()` 复用默认刀店）
- **Habitrain Core 2.1.2 原生能力对接**：
  - **禁止自选卡**：`anderson_employee` 与 `last_hope` 通过 `RoleCompatibilityProfile.builder().canBeSelfSelected(false)` 原生拦截（替代旧版侵入 `RoleForceServiceImpl` 的私有 Mixin，且自动在抽奖自选卡 UI 中隐藏）。
  - **技能目标免疫**：`LastHopeSkillImmunityHandler` 通过 `SkillTargetGuardApi.registerServerGuard(...)` 接入核心统一守卫（替代 11 个重复服务端目标拦截 Mixin，自动继承核心 `8e97218` 非定向技能防误吞修复）。
  - **稀疏组件读写边界**：`AndersonSpectatorIdentityRestrict#clearAndersonPenalties` 使用 `ModComponents.DEATH_PENALTY.getNullable(spectator)` 只读判空，避免为无惩罚旁观者隐式分配稀疏槽位。

---

## 2. Mixin 与构建交付红线

- **服务端/公共 Mixin（`qihai.mixins.json` `mixins[]`，20 项，`required: true`）**：
  - 严禁针对 `com.habitrain.core.*` 私有实现类写 Mixin（由 `QihaiAdaptationAuditTest` 守卫）。
  - `AdminPanelPrebookForceMixin` 仅注入 `SREMurderGameMode#assignRole`（SRE 5.0.0 已移除 `SREHideAndSeekGameMode`）。
  - 角色池过滤（`AdminPanelPrebookHandler`、`RandomInnocentCivilianPicker`、`AndersonEmployeeSpawnHandler`）以 `!role.isOtherModeRole()` 为准（SRE 5.0.0 已移除 `RepairRole`）。
- **产物与 `stripModDepends` 约定**：
  - 不擅自修改 `gradle.properties` 中的 `mod_version`（当前 `2.3`）与 `remapJar` 固定产物名 `qihai3.3.5.jar`。
  - `stripModDepends` 清除最终 JAR 内 `fabric.mod.json` 的 `depends`/`suggests`/`recommends`/`breaks`/`conflicts`，`copyReleaseJar` 在其后将最终成品复制到工作区 `dist/`。
- **验收命令**（在 `mods/qihai` 目录执行）：
  ```bash
  ./gradlew build publishToMavenLocal --no-daemon
  ```
  - 自动化守卫：`io.qihai.QihaiAdaptationAuditTest`（校验全部 Mixin 目标类与字节码注入点、无 `habitrain_core` 私有 Mixin、生产 JAR 去 `depends` / 无 `com/habitrain` 桩残留 / 无明文 Mojang Mixin 描述符、专用服公共字节码零客户端类泄漏、三语 JSON 完整）。
