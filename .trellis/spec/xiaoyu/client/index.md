# `xiaoyu` — Client Layer Index

> **入口**：`net.xiaoyu.addon.client.XiaoyuAddonClient`（`client` entrypoint）· 客户端 Mixin 配置：`xiaoyu.client.mixins.json`（12 项，`required: true`）
> 服务端不加载这里的任何类；**禁止**在 common 包 import 本层类（`@Environment(CLIENT)` 不会继承到 lambda，必须整类隔离）。

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Rendering, Input & HUD](./rendering-input-and-hud.md) | 按键复用（G/Y 与 `NoellesrolesClient`）、去抖、酒狐/太渊/装填终端 HUD、GeckoLib 渲染（酒狐 0.65 缩放 + 首人称藏头 + 1.4 眼高）、墓碑/棋盘渲染、变声预览、12 个客户端 Mixin 清单 | 改 HUD、按键、模型、相机或任何客户端 Mixin 前 |
