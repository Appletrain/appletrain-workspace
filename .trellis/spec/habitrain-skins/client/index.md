# `habitrain-skins` — Client Layer Index

> **模块**：`habitrain-skins`（Mod ID：`habitrain_skins`）· 目录 `mods/habitrain-skins` · 版本 `1.1.0`
> **适用范围**：修改 3D 模型渲染、双视角骨骼动画、`MotionProfile`、弹簧帽物理、帽子伪装隐藏规则、枪声替换、FirstPerson 兼容、离线皮肤工作台或客户端冒烟脚本时阅读。

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Rendering, Animations & State Isolation](./rendering-and-animations.md) | 独立网格渲染分发（`StandaloneMeshRenderDispatcher`）、双视角动画与 `MotionProfile` 时间单位铁律、帽子外观解析链与弹簧物理（`END_CLIENT_TICK` 积分）、枪声替换、FirstPerson 兼容与单机双端缓存隔离 | 修改任何客户端模型、动画、音效、帽子物理或渲染 Mixin 前必读 |
| [Offline Skin Workbench & Smoke Testing](./workbench-and-smoke.md) | 离线皮肤工作台（`tools/workbench.gradle`）隔离原则与热重载、专项客户端冒烟脚本（`client-smoke`/`awp`/`elytra`/`knife`）与 Python 慢动作复查工具 | 启动工作台调试动作/贴图或跑客户端视觉验收前 |
