# `qihai` — Client Layer Index

> **入口**：`io.qihai.client.QihaiClient`（`client` entrypoint）· `io.qihai.role.QihaiRoleClientExtensionProvider`（`habitrain:role_client_extensions`）
> **客户端 Mixin**：`qihai.mixins.json` `client[]`（16 项，`required: true`）

---

## 1. 客户端核心契约（SRE 5.0.0 + Habitrain Core 2.1.2）

- **枪械共享换弹键（`QihaiReloadKeybind`）**：
  - SRE 5.0.0 已移除 `InputHandler.sniperReloadKeybind`，由 `io.qihai.client.QihaiReloadKeybind` 统一声明静态常量 `key.qihai.reload`（默认 `GLFW.GLFW_KEY_R`，分类 `category.qihai`），在 `QihaiClient#onInitializeClient()` 注册，供 `SemiAutoPistolKeybinds`、`MechanicalRifleKeybinds`、`SemiAutoRifleClientHandler` 共享。
- **技能目标免疫客户端守卫**：
  - `LastHopeSkillImmunityClient.register()` 在 `QihaiClient` 中向 `SkillTargetGuardApi` 注册 UUID 与 Entity 客户端守卫（替代原 `LastHopeClientAbilityTargetMixin` 与 `LastHopePointerTargetMixin`）。
- **头像选择屏与阴谋家界面 Mixin 边界**：
  - `LastHopeConspiratorScreenMixin#qihai$filterLastHopeRoles` 注入 `ConspiratorScreen#initRoleSelection` 的第 2 次 `List.removeIf`（`ordinal = 1`，SRE 5.0.0 共 2 次调用，受 `QihaiAdaptationAuditTest` 字节码断言保护）。
  - `LastHopeAvatarSelectScreenMixin$Mercenary` 使用 MixinExtras `@WrapOperation` 包裹 `MercenaryContractScreen#refreshPlayers` 的 `List.sort` 过滤存活的「最后的希望」，避免在空列表初始化时误判跳过。
- **专用服类隔离与单机双端同 JVM 隔离**：
  - 公共包外唯一客户端辅助类为 `@Environment(EnvType.CLIENT)` 标注的 `io.qihai.role.AndersonEmployeeCorpseLootClient`，仅在 `EnvType.CLIENT` 分支触发；其余公共字节码由 `QihaiAdaptationAuditTest#serverCommonClassesDoNotLeakClientClassReferences` 强制零客户端引用。
  - `TrainingGroundZone` 与 `TrainingGroundEditSelection` 将 `clientActive`/`clientState` 与服务端静态状态隔离，`ClientPlayConnectionEvents.DISCONNECT` 仅清理客户端缓存，不污染单机集成服务端状态。
- **HUD 布局**：
  - `AndersonEmployeeHud` 绘制在左下角（`x = 10, y = guiHeight() - 50`），与 SRE 5.0.0 右下角 `BOTTOM_RIGHT_HUD_LIFT = 34` 无重叠冲突。
