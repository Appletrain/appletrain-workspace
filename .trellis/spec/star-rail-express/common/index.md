# `star-rail-express` — Common / Server Layer Index

> **模块**：`star-rail-express`（Mod ID：`starrailexpress`）· 目录 `mods/star-rail-express` · 版本 `5.1.0` · 线协议 `5.0.0` · 许可证 `GPL-3.0-only`
> **定位**：基于上游 Catmoon Train Team StarRailExpress 的 Appletrain 团队修改版，是整个工作区所有 L2–L4 模组的共同 L1 底座。

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [对局、断线和商店](./round-contracts.md) | 请求归属、服务器线程、重连交接、具名报价、停局和异常回退 | 改动会话、断线、购买或胜负路径时 |
| [Architecture & Subsystems](./architecture-and-subsystems.md) | `api` 与 `main` 分层、引擎回调与 Access Widener、全部 26 个 entrypoint、6 大聚合根包职责、34 个 CCA 清单、网络包与 7 个 VoiceChat 插件、团队修改红线 | 首次了解 L1 结构或定位类/组件/网络包归属时 |
| [Mixins & Conflict Blockers](./mixins-and-conflict-blockers.md) | 5 份 `required: true` Mixin 配置（160 项，同仓自注入 0）、`WatheBlocker`（`preLaunch`）、`WatheMixinBlocker` 与 `SodiumExtraLightOptionMixinBlocker`（`mixinsquared`）、`SREMixinPlugin`（Lithium/Sodium/Carpet 开关）与 `NRMixinPlugin` | 排查 Mixin 冲突、Wathe 屏蔽机制或编写针对 L1 的下游 Mixin 前必读 |
| [Build, Publish & Testing](./build-publish-and-testing.md) | Loom `1.17.13` / Loader `0.19.3` / 依赖与 `shared-libs/`、`mavenJava` 主 JAR、`:dev` 与 `:api` classifier 发布、`copyDistJar` / `generateSha256`、独立无头初始化测试、Mixin 包与字节码守卫、CI | 构建、发布本地 Maven `:dev` 或验证下游兼容性前 |
