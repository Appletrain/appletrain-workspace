# Client Architecture, GUI & Role UX (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/java/com/habitrain/core/client/{HabiTrainCoreClient,ClientLifecycleHandler,ClientConnectionSession,ClientSessionResetPolicy,NetworkReceiverRegistrar,ShaderMonitor}.java`、`client/config/ClientVisualPreferences.java`、`client/gui/menu/**`、`client/menu/**`、`client/drone/**`、`client/tailor/**`、`client/audio/SwiftWindPsychoAudioBoost.java`、`client/render/{TaskOverlayDrawer,GameRunningCache}.java`、`client/role/**`。

---

## 1. `HabiTrainCoreClient#onInitializeClient()` 装配顺序

`HabiTrainCoreClient` 为纯组装入口，严格按以下顺序装配（客户端 SPI 绝不可挪到 common）：

1. **内置必启语言包**：`ResourceManagerHelper.registerBuiltinResourcePack("habitrain_core:language_fixes", ALWAYS_ENABLED)`，返回 `false` 直接抛 `IllegalStateException`。
2. **配置会话与提交协议**：`ConfigManager.getInstance().installClientSession()` → `ClientConfigSubmission.init()`。
3. **6 个客户端 SPI 槽位（必须在 `CoreLifecycleScope.run(...)` 内）**：
   - `CoreSpi.installSceneClient(SceneRenderRuntime.getInstance())`
   - `CoreSpi.installMenuGateClient(MenuGateClientBridgeImpl.INSTANCE)`
   - `RoleSpi.installClientExtension(RoleClientExtensionRegistry::new)`
   - `RoleSpi.installActionClient(() -> RoleActionClientSession.INSTANCE)`
   - `RoleSpi.installStateClient(() -> RoleStateClientService.INSTANCE)`
   - `RoleSpi.installScreenClient(() -> RoleScreenDispatcher.INSTANCE)`
4. **本地偏好与早期预热**：`ClientVisualPreferences.load()`；仅当 `isKineticBootUiEnabled()` 为真时启动 `HabiBootAudioEngine.preloadAsync()` 与 `HabiKineticAtlas.preloadAsync()`。
5. **着色器与微震**：`TicketShaders.register()`、`SceneShaders.register()`、`WorldRenderEvents.START` 挂 `SceneCameraShakeRenderer::apply`。
6. **网络与光影监控**：`NetworkReceiverRegistrar`、`ShaderMonitor`。
7. **HUD 与快捷键**：`HudRegistrar`、`EliminatedRestPromptState`、`EliminatedRestCommandTip`、`SpectatorRoleFactionHud`。
8. **透视最终通道**：`TaskOverlayDrawer.registerFinalPass()`（`START` 清队列，`LAST` 直绘）。
9. **场景渲染与结算展板**：`WorldRenderEvents.AFTER_TRANSLUCENT` 先 `SceneRenderRuntime.render(ctx)`，**随后在其锁外**调 `SceneBuildScheduler.getInstance().pump()`（硬不变量：`render` 为 `synchronized` 且无活动场景早退，预取泵绝不进锁且无场景时仍须推进）；随后挂 `SceneToolSelectionRenderer`、`ReplayBoardRenderer`、`SceneToolHud`、`SceneOriginPlacementController`、`SceneViewDistanceWarningController`、`SceneClientTicker`、`SceneResourceReloadListener`、`BuiltinClientSceneAdapters`。
10. **职业与扩展客户端钩子**：`HabiRoleClientHooks`、`DollTailorClient`、`IdiotClient`、`DroneOperatorClient`、`RoleClientExtensionHooks`、`RoleActionClientSession.registerTick()`。
11. **生命周期总管**：`ClientLifecycleHandler(shaderMonitor)`、`ReplayAudioSelfTest.initIfRequested()`、`RoleArchiveScreenshotSelfTest.initIfRequested()`。
12. **被动兼容**：`InstinctCacheFixMixin` 在 `<clinit>` 将 `SREClient.cachedHighLightMap` 替换为 `ConcurrentHashMap` 防多线程 CME。

---

## 2. `ClientLifecycleHandler`、连接代次与单机双端隔离

### 2.1 连接代次守卫（`ClientConnectionSession`）
- `INIT` 早于 `Minecraft#getConnection()` 暴露，`begin(handler)` 抢占活跃会话；所有 S2C 接收器统一走 `ClientConnectionSession.executeIfConnected(ctx, task)` 切回渲染线程并三重校验 `isCurrent(expected) && client.getConnection() == expected && expected.getConnection().isConnected()`。
- `DISCONNECT` 通过 `AtomicReference<Runnable>` 投递清理并在渲染线程 `END_CLIENT_TICK` 兜底排空；若新连接 `INIT` 先到则取消旧残留清理。

