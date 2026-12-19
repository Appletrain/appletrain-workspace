# `qihai` — Client Layer Index

> **入口**：`io.qihai.client.QihaiClient`（`client` entrypoint）· `io.qihai.role.QihaiRoleClientExtensionProvider`（`sre:role_client_bootstrap`）
> 客户端 Mixin 已清零。假人皮肤通过 OnGettingPlayerSkin 的档案回调处理，标记与卡片可见性及潜伏旁观名牌通过 OnRenderRoleName 处理。

---

## 1. 客户端核心契约（SRE 5.1.0 + Habitrain Core 2.2.0）

- `catalog_visibility.show_in_introduce_screen` 控制玩家图鉴可见性。暂时隐藏期间，即使开启实验开关，`goc_agent` 和 `eleven_merchant` 也只在已授权的管理面板中可见。收到权限同步后重建目录并清除失效选择，注册表保留这两个 ID。

更老的设陷者在禁移动、禁转向和禁使用同时生效时通过 ClientInputLockApi 锁定快捷栏和副手。大厅、创造和旁观不受影响。

- **枪械共享换弹键（`QihaiReloadKeybind`）**：
  - SRE 5.0.0 已移除 `InputHandler.sniperReloadKeybind`，由 `io.qihai.client.QihaiReloadKeybind` 统一声明静态常量 `key.qihai.reload`（默认 `GLFW.GLFW_KEY_R`，分类 `category.qihai`），在 `QihaiClient#onInitializeClient()` 注册，供 `SemiAutoPistolKeybinds`、`MechanicalRifleKeybinds`、`SemiAutoRifleClientHandler` 共享。
- **技能目标免疫客户端守卫**由角色客户端引导入口调用 `QihaiClient.registerRoleHooks()`，在其中通过 `LastHopeSkillImmunityClient.register()` 安装。头像选择等界面通过 `TargetSelectionFilter.registerClientUuidBlocker` 过滤目标，技能判定通过 `SkillTargetGuardApi.registerClientUuidGuard` 和 `registerClientEntityGuard` 覆盖 UUID 与实体两条路径。
- **专用服类隔离与单机双端同 JVM 隔离**：
  - `QihaiRoleClientExtensionProvider` 与 `AndersonEmployeeCorpseLootClient` 标注 `@Environment(EnvType.CLIENT)`。其余公共字节码由 `QihaiAdaptationAuditTest#compiledBytecodeHasZeroAwtReferencesAndZeroServerClientLeaks` 强制零客户端引用。
  - `TrainingGroundZone` 与 `TrainingGroundEditSelection` 将 `clientActive`/`clientState` 与服务端静态状态隔离，`ClientPlayConnectionEvents.DISCONNECT` 仅清理客户端缓存，不污染单机集成服务端状态。
- **HUD 布局**：
  - `AndersonEmployeeHud` 绘制在左下角（`x = 10, y = guiHeight() - 50`），与 SRE 5.0.0 右下角 `BOTTOM_RIGHT_HUD_LIFT = 34` 无重叠冲突。
