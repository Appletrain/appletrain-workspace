# `habitrain-core` — Common / Server Layer Index

> **模块**：`habitrain-core`（Mod ID：`habitrain_core`）· 目录 `mods/habitrain-core` · 版本 `2.2.0` · Maven `com.habitrain.core:habitrain_core:2.2.0`
> **适用范围**：修改服务端/双端核心架构、生命周期、Mixin、网络协议、配置提交、任务/投票、角色扩展 v3 运行时、内置 16 职业/七美德、淘汰休息区、移动场景服务端、回放录制与热冷分层归档，或构建/测试流程时阅读。

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [L1 与 Core 对局契约](../../star-rail-express/common/round-contracts.md) | 开局预约、断线回调寿命、角色分配、商店与胜负协议 | 修改对局桥接、异步角色工作或购买时 |
| [Architecture & Lifecycle](./architecture-and-lifecycle.md) | 包职责划分、Fabric 6 类 entrypoint、`onInitialize()` 装配序、`LifecycleEventsRegistrar`（`SERVER_STARTED`/`SERVER_STOPPING`/`JOIN`/`DISCONNECT`/追踪）、`LifecycleCleanup`、`ROLE-RT-13` 隐私边界 | 改动启动顺序、新增持久化/异步服务或增删状态管理器时 |
| [Mixins & SRE Compatibility](./mixins-and-sre-compat.md) | 3 份 `required: true` Mixin 清单（共 42 项）、Access Widener、`HabiMixinPlugin` 禁触主类红线、`RoleCatalogBridgeSpi` 目标守卫、根目录 `assets/` 与内置语言包、`verifyProductionMixins` 两级验收 | 编写或调整任何 Mixin、升级 SRE 版本前必读 |
| [Network, Config, Task & Vote](./network-config-task-vote.md) | 103 个网络包与 `C2SReceiverRegistrar` 限流/权限矩阵、`S1RoleWireBoundaryTest`、服务端根命令、4 份 JSON 配置与草稿提交协议 v1、任务引擎与投票状态机 | 新增 C2S/S2C 包、改配置项、改命令、改任务或投票逻辑时 |
| [Role v3 Runtime & Built-in Roles](./role-runtime-and-sre-roles.md) | 角色 v3 运行时管线、4 槽快照与局内热改、状态存储/12 步 Action/11 阶段 Change、14 CCA、16 内置职业（9 投稿 + 7 七宗罪）、七美德、模式桥接/维修模式与淘汰休息区 | 改动角色运行时、内置职业、七宗罪/七美德、维修模式或 `/rest` 时 |
| [Scene & Replay Server](./scene-and-replay-server.md) | `SceneProtocol` v3 分片状态机与限速/Epoch/双授权、大厅策略/采集/暂存/预加载、对局回放录制（轨迹/语音/音效/视觉）、热/冷分层归档（5G/30G）与 `HBRC v1` 端口复用外传 | 改动移动场景服务端、回放录制、归档存储或 `HBRC v1` 冷传时 |
| [Build & Testing](./build-and-testing.md) | 工具链与 SRE `5.1.0:dev`、Core `:api` 与同源装配、角色三接口包独立编译验证、`settings.gradle` 离线与锁恢复、5 组隔离测试（含无头初始化）、核心架构守卫测试清单、`copyDistJar` 与 CI | 构建、加测试、排查测试隔离或发布 Maven 本地包时 |