### 2.2 五大生命周期清理边界与单机同 JVM 隔离（`ClientSessionResetPolicy`）
1. **`CLIENT_STOPPING`**：释放 `ClientVisualPreferences.flushAndShutdown()`、`HabiWorldEntrySession.abort(client, false)`、`HabiBootAudioEngine.shutdown()`、`HabiKineticUiController.onWorldJoinedOrShutdown(true)`、`HabiTunnelAtlas.shutdown()`、`HabiKineticAtlas.shutdown()`、`GuiGeo.closeSharedBuffer()`、`MapVotePreviewCache`/`FilePicker.shutdown()`、`CustomTitlePanoramaRenderer.release()`、`SceneRenderRuntime.reset()`、`SceneBuildScheduler.reset()`、`SceneAssetCache.shutdown()`、`ReplayHistoryClient.shutdown()`、`ReplayAudioPlaybackController.shutdown()`。
2. **`INIT`**：`ConfigManager.markClientConnected()` + `resetState(clearEspCaches=true, reloadLocalConfig=false, matchFinished=false, clearMapCaches=true)`。
3. **`JOIN`（首包 snapshot 可能已到达，严禁清 ESP 缓存与握手快照）**：仅当 `!HabiWorldEntrySession.getInstance().shouldDeferJoinCleanup()` 时立即释放启动/进服图集与音频；若三幕进服动画进行中，延后至 Act 3 结束统一释放；始终释放 `HabiLoadingScreenTextures`、`CustomTitlePanoramaRenderer` 并启动 `shaderMonitor`。
4. **`DISCONNECT`（单机集成服双端同 JVM 铁律）**：
   - `integratedHost = (Minecraft.getInstance().getSingleplayerServer() != null)`：
   - `reloadLocalConfigOnDisconnect(integratedHost) == !integratedHost`：联机专服断线重载本机 `habitrain_core.json`；**集成服主机断线禁止重载**，防止覆盖同 JVM 共享的单机服务端内存配置。
   - `MenuAccessGuard`、`RoleStateClientCache`、`RoleHandshakeState`、`RoleSnapshotState`、`SceneOriginPlacementController` 属**连接级**状态，仅在 `INIT`/`DISCONNECT` 清空，**对局结束（`matchFinished=true`）必须保留**。
5. **`OnGameFinishedClient` / `OnGameStartedClient`**：
   - `OnGameFinishedClient` 必须先 `GameEndTransitionScreen.markGameFinished()` 再 `resetState(..., matchFinished=true)`，场景走 `onMatchFinished()` 而非整连接 `reset()`。
   - `OnGameStartedClient` 必须调 `SceneRenderRuntime.stopPreview()`、停止回放音视频/导出并失效 `GameRunningCache`。

---

## 3. `ShaderMonitor` 与 `ClientVisualPreferences`

- **`ShaderMonitor`**：零编译期 Iris 依赖；用 `FabricLoader.isModLoaded("iris")` + 纯反射缓存 `net.irisshaders.iris.Iris` 至 `ClientStateHolder`。**必避陷阱**：Iris 关闭光影后 `getShaderPackName()` 仍返回上次包名，必须先验 `areShadersEnabled()`，为 `false` 一律报 `""`。JOIN 上报、600t 轮询、响应 `ShaderReportRequestPayload`。
- **`ClientVisualPreferences`（`config/habitrain_core-client.json`）**：统一收纳本机视觉/音频偏好，无锁读 `volatile Snapshot`，`WRITE_LOCK` 夹取并由守护线程去抖 `150ms` 异步写盘；滑块拖动走 `preview*` 仅改内存，松手或 `CLIENT_STOPPING` 强制落盘。

---

## 4. 配置中心 GUI、车票背包与 HUD

### 4.1 配置中心（`client/gui/menu/**`、`ClientConfigSubmission`、`MenuPermissions`）
- 4 种 `AccessMode` 对应 4 个服务端 `ConfigUpdateScope`：`FULL`、`TASK_SETTINGS_ONLY`、`MAP_VOTE_ONLY`、`SCENE_SETTINGS_ONLY`。
- `ConfigMenuScreen` 的 `init()` 与 `removed()`/`onClose()` 必须配对 `beginClientEditing()` / `endClientEditing()` 并重置 `ConfigUpdateContext`。
- 纯客户端本地页（`OutGameTitlePanoramaPage`、`ScenePerformancePage`）覆写 `canSave() == false` 并直写 `ClientVisualPreferences`。
- **权限判定**：`serverDedicated` 必须来自服务端下发的 `MenuGatePayload`，严禁用 `getConnection() != null && getSingleplayerServer() == null` 猜测专用服（会误伤局域网客人）。
- **`ClientConfigSubmission`**：即使单机主机也走 C2S 增量补丁（`protocol=1`, `MAX_BYTES=30_000`），单飞提交、15s 超时/断线保留草稿、`CONFLICT` 呈现放弃并重载选项。

