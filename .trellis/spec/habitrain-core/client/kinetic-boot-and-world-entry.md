# Kinetic Boot UI, World Entry & Loading Performance (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/java/com/habitrain/core/client/title/**`、`client/loading/**`、`client/mixin/{VanillaLoadingOverlay,StarRailExpressTitleScreen,ScreenPanorama,VanillaLevelLoadingScreen,VanillaReceivingLevelScreen,WorldEntry*,LoadingEventLoop,WorldOpenFlows,TextureAtlasUpload,SimpleReloadInstance,SoundEnginePrewarm,MusicManager,BootSoundSuppress}Mixin.java`、`src/test/java/com/habitrain/core/client/title/Habi{BootUiLogic,LoadingPerfStage1,LoadingStage2,WorldEntry}Test.java`。

---

## 1. 总开关与零副作用回退铁律

- **开关计算**（`HabiKineticUiController`）：
  - `isKineticLoadingEnabled()` = `ClientVisualPreferences.isKineticBootUiEnabled() && !SREClientConfig.instance().disableCustomLoadingScreen`
  - `isKineticTitleEnabled()` = `ClientVisualPreferences.isKineticBootUiEnabled() && !SREClientConfig.instance().disableCustomTitleScreen`
- **关闭时严格零副作用**：
  - `HabiTrainCoreClient` 不启动 WAV/Atlas 预热线程；
  - 加载屏回退至 `HabiLoadingScreenTextures`，标题背景回退至 `CustomTitlePanoramaRenderer`；
  - `HabiLoadingFramePumper` 所有时间片、泵帧与休眠调整立即返回原版行为；`WorldOpenFlowsMixin` 直接同步走原版 `WorldLoader.load`。

---

## 2. Kinetic Boot UI v3 架构（`client/title/`）

### 2.1 状态机与音画锁相（`HabiBootSession` & `HabiRealProgressTracker`）
- **状态机**：`IDLE → BOOT_LOADING → READY_STANDBY → DEPARTING → STATION_01`。
- **关键时序常量**：`COVER_FULL = 0.90s`、`SPLIT_AT = 1.20s`、`EXIT_DUR = 1.88s`、`MIN_BOOT_READY_TIME = 2.65s`、`MAX_TIMELINE_DT = 0.05s`、`AUDIO_SYNC_MAX_WAIT_SEC = 1.5s`、`AUTO_ENTER_DELAY = 0.85s`。
- **音画锁相与真实 5 桶进度**：开场挂起等待音频真实出声（上限 `1.5s`）；出声后单调锁定可听时钟；`HabiRealProgressTracker` + `SimpleReloadInstanceMixin` 按 5 桶聚合真实重载进度，**硬不变量**：`reload.isDone() && atlasReady` 为假时进度封顶 `0.98`，绝不伪造 100% READY。

### 2.2 双套图集异步烘焙、24-bit 深度裁剪与 5-stem / 独立深缓冲音频
- **`HabiKineticAtlas`（2x DPI 矢量与字体图集）** & **`HabiTunnelAtlas`（32 张进服三幕图集）**：后台守护线程烘焙为原生字节序 RGBA，渲染线程按时间预算渐进 `_texSubImage2D` 上传并在上传后置空 CPU 缓冲；`dispose()` 递增 `generation` 取消在途 Future、关闭 GL 纹理并释放 `sharedUploadScratch`。
- **`HabiKineticGfx`（虚拟 `1920x1080` 合批渲染器）**：使用 **24-bit 深度缓冲**做多边形/星形裁剪（而非 Stencil），保证 Vanilla/Sodium/Iris 通用；`beginFrame()`/`endFrame()` 必须在 `try/finally` 配对恢复 GL 状态。
- **`HabiBootAudioEngine`（48kHz 立体声 5-stem 混音 + OpenAL Keepalive）**：声源走 `SoundSource.MASTER` 绕开 SRE 对 `MUSIC` 的静音锁；通过 `habitrain_core.accesswidener` 读取 `SoundManager.soundEngine`，`prewarmSoundEngine()` 配合 `SoundEnginePrewarmMixin` 在首次重载无缝保活；`habitrain-openal-keepalive` 每 35ms 泵送防欠载。
- **`HabiTunnelOpenAlPlayer`（进服独立深缓冲 OpenAL 后端）**：直接分配原生 OpenAL 声源与 **28 × 128ms = 3.584s** 硬件队列 + 高优后台线程每 20ms 续填，彻底免疫 `SoundEngine#stopAll()` 打断及进世界 GC/编译卡顿；按 `AL_SAMPLE_OFFSET` 频谱延迟线锁相驱动 14 段 EQ；`SoundEnginePrewarmMixin` 在 `destroy()`/`emergencyShutdown()` 前同步释放并随 `loadLibrary()` 重建。

