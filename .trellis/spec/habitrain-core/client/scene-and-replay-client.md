# Scene Client & Settlement Replay (`habitrain-core`)

> 源码与测试依据：`mods/habitrain-core/src/main/java/com/habitrain/core/scene/{client,block,replay}/**`、`client/config/{SceneClientPerformanceRules,ReplayAudioSettings}.java`、`assets/habitrain_core/models/block/settlement_summary_board.json`、`src/test/java/com/habitrain/core/scene/client/**`。

---

## 1. 移动场景客户端不变量（`scene/client/`）

### 1.1 本地性能规则（`SceneClientPerformanceRules`，严格客户端本地）
- 传输窗：`requestTimeoutMs = 5000`、`maxChunkRetries = 4`、`transferWindowChunks = 4 [1..8]`（服务端硬限 `8`）。
- 磁盘与断点续传：`diskCacheQuotaMiB = 512`、`partialCacheQuotaMiB = 128`、`partialExpiryHours = 168`、`CHUNK_ALIGNMENT = 65_536`。
- 解码与网格构建：`meshBuildBudgetMsPerFrame = 4`（60fps 令牌桶）、`memoryCacheQuotaMiB = 256`、`meshCacheQuotaMiB = 512`。

### 1.2 六大客户端并发与内存预算红线
1. **锁内绝不做 IO + 双后台池隔离（`SceneAssetCache`）**：缓存位于 `.minecraft/habitrain_scene_cache/`；严禁实例级 `synchronized`，拆分 `HabiTrain-SceneCache-IO`（整包校验/解码）与 `HabiTrain-SceneCache-Writer`（分片落盘）；`resetSession()` 必须向孤儿 waiter 回调 `null` 防 Future 挂死。
2. **每 hash 唯一生命周期链（`AssetTransferRegistry`）**：统一状态机 `QUEUED → DOWNLOADING → VERIFYING → DECODING → AVAILABLE / FAILED`，禁止另建按 hash 索引的并行等待表；waiter 一律锁内拷贝、锁外经 `Minecraft.getInstance().execute(...)` 回调。
3. **四泳道滑动窗口调度（`SceneAssetDownloadQueue`）**：严格 FIFO 四优先级 `PRIMARY_RUNTIME > ADDITIONAL_RUNTIME > PREFETCH > STAGING_EDITOR`；任何失败整窗回滚至 `acceptedBytes`；下载槽位必须等到 verify + decode 全部完成才释放。
4. **写管线先 close 再 verify（`SceneAssetWritePipeline`）**：句柄开关严格限定写线程且**必须先 close 再进 `VERIFYING`**（Windows 原子 rename 约束）。
5. **解码内存与磁盘 LRU 保护集（`SceneMemoryBudget`）**：`evictMemoryIfNeeded` 保护 `registry` 活跃 hash + `pinnedHashes`（`markInUse`/`releaseInUse` 严格配对并在 `reset()`/`onResourceReload()` 全量释放）+ `activeCpuBuildAssetHashes()` + `justAddedHash`。
6. **Ticker 顺序与诊断策略（`SceneClientTicker` & `SceneCompatibilityReport`）**：`END_CLIENT_TICK` 必须**先** `SceneBuildScheduler.pump()`（刻意排在 `client.level == null` 检查之前，确保退图时在途构建能中止并完成 Future）；`MISSING_TEXTURE` 与 `INVALID_ATLAS` 永远阻塞发布。

---

## 2. 结算回放展板渲染分层与几何铁律（`scene/block/`, `scene/client/replay/`）

- **持久化与瞬态隔离**：`SettlementSummaryBoard` 仅持久化 `ReplayBoardSettings`；`ReplayBoardSessionState` 严格瞬态不落盘。
- **`ReplayBoardRenderer` 严格 8 步刷新序（不可打乱，防 Z-fighting）**：
  1. `trayType`（`entitySolid`）→ 2. 沙盘地图（`SceneShaders.bounds`）→ 3. `ReplayDraw.FILL` → 4. `ReplayDraw.PANEL`（`COLOR_DEPTH_WRITE` 实心底板建遮挡）→ 5. `ReplayDraw.UI_OVERLAY`（`COLOR_WRITE` 平面 UI）→ 6. `f.flushModels()` → 7. `ReplayDraw.GLOW`（加法混合）→ 8. `f.flushTexts()`。
- **几何与模型守卫（`ReplayBoardVisualGeometryTest`）**：
  - 切角原语使用 `CHAMFER_INSET_K = 2 - sqrt(2)` 保证描边/光晕零外凸；`box()`/`face()` 强制 CCW 外法线绕序。
  - `settlement_summary_board.json` 23 个元素严格互不相交、仅用不透明 wathe 材质，**严禁**使用 cutout 贴花。
  - 侧边控制台 `-20°` 倾角与乌木底板留 `0.013` 工艺缝，音量翼板设 `220ms` 防横拖误静音宽限。

---

## 3. 回放本地音频、视频导出、外层皮肤与停电光照

- **本地音频与 WSOLA（`ReplayAudioPlaybackController` / `ReplayWsolaTimeStretch`）**：偏好存 `ClientVisualPreferences`；OpenAL 并发池限 12 语音 / 24 音效；`0.5x`/`2x`/`4x` 走纯 Java WSOLA 变速不变调。
- **视频导出双后端（`ReplayExportClient` / `ReplayVideoExport` / `ReplayFfmpegManager` / `ReplayMp4Writer`）**：
  - `NATIVE` 后端（仅 `PERSONAL + TRUE_POV`）复用真实 MC 渲染器与 Iris 光影，遇死亡/切屏/`ExportMatchS2C` 提示停止并自动回退 `SIMPLE`（离屏 `TextureTarget` + 双 PBO，30 FPS）；
  - `ReplayFfmpegManager` 下载并 SHA-256 校验 `ffmpeg-static` 至 `<gameDir>/habitrain-replays/bin/`，经 `ReplayStreamingAudioMixer` 按 1s 分块流式写出临时 `.pcm` 防 OOM。
- **第一人称外层皮肤、隐形方块过滤与停电光照（`ReplaySkinLayersTest`）**：
  - 原生与简化第一人称均通过 `ReplaySkinLayers` 从 64×64 皮肤透明外层生成像素凸面与暴露侧面；资源重载/断线/退游时清空网格缓存。
  - 简化回放与场景网格烘焙跳过非 `RenderShape.MODEL` 及隐形标记方块（`LightBlock`/`train_light`/`BarrierBlock`/`StructureVoidBlock`/`barrier_panel`），仅保留其光照与含水流体。
  - 停电时段统一取自 `ReplayBoardModel.blackoutAt(tick)`，原生与简化路径分别通过光照贴图压缩与均匀压暗层还原。