### 4.2 车票背包、票券商店、角色档案册与 `InventoryMenuClientApi`
- `TicketInventoryLayer`（候车票券大厅）与 `TicketMenuTray`（局内印章册）：保留上游隐藏按钮避免破坏第三方 Mixin；`InventoryMenuEntryPatcher` 恢复 SRE 5.0.0 移除的 `map_rotation` 入口；`TaskSettingsMenuEntriesMixin` 动态注入 `InventoryMenuClientApi`（API `2.5`）的 `hubEntries()` 与 `inGameEntries()`（如 `habitrain_lottery` 衣柜入口）。
- **午夜卧铺·列车长机密乘务卷宗（`AppleRoleArchiveScreen` / `DecoArt` / `RoleArchiveBackdrop` / `RoleArchiveEdgeFx` / `RoleArchiveCatalog` / `RoleArchiveTabs` / `ArchiveSounds` / `RoleArchiveScreenshotSelfTest`）**：在 `HabiTrainCoreClient` 注册至 L1 `RoleIntroScreenRegistry`，全面替代已移除的上游 `RoleIntroduceScreen`；贯通 `RailArt`（午夜蓝摩洛哥皮革台账与拉丝东方黄铜）、`TicketArt`（象牙白/普尔曼勃艮第红/头等烫金打孔车票与撕票补给存根）及 `StampArt`（齿孔邮票标志性道具肖像与朱红波浪铁路邮戳/状态印章），搭配胡桃木检票桌面与黄铜阅读灯漫射暖光、浅底高对比深棕印刷油墨自动重映射（`RoleArchiveTabs.editorialInk`，保留 `\uE781` 原色金币字形）及静默阅读动效预算（仅翻阅切换 280ms 瞬态微闪，静止阅读 0 路周边动画）；保持渐进式三栏折叠交互（`01 分类与筛选` 收起停靠 `» 筛选`、`02 角色列表` 压缩跟移、详情页签按 `简介 → 故事 → 设定 → 详细介绍 → 商店 → 初始物品` 左至右排序），原生支持 Role v2 `RoleBookPage`、`RoleIntroduceScreenRefreshAccess` 热刷新与 `F6` 简洁模式偏好。
- 休息区强置 `isGameActive=false`、`getShopEntries=[]` 并屏蔽金币 HUD 与选人控件。
- `GuiGeo.CachedMesh` VBO 与 `StampArt` 归当前 `Screen` 所有，切简洁模式（`F6`）/翻页/重建/`removed()` 必须 `releaseResources()`；`habitrain$renderSafely` 异常时回滚 `PoseStack` 与 `RenderSystem` 并即时回退上游原生界面。

### 4.3 `RoundWelcomeHud` 两大硬约束
1. 上游 `OptimizedTextRenderer` 仅对 `FillAction`/`TextAction` 捕获 `PoseStack` 矩阵（`hLine`/`vLine` 不捕获），所有几何装饰必须用 `FakeGuiGraphics#fill(...)` 绘制。
2. 原版 `Font` 在 `alphaInt < 4` 时会把透明字当 `0xFF` 实色渲染导致闪烁；`withAlpha(rgb, alpha)` 在 `alphaInt < 4` 时返回哨兵 `0` 并跳过绘制。

---

## 5. 特色职业客户端、透视与角色 v2 客户端

- **`HabiRoleClientHooks`**：色欲本能高亮（`0xCC3399`）、色欲复活界面 tick、暴怒球棒撬门 `AttackBlockCallback`、暴怒狂暴 HUD（`8e97218` 将 `bottom` 从 `guiHeight - 20` 上移至 `guiHeight - 54`，与 SRE 5.0.0 右下角 HUD 抬升协同避让）。
- **无人机操作员（`client/drone/**` + 20 个 `Drone*Mixin`）**：FPV 期间以 `priority = 400` 拦截原生输入与 `KeyMapping`（仅放行 `ESC`/`F2`/`F11`），由 `DroneClientMixinContractTest` 守卫字节码契约。
- **人偶裁缝（`client/tailor/**`）**：绝不向 `ClientLevel` 注入假玩家实体；`refreshHighlight` 仅在渲染线程执行并加 `resolving` 重入守卫，在 `finally` 还原坐标。
- **疾风精神音频增强（`SwiftWindPsychoAudioBoost`）**：在 `SoundBufferLibrary.getCompleteBuffer` 一次性施加 `2.8` 增益 + `tanh` 软限幅并上混立体声，全图 `Attenuation.NONE` 播放。
- **任务点透视（`TaskOverlayDrawer`）**：严禁把透视绘制放进 `@Mixin` 类内；`AFTER_TRANSLUCENT` 入队、`LAST` 先 `drain()` 再直绘，显式使用 `MAIN_TARGET` + `GL_ALWAYS` 并在 `finally` 恢复 `GL_LEQUAL` 与 `lineWidth=1.0f`。
- **角色 v2 客户端（`client/role/**`）**：`RoleActionClientSession.clear()` 仅清在途 `pending`、严禁清 `pushListeners`；`RoleStateClientCache` 以服务端单调 `revision` 裁决最新值；`RoleScreenDispatcher#open` 强制 `mc.isSameThread()`。
