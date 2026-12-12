# `habitrain-core` — Client Layer Index

> **模块**：`habitrain-core`（Mod ID：`habitrain_core`）· 目录 `mods/habitrain-core` · 版本 `2.1.2`
> **适用范围**：修改 `com.habitrain.core.client.*`、`com.habitrain.core.scene.client.*`、客户端 Mixin、配置中心 GUI、车票背包/商店、动效启动与三幕进服过渡、或移动场景/结算回放客户端时阅读。

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Client Architecture, GUI & Role UX](./client-architecture-and-gui.md) | `HabiTrainCoreClient` 装配序、`ClientLifecycleHandler` 与连接代次守卫、单机双端同 JVM 隔离、`ShaderMonitor`（Iris 反射）、`ClientVisualPreferences`、配置中心 GUI、车票背包与 `InventoryMenuClientApi`、`RoundWelcomeHud`、结算配乐与音效、无人机/人偶裁缝/疾风音频/透视/角色 v2 客户端 | 修改任何客户端生命周期、GUI、HUD、结算音频、车票背包或职业客户端表现前 |
| [Kinetic Boot UI & 3-Act World Entry](./kinetic-boot-and-world-entry.md) | 总开关与零副作用回退、Station 00/01 动效启动与 5-stem 音频锁相、三幕无缝进服过渡（`START`/`LOADING`/`END` 与不可回退预热门控）、独立 OpenAL 深度缓冲进服音频、Stage 1/2/3 泵帧与时间片调度、16 个关联 Mixin | 修改启动加载界面、标题菜单、进服动画或加载流畅度调度前 |
| [Scene Client & Settlement Replay](./scene-and-replay-client.md) | 移动场景客户端下载/写盘/内存 LRU/诊断策略、结算回放展板 8 步渲染分层与几何不变量、WSOLA 本地音频、原生/简化双后端视频导出与程序化配乐/Kinetic MV、第一人称外层与停电光照 | 修改移动场景渲染、结算展板几何/交互、回放音视频导出或网格烘焙前 |

---

## 核心红线速览

1. **物理服务端类隔离**：客户端 SPI 槽位（`CoreSpi` 2 项 + `RoleSpi` 4 项）仅由 `HabiTrainCoreClient` 装配，严禁挪入 common；`ShaderMonitor` 零编译期 Iris 依赖。
2. **连接代次与单机同 JVM 隔离**：所有 S2C 回调走 `ClientConnectionSession.executeIfConnected(...)`；单机房主 `DISCONNECT` **禁止**重载本地 `habitrain_core.json` 覆盖同 JVM 集成服务端内存配置；连接级状态（`MenuAccessGuard`、角色镜像/握手/快照）在 `OnGameFinishedClient` 中保留、仅在 `INIT`/`DISCONNECT` 清理。
3. **HUD 偏移协同**：与 `star-rail-express` 5.0.0 的 `BOTTOM_RIGHT_HUD_LIFT = 34` 对齐（例如 `HabiRoleClientHooks` 暴怒 HUD 底部已上移至 `guiHeight - 54`）。
