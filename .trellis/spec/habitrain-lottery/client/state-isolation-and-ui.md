# Client State Isolation & UI (`habitrain-lottery`)

> 源码与文档依据：`mods/habitrain-lottery/src/main/java/com/habitrain/lottery/client/HabiLotteryClient.java`、`src/main/resources/habitrain_lottery.client.mixins.json`、`docs/architecture-guardrails.md`。

---

## 1. 客户端装配结构（`HabiLotteryClient`）

`HabiLotteryClient#onInitializeClient()` 按功能子系统装配：
- **皮肤与背饰**：`SkinClient`、`BackSkinClient`、`SkinTrailTicker`（皮肤特效 API v1 飞行拖尾客户端半部）。
- **账户与交互**：`WarehouseHoldKey`（背包键短按 `<250ms` 透传原版、长按 `>=2000ms` 附带圆环进度打开 `WarehouseScreen`）、`LoginCalendarWorldRender`。
- **候车大厅入口注入（Core API `2.5`）**：`SkinWardrobeScreen` 通过 `com.habitrain.core.api.client.menu.InventoryMenuClientApi.registerHubEntry("habitrain_lottery:wardrobe", ...)` 动态注册进 `habitrain_core` 候车大厅票券界面。
- **客户端网络接收**：`LotteryClientNetwork`、`CrateClientNetwork`、`DailyTaskAdminClient`、`SelfSelectAdminClient`、`DailyShopClient`、`MatchRecordClient`。
- **资源重载钩子**：注册 `habitrain_lottery:warehouse_art_cache`，重载时清空 `WarehouseScreen`、`SkinWardrobeScreen`、`BackSkinLayer` 缓存。
- **ModMenu 管理后台（`ModMenuIntegration` → `LotteryConfigRootScreen`）**：7 个标签页（`TAB_PLAYERS`、`TAB_TITLES`、`TAB_SKINS`、`TAB_CRATES`、`TAB_MAIL`、`TAB_DAILY`、`TAB_SELF_SELECT`），由 `MenuAccessBridge`/`AdminLockGuard` 门控。

---

## 2. 双端同 JVM 静态状态隔离（强制）

单人游戏和局域网联机下，客户端 Render 线程与 `IntegratedServer` 线程共享同一个 `ClassLoader`：

1. **禁止客户端退服重置服务端单例**：`ClientPlayConnectionEvents.DISCONNECT` 严禁清空 `PlayerLotteryStore`、`LocalTitleStore`、`SelfSelectRoleConfigService`、`WorldLotteryPaths` 等服务端权威静态实例（服务端可能正处于 `SERVER_STOPPING` 落盘途中）。
2. **纯数据与独立客户端缓存**：`network/` 下的 `ClientLotteryState` / `ClientLoginState` 零客户端类导入；8 个客户端模块（`SkinClient`、`BackSkinClient`、`CrateClientNetwork`、`DailyTaskAdminClient`、`DailyShopClient`、`MatchRecordClient`、`LoginCalendarIndex` 等）在 `DISCONNECT` 时只清理自身客户端缓存。
3. **防止重型引用泄漏**：不得长期强引用 `ClientLevel` / `LocalPlayer` / `Screen` 实例，必须使用 `WeakReference` 或在 `DISCONNECT` / 世界切换时显式失效。

---

## 3. 客户端皮肤扩展、3D 回放与 5 个客户端 Mixin

- **皮肤扩展协作**：
  - `SkinPreviewContext` 隔离衣柜/面板预览与真实世界持握（防预览误触发拔枪/射击动画）；
  - `SkinSoundPreferences` 同步按「射手 × 皮肤」保存的枪声开关；
  - 衣柜按 `SkinQuality`（`WHITE`/`BLUE`/`PURPLE`/`GOLD`/`RED`）排序着色并显示 `SkinCardText`。
  - 扩展在客户端初始化时调用 `LotteryPublicQueryAndSkinApi.registerWardrobeActionWidget`，根据 `WardrobePreviewContext` 的 `selectedSkinId`（`habitrain_lottery:<type>/<id>`）、`panelRightX`、`panelBottomY` 返回可选控件。无匹配时返回 `Optional.empty()`。选项变化或界面重建时衣柜移除旧控件，音效按钮优先，其余按注册顺序取首个匹配控件。牛仔的动作开关仅匹配 `habitrain_lottery:knife/yiyi_blade`，显示状态以服务端确认为准。
  - `pifu` 使用 `SkinPreviewContext.currentFor(entity)` 识别预览，使用 `DisguiseIdentityBridge.Client.resolve(entity)` 解析展示身份，不读取衣柜私有字段。
- **3D 对局记录回放**：`MatchRecordClient` / `MatchReplayTableBridge` 仅通过 Core 公开的 `MatchReplayClientApi` 接入 3D 回放与附近展板同步，严禁越层调用 Core 内部回放类。
- **5 个客户端 Mixin（`habitrain_lottery.client.mixins.json`，`required: false`）**：
  - `LoginCalendarBlockClientMixin`（LevelChunk）、`IndependentSkinRendererMixin`（ItemRenderer）、`WarehouseHoldKeyMixin`（Minecraft）、`SkinHandRendererMixin`（ItemInHandRenderer）、`SkinModelLookupMixin`（ModelManager）。
  - 物品、手持、模型、头饰与背饰通过 `CustomSkinRenderPipeline` 分发。用 `type/id` 注册武器，衣柜绘制结束后清除预览上下文。两个皮肤仓随 Lottery 升级和回退。
  - 称号、地图介绍、背包与战绩界面接入 SRE 原生扩展点。
- **UI 与分页协议**：编辑冲突拒绝静默覆盖（`Esc`/取消放弃草稿）；邮箱、称号管理与大库存分片同步修改字段时双端必须同步升级；开箱轮盘停住前最后一秒及主动跳过算成功，此前被打断或断线退回箱子和钥匙。