---

## 3. 三幕无缝进服过渡（`HabiWorldEntrySession` & `HabiWorldEntryRenderer`）

状态机：**`INACTIVE → START(2.88s) → LOADING(真实驱动循环) → END(1.66s) → INACTIVE`**。

1. **Act 1 (`START`, 2.88s)**：Station 01 承接 → 苹果切片分裂 → 一号车厢装配与开门（`1.94s`）→ 登车（`2.22s`）。
   - **单人延迟启动护栏**：`deferUntilDoor=true` 时在 `2.72s` 必须经 **`mc.tell(action)`** 派发 `openWorld()`——**严禁使用 `mc.execute()`**（避免在 `GameRenderer.render()` 内部同步重入触发 `managedBlock`）。
2. **Act 2 (`LOADING`)**：单调融合 Connect → Spawn Chunks → Receiving Terrain 真实进度；最少巡航 `1.15s` 防超快本地服 1 帧闪烁；无 `worldReady` 绝不伪造 100%。
3. **Act 3 (`END`, 1.66s)**：
   - `t = 0.00s` 即令 `shouldCloseReceivingScreen() == true` 在不透明邮戳封面前关闭加载屏，让 3D 世界在幕后吸收首帧编译。
   - **不可回退预热门控不变量**：在 `holdBarrier = 0.46s` 等待至少 1 帧平滑帧（`<= 55ms`，上限 `0.50s`）后**永久锁存 `endWarmupReleased = true`**；开窗后即便遭遇重度卡顿，`phaseT` 也**严禁**回拉重放光圈（`HabiWorldEntryTest` 强守卫）。
   - `t = 0.48..1.08s` 深度反裁剪展开视窗 + FOV 着陆缩放；`t = 1.06s` 恢复 2D HUD；`t = 1.66s` 自动释放两套图集与音频。
4. **双绘与安全退出护栏**：每帧维护 `worldEntryRenderedThisFrame` 防 Screen 与 InWorld 双绘；遇 `BackupConfirmScreen`/`ConfirmScreen` 暂停保留 45s 路由；遇保存世界/断线/报错屏立即 `abort()`，绝不困死玩家。

---

## 4. Stage 1/2/3 加载流畅度调度与 17 个关联 Mixin 护栏

- **`HabiLoadingFramePumper`（100% 单线程 OpenGL / Sodium / Iris / Ixeris 安全）**：
  - `gameRendererRenderDepth` 必须使用 **`int` 深度计数**（禁止改为 `boolean`）+ `inFramePump` 禁重入标志。
  - 五项优化：6ms 事件循环时间片（`LoadingEventLoopMixin`）、加载期追赶 tick 封顶为 1（`CoreClientInputAndScreenAdapterMixin`）、异步卸载 `WorldLoader.load` + 64Hz 泵帧（`WorldOpenFlowsMixin`）、启动期图集/着色器中段泵帧（限定 `mc.level == null`，`TextureAtlasUploadMixin` 必在 `finally` 恢复 `GL_TEXTURE0` 与 `atlasTexId`）、消除 `doWorldLoad` 空转与 VSync 双重休眠。
- **17 个关联 Mixin**（均在 `habitrain_core.client.mixins.json` 中 `required: true`）：`VanillaLoadingOverlay`、`StarRailExpressTitleScreen`、`ScreenPanorama`、`SimpleReloadInstance`、`VanillaLevelLoadingScreen`、`VanillaReceivingLevelScreen`、`WorldEntry{ConnectScreen,ProgressScreen,GameRenderer,Gui}`、`CoreClientInputAndScreenAdapter`、`LoadingEventLoop`、`WorldOpenFlows`、`TextureAtlasUpload`、`SoundEnginePrewarm`、`MusicManager`、`BootSoundSuppress`。
- **必过回归测试**：`HabiBootUiLogicTest`、`HabiLoadingPerfStage1Test`、`HabiLoadingStage2Test`、`HabiWorldEntryTest`。
