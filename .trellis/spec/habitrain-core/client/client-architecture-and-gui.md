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

### 2.3 投票开局遮罩

`OptionVoteState.update` 收到地图结果后开启 `VoteLaunchSession`，确认进入 `STARTING` 才显示 `VoteLaunchTransitionScreen`。收到中止包时，即使尚未开屏也要清空等待。`VoteLaunchOverlayState.clear()` 同时释放活动标志、相机和环境音的宽限期，允许重复执行。`scheduleGrace(0L)` 只处理相机和活动标志，不能独自完成中止清理。成功转场保留相机 7 秒、环境音 500 毫秒的独立宽限期。

用 `SceneAmbientLifecycleTest` 校验两种屏蔽均解除。按 [客户端联调说明](../../../../mods/habitrain-core/verification/lifecycle/README.md#客户端投票和重试) 运行真实界面与集成服，检查收到中止后的首个客户端 tick 和下一轮投票。单独检查服务端 `LOBBY` 或客户端 `screen == null` 都会漏掉残留会话。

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
- **午夜卧铺·列车长机密乘务卷宗（`AppleRoleArchiveScreen` / `ArchiveLamp` / `ArchiveHardware3D` / `ArchiveItemModel3D` / `ArchiveMaterial` / `DecoArt` / `RoleArchiveBackdrop` / `RoleArchiveEdgeFx` / `RoleArchiveCatalog` / `RoleArchiveTabs` / `ArchiveSounds` / `RoleArchiveScreenshotSelfTest`）**：在 `HabiTrainCoreClient` 注册至 L1 `RoleIntroScreenRegistry`，全面替代已移除的上游 `RoleIntroduceScreen`；采用纯程序化 3D 网格（`DefaultVertexFormat.BLOCK` VBO，独立正交深度域 `DepthBase ∈ [145, 178]` 前后显式清空 `GL_DEPTH_BUFFER_BIT`，对 `blocks.png-atlas` 零像素占用）与核心着色器（`archive_lamp`、`archive_item`、`archive_material`）驱动材质与机械动画：
  - **左上角四段关节式 3D 旋压黄铜台灯（无悬浮提示）、关灯态单车窗由右至左 3D 掠过灯光与无缝交接光场、丁达尔微尘（`ArchiveLamp` + `ArchiveMaterial` + `RoleArchiveBackdrop` + `ArchiveHardware3D` + `ArchiveItemModel3D` + `archive_lamp` + `archive_item` + `archive_material`）**：每次进入界面默认处于**开灯状态**（`lampOn = true`，`lampPower = 1.0f`，台灯热区不弹出任何悬浮提示 Tooltip）；底座微缩至 `0.85x` 并向左上锚定，确保与深蓝皮革台账左上角 L 型黄铜包角及车票列在任意镜头机位下留有 `>= 18~22px` 胡桃木桌面净空；万向节球头以阻尼惯量实时朝向鼠标指针，开灯时驱动柔和聚光锥 + 漫射暖光池持续照亮约 `70%` 屏幕空间，并在台账之上渲染 56 颗受 `pow(beamField, 1.55) * smoothstep(0.08, 0.28, beamField)` 严格门控的暖金色空气微尘（`F6` 简洁模式自动关闭）；点击台灯切换至**关灯状态**（`lampOn = false`，`NightWindow.x = darknessFactor()` 从 `0 -> 1` 平滑过渡，开灯态恒为 `0.0f` 保持 100% 原貌不变）时，钨丝灯泡熄灭为冷灰烟熏玻璃，改由 `ArchiveLamp.computeTrainMoonlightState` 驱动 `NightWindow` 与 3D 网格 `NightMoon` 核心着色器 uniform，按真实 3D 车窗孔径射线投射与三灯周期晶格（`k ∈ {-1, 0, +1}`）模拟列车疾驰掠过轨旁路灯时单扇拱顶卧铺车窗投射进来的清冷光线：画面内任意时刻严格**不超过 1 个车窗倒影（`<= 1`）**，单向由右侧入场、掠过桌面与卷宗向左侧滑出消失（零左右往复摇摆），同时具备近窄远宽的 3D 透视梯形扩张、随入射角由右倾→正立→左倾连续旋转的射线斜切、3D 厚窗框壁厚遮挡缩窄与内嵌窗棂视差，并在前一束窗影滑出左缘余晖消退的同时由右侧平滑升起下一盏路灯的窗框漫射预兆光与斜向空气光束完成完整无缝的 C1 光线交接，且全桌面 3D 金属卡钳/包角/倒角物品/火漆与皮革纹理法线同步随掠过光线转向响应。
  - **关灯态克制微弱物品荧光、详情页底层发光眼眸阵营水印与局部淡荧光点缀（`DecoArt` + `RoleArchiveTabs` + `ArchiveItemModel3D` + `archive_item` `FluoGlow`）**：全部由 `ArchiveLamp.computeFluorescenceStrength(lampPower)` 严格门控——**开灯状态下强度恒为 `0.0f`（完全不可见）**；仅在关灯态唤醒：（1）职业列表车票道具摒弃夸张多层光环，仅在物品紧邻外围保留双层轻柔淡荧光薄晕与柔和 3D 倒角边缘微光；（2）右侧详情页底层（棉麻卷宗底纸之上、一切正文与卡片之下）由 `DecoArt#drawNocturnalFactionWatermark` 渲染对应 `14x17` 阵营图标的浅印背景水印，并按精确像素坐标令阵营图标双眸散发柔和荧光与眼部微光晕；（3）详情页仅在邮票标本/迷你火漆双眸、阵营徽签菱形指示点、当前章节跳转标签指示点与底线、章节标题小菱形、核心指令竖条、3D 配装/商店物品、结尾花饰及画框四角/龛位宝珠处点缀克制淡雅的微弱荧光。
  - **程序化 3D 做旧锈蚀金属卡钳与非矩形真裁切装饰画框（`ArchiveHardware3D` + `DecoArt` + `archive_lamp` + `archive_material`）**：`archive_lamp.vsh` 提取列归一化正交旋转矩阵 `rotMat` 彻底消除非等比 GUI 缩放对 Z 法线的压扁，并将网格局部三维顶点与法线 `vLocalPos` / `vLocalNormal` 直传片元着色器，确保金属拉丝纹理与边缘氧化铁红锈迹完全锚定在动颚三维网格上随开合俯仰同步运动（后置固定底座与扭簧拆分为独立 `MAT_WEATHERED_CLAMP_BACK` 暗色油润钢铜材质并后移至 `z = -1.6f` 防张开穿模）；右页顶部五阶装饰艺术金属大卡钳动颚采用 `MAT_WEATHERED_CLAMP`（大面积保持冷轧拉丝做旧金属、磨损亮边与铆钉凹凸立体高光，仅在右下肩角刃口、左下咬纸齿口局部与右上扇肋外斜切边三处不对称外缘点缀细碎铁红锈迹，中心面板零红斑且锈迹处彻底抑制镜面高光），点击或切换角色时严格遵循物理正向「张开抬起 (`[0, 0.36)`, `25°`) → 悬停换文 (`[0.36, 0.48)`) → 回弹闭合咬紧 (`[0.48, 1.0]`)」三段时序；`archive_material.fsh` 抽离精确解析 `dossierTripleFrameBaseSdf` 并新增 `DOSSIER_FRAME_CLIP_MASK`（`Shape == 30`），在正文渲染后先执行 `clearDepthBarrier()` 再沿四角内凹圆弧花饰与左/右/底部三处 `45°` 菱形龛位对滚动文字、装裱卡与 3D 标本实施非矩形真裁切防穿模。
  - **程序化 3D 浮雕倒角物品模型与动态机关（`ArchiveItemModel3D` + `archive_item`）**：将 2D 物品贴图经 `2x` 边缘保持与 `45°` 斜角桥接放大（`16x16 -> 32x32`）构建带 `45°` 斜切侧壁的 3D 浮雕网格，自动逐像素分类五种 PBR 材质（东方黄铜、烤蓝枪钢、水晶玻璃与动态微泡药液、胡桃木/软木、缎面哑光），实时接入 `BeamDir` 有向聚光场并补偿 `cameraPanX` 平移矩阵。
  - **2D 虚拟桌面镜头平移、纯净三栏分工、纯淡入淡出切换与名字下方吸顶章节标签栏**：固定宽幅三栏排布（`bookmarkOutW == 0`，左栏去除左侧外探书签装饰、上半部搜索框与模式选择矩阵，仅保留纯净阵营分类列；全局唯一搜索框置于中栏职业车票列表下方的底部皮革插袋空白区）配连续 `cameraPanX`（首次打开 `Filter Focus` 停留 `0` 完整呈现左栏筛选与车票列；对局运行中按 `U` 时，存活玩家或有身份玩家直达自身职业 `Detail Focus`，死亡旁观/创造玩家附身他人（`cameraEntity`）或准星对着有职业玩家按 `U` 时由 `RoleArchiveSpectatorTarget` 自动锁定对方职业并以 `FilterMode.ALL` 直达右侧 `Detail Focus`；屏幕左缘搭扣带配 `160ms` 防抖迟滞悬停左拉窥视）；彻底移除旧版两段式抽纸展开动效与 `+6px` 抽动位移，选中车票仅原位平滑插值 `selectRatio` 进行票面烫金与墨色淡入淡出，右侧详情长卷底纸静止不动、仅做 `340ms` 纯角色文本淡出与淡入（`t = 0.42` 卡钳张开峰值切换，零纵向弹跳 `rise == 0`）；去除详情页右侧外探书签与「不可随机」后方冗余商店按钮，将邮票右侧整合为「编号眉题 → 醒目角色大标题 → 阵营徽签与随机属性同基线元数据行」，并在其正下方构建切角章节跳转标签栏（`简介 → 故事 → 设定 → 详述 → 商店 → 配装 → 关联`，长卷下滚时无缝吸顶并与正文分界剪裁、双向 Scroll-Spy 联动），完整保留拼音/ID 搜索、Role v2 `RoleBookPage`、`RoleIntroduceScreenRefreshAccess` 与 `F6` 简洁模式。
- 休息区强置 `isGameActive=false`、`getShopEntries=[]` 并屏蔽金币 HUD 与选人控件。
- **对局背包 20% 纯黑中性压暗底幕（`InGameInventoryBackdrop` + `LimitedInventoryTicketMixin`）**：因 1.21.1 `Screen#renderTransparentBackground` 改读资源包 `inworld_menu_background.png`（SRE 资源包近乎全透 ~1.8%），且 15+ 职业选人 Mixin 在 `LimitedInventoryScreen#render` `@At("HEAD")` 早于 `renderBackground` 绘制分页文字，`LimitedInventoryTicketMixin` 通过 `@WrapMethod(method = "render")` 在最外层入口先调用 `InGameInventoryBackdrop.render` 绘制不写深度缓冲的 `20.0%` 纯黑中性遮罩（`0x33000000`，`alpha = 51/255`，常规模式 `110ms` `easeOutCubic` 过渡，`F6` 简洁/低动效模式即时 `0x33000000`），并覆写 `renderTransparentBackground` 屏蔽默认贴图遮罩防第三方资源包叠加双倍压暗，确保 3D 车厢场景与被动背景 HUD 柔和退后 20%，而左侧翼联单、中央票条与快捷栏物品、票券商店、全部职业选人分页文字及右下角邮票册均保持 100% 锐利无压暗。
- **对局背包左缘斜角微露式「乘员身份密笺」（`AppleInventoryCrewDocket` + `HabiUpstreamUiMixinCanceller`）**：在 `fabric.mod.json` 注册 MixinSquared `entrypoints.mixinsquared`（`com.habitrain.core.mixin.HabiUpstreamUiMixinCanceller`，位于非受管插件包且零 `@Mixin` 类直接引用）并在 `HabiTrainCoreClient` 同步置位 `RoleIntroScreenRegistry.setSuppressDefaultInventoryIntroOverlay(true)`，彻底停用上游左上/左下割裂纯黑框 `InventoryIntroductionRenderer`。`AppleInventoryCrewDocket` 挂载于 `LimitedInventoryTicketMixin` 对局视图（`habitrain$gameView()`，候车大厅与淘汰休息区自动隐藏），摒弃深色厚方框与侧边突兀抽屉把手按钮，改用一体式棉浆身份信笺（`DOSSIER_SHEET` + 微错位茶褐底衬副页 + 右上角拉丝黄铜回形曲别针与立体阵营火漆印鉴）：通过纯函数 `solveUiScale`（`[0.75, 1.55]`）与 `solveDocketBounds` 在**全分辨率与全 UI 缩放档位下默认将整张身份纸以 `22.5°..28°` 顺时针斜插于屏幕左边缘后方**（`countCornersInsideScreen == 1`，屏幕内严格仅斜露右上单角纸边、曲别针与阵营火漆印鉴，零遮挡快捷栏、票券商店、18+ 宽排职业选人头像、右下 `TicketMenuTray` 及左上心情 HUD / 左下语音图标）；仅当鼠标指针精确移上斜露纸角（`isPointOnPaper` 逆旋转精确多边形命中）时，由固定 `<= 2ms` 子步进的二阶柔顺临界阻尼弹簧 `stepSlideSpring`（抽出 `ω=9.4, ζ=0.96`，收纳 `ω=8.1, ζ=1.04` 配 `185ms` 离区迟滞）驱动整张身份纸沿微抬手腕弧线缓缓抽出并自然旋转扶正至 `0°` 锐利阅读位姿（支持半途平滑连续动量折返与单调扫掠热区走廊防抖）；左键点击信笺或任意随身词条签条（或按 `U` 键）经 `78ms` 按压反馈直达 `AppleRoleArchiveScreen` 对应详情页（右键固定/取消固定信笺，超出视口词条支持滚轮与滚动条拖拽，截断简介与词条在右侧浮现棉浆纸详述卡），`isClickOutsideBounds` 在旋转纸面热区内返回 `false` 防误丢弃手持物品。
  - **信笺阅读灯**由 `AppleInventoryCrewDocket.stepReadingLight` 控制。露角、抽出途中和回收时保持关灯，展开扶正并停稳后渐亮，低动效模式直接切换。`ArchiveMaterial.DocketLight` 让纸面与火漆共享信笺局部坐标，独立于档案页的整屏台灯和车窗光。`AppleInventoryCrewDocketTest` 覆盖开关时机。
- **对局背包四段单向垂直流、「午夜餐车·黄铜补给票匣」与「星夜快车·乘员坐席滑轨」（`TicketShopLayout` + `TicketShopRenderer` + `AppleInventoryPlayerStrip` + `InventoryShopLayoutAccess` + `PlayerSelectionShopLayoutMixin` + `RoleScreenHelperLayoutMixin`）**：
  - **四段零碰撞垂直预算（`TicketShopLayout`）**：严格按 `TopMargin (20px) -> ShopBox -> Gap (8px) -> HotbarStrip (32px) -> Gap (8px) -> PlayerStrip (50px, 存在选人时) -> BottomMargin (8px)` 单向排布（下方总预算由旧 `140px` 降至 `90px`）；采用均衡列数收敛 `columns = (count + totalRows - 1) / totalRows`（如 11 件商品由 `7+4` 自动收敛为 `6+5`，9 件由 `7+2` 收敛为 `5+4`）消除末行大面积不对称死区；超出屏幕可容纳行数（`1..3` 行）时绝不退回无底板裸图标，改为固定最大可见行数并在 `ShopBox` 内启用 `2px` 纵向黄铜细轨与平滑滚轮滚动（上方滚商店、下方滚选人，热区严格隔离）。
  - **三层材质与明度海拔票匣（`TicketShopRenderer`）**。Level 0 深摩洛哥皮革切角主匣（`0xF2111A30 -> 0xF5090E1C` + `4px` 切角双线拉丝黄铜边框与四角铆钉 + `22px` 暗色铭牌横梁）。标题居中，不显示金币或代币余额，标题单侧留白不足 `18px` 时隐藏左侧菱形。Level -1 内缩 `5px` 丝绒凹槽（`TicketArt` 低透明度正弦防伪钞纹 + 末行差 1 格两侧黄铜导轨暗纹）。Level +1 `48×52` 竖版撕票存根卡（顶部 `12px` 低饱和度 `WEAPON`/`TOOL`/`POISON` 类型色带、中部内凹圆环衬托 `16×16` 物品、左右真 `2px` 半圆打孔缺口与虚线、底部严格 `1.0f` 原生整数像素标价彻底杜绝 `0.85f` 笔画断裂，余额不足/冷却态降饱和度配柔和珊瑚红标价）。
  - **跨模组零耦合横向滚轮乘员坐席条（`AppleInventoryPlayerStrip`）**：彻底淘汰各模组 `30×30` 绿毒药底框与 `上一页 / 下一页` 原版翻页按钮，自动扫描收编 `noellesroles`、`habitrain-core`、`habi-role-port`、`paths-role`、`xiaoyu` 等全部选人/选死因 `Button`（保留 100% 原 `onPress` 与 `mouseClicked` 左/右键发包语义，含吉良右键 `90` 引爆）并将 `extraDrawer` 提示文本收拢至坐席条顶栏；重绘为 `28×34` 切角黄铜铭牌（上部 `18×18` 黄铜镶边头像 + 下部紧凑状态签 `同伙` / `已标` / `已选` / `淘汰` / 冷却 / 缝合进度条，悬停上浮 `-2px` 并在裁切区外上方浮现完整玩家名车票签）；溢出时 `enableScissor` 严格暴露 `N + 0.5`（默认 `7.5`）张铭牌宽度作为自然半露暗示，配左右 `14px` 午夜蓝渐变遮罩、可点击微黄铜箭头 `‹ / ›`、底边 `2px` 比例滑轨、`-scrollY + scrollX` 指数阻尼（`rate = 18`）与停滚 `120ms` 近邻吸附，支持鼠标拖拽与键盘 `← / → / Enter` 操作，并与左缘 `AppleInventoryCrewDocket` 及右下 `TicketMenuTray` 全分辨率零重叠。
- `GuiGeo.CachedMesh`、`ArchiveLamp`、`ArchiveHardware3D`、`ArchiveItemModel3D` VBO 与 `StampArt` 归当前 `Screen` 生命周期管理，切简洁模式（`F6`）/重建/`removed()` 必须调用 `releaseResources()` 统一释放；`habitrain$renderSafely` 异常时回滚 `PoseStack` 与 `RenderSystem` 并即时回退上游原生界面。

### 4.3 `RoundWelcomeHud` 登车报幕
1. `RoundWelcomeHudMixin` 读取上游本局公布的 `RoleAnnouncementText`，保留亡命徒分支与地图介绍，禁止回查隐藏身份。职责优先使用 `hud.habitrain_core.boarding.goal.<path>` 短译文，带参数的动态目标保留原值。按当前字体排至两行，完整目标仍在角色档案内。旧水印字段只保留 `@Shadow` 兼容声明。
2. `OptimizedTextRenderer` 会为 `FillAction`、`TextAction` 和 `BlitAction` 记录矩阵。黄铜装饰用 `FakeGuiGraphics.fill`，渐变贴图用 `innerBlit`，避免使用不记录矩阵的 `hLine` 和 `vLine`。原版 `Font` 会将 `alphaInt < 4` 视为不透明，`withAlpha` 返回 `0` 时跳过文字绘制。
3. `RoundTextRenderer.tick()` 在 `welcomeTime == 200` 触发 `UI_RISER` 后才递减计时。`RoundWelcomeAudio` 只用报幕公布的职业 ID，经 `SreRoleResolver` 和 `RoleFactionDisplay` 选择七个阵营各自的 `round_boarding_<faction>.ogg`。亡命徒模式、缺失或无法解析的职业统一播放 `round_boarding.ogg`。每次只播放一条预加载的 7 秒立体声混音，拦截开局钢琴和尾音；胜负钢琴单独由结算转场门控。`RoundWelcomeHudRenderer` 以 `200 - welcomeTime` 计算已播放的 tick，职业、职责、人数、跳跃规则和收扣分别从第 14、21、56、98、127 tick 起显示或收回，第 140 tick 结束。保留上游剩余 60 tick，其他监听者仍依赖 `OnRoundStartWelcomeTimmer`。重开、结算和断线时停止旧报幕。
4. 上游先画报幕，再画时钟与安全时间。地图跳跃规则通过 `CommonHudRenderCallback` 在安全时间后绘制，推进并提交 `TrainHudChrome` 顶部游标，给事件进度条留位。`RoundWelcomeHudRendererTest` 覆盖音轨解码、揭晓顺序、低动效、长文本与透明度。

### 4.4 `GameEndTransitionScreen` 结算配乐

- `GameEndAudio` 在第一个结算包确定音轨，只读公开的 `winStatusName` / `customWinnerId`，不能按本地胜负、MVP、标题或颜色选曲。`PASSENGERS` / `TIME` 共用乘客版；`KILLERS`、`GAMBLER`、`RECORDER`、`NIAN_SHOU` 各有对应主题；`CUSTOM` 识别 `recorder`、`sin_greed`、`sin_sloth` 及其规范命名空间，未匹配时播放通用版。
- 结算屏只播放一次 `last_stop.intro`，胜方盖章时启动 `last_stop.theme.*`。MVP 开始浮现时才从胜方主题交叉淡入站钟和金属摩擦；双心跳与完全显形后的两次红脉冲共用时点。退场先淡出配乐，点燃时显式停止剩余配乐，只播一次短促、无混响的点火纸响；此后余灰阶段不播放结算音效。游戏走 `MASTER`（上游静音了 `MUSIC`）；屏幕移除、连接重置或新局开始停止所有结算声音。`OnGameFinishedClient` 仍负责正常交还，不提前切断片尾。
- `RoundWelcomeHudMixin` 只在当前结算屏已接管音频时拦截 `UI_PIANO_WIN` / `UI_PIANO_LOSE`；未打开该屏时保留上游行为。结算包更新不能重播；仅有环境就绪包时不重新启动本局声音。资源以 `assets/habitrain_core/sounds/last_stop/` 为准，重制方法见模组内 `tools/last_stop_audio/README.md`。

---

## 5. 特色职业客户端、透视与角色 v2 客户端

- **`HabiRoleClientHooks`**：色欲本能高亮（`0xCC3399`）、色欲复活界面 tick、暴怒球棒撬门 `AttackBlockCallback`、暴怒狂暴 HUD（`8e97218` 将 `bottom` 从 `guiHeight - 20` 上移至 `guiHeight - 54`，与 SRE 5.0.0 右下角 HUD 抬升协同避让）。
- **无人机操作员（`client/drone/**` + 20 个 `Drone*Mixin`）**：FPV 期间以 `priority = 400` 拦截原生输入与 `KeyMapping`（仅放行 `ESC`/`F2`/`F11`），由 `DroneClientMixinContractTest` 守卫字节码契约。
- **人偶裁缝（`client/tailor/**`）**：绝不向 `ClientLevel` 注入假玩家实体；`refreshHighlight` 仅在渲染线程执行并加 `resolving` 重入守卫，在 `finally` 还原坐标。
- **疾风精神音频增强（`SwiftWindPsychoAudioBoost`）**：在 `SoundBufferLibrary.getCompleteBuffer` 一次性施加 `2.8` 增益 + `tanh` 软限幅并上混立体声，全图 `Attenuation.NONE` 播放。
- **任务点透视（`TaskOverlayDrawer`）**：严禁把透视绘制放进 `@Mixin` 类内；`AFTER_TRANSLUCENT` 入队、`LAST` 先 `drain()` 再直绘，显式使用 `MAIN_TARGET` + `GL_ALWAYS` 并在 `finally` 恢复 `GL_LEQUAL` 与 `lineWidth=1.0f`。
- **角色 v2 客户端（`client/role/**`）**：`RoleActionClientSession.clear()` 仅清在途 `pending`、严禁清 `pushListeners`；`RoleStateClientCache` 以服务端单调 `revision` 裁决最新值；`RoleScreenDispatcher#open` 强制 `mc.isSameThread()`；`RoleScreen` 统一接入 L1 `SleeperModalChrome`「星夜快车 · 乘务调度卷宗」零贴图纯程序化 2D 底座（与 `ConspiratorScreen`、`GuessRoleScreen`、`RecorderScreen`、`CourierPlayerSelectScreen`、`MercenaryContractScreen`、`GodfatherRecruitScreen` 共用 `35%` 中性压暗底幕、午夜摩洛哥皮革 `6px` 切角双线拉丝黄铜匣体、`26px` 顶栏铭牌、无边框内凹拼音/首字母搜索槽、`44×54` 乘员档案卡 / `96×28` 职业车票存根卡、无翻页键连续滚轮剪裁视口与 `F6` 低动效桥接），完整保持 `RoleScreenSession` 单次回调语义。
