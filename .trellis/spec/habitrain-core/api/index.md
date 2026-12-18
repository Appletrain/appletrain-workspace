# `habitrain-core` — Public API Layer Index

> **模块**：`habitrain-core`（Mod ID：`habitrain_core`，provides `habitrain_taskapi`）· 目录 `mods/habitrain-core` · 版本 `2.2.0`
> **稳定契约**：公开 API `2.5` · 角色扩展 API `2.0` · Maven `com.habitrain.core:habitrain_core:2.2.0`
> **适用范围**：修改 `com.habitrain.core.api.*`、升级上游公开能力，或在 `habitrain-lottery` / 其他下游附属模组中消费 `habitrain_core` API 时阅读。

---

## 编译边界

`modCompileOnly("com.habitrain.core:habitrain_core:2.2.0:api")` 提供 `src/api/java` 公开类型。涉及旧 SRE 类型签名仍需完整 SRE 依赖。Core 主包内置同一套类。测试与开发运行时让 API 与实现从同一位置加载，以保留生命周期装配校验。

RoleDefinition.fromRole 保留已有 SRERole 实例。ClientInputLockApi 在全局禁用判断后分发 START_ATTACK，鼠标按钮和滚轮按首个消费者截断。自定义头像工厂通过 RoleInventoryPanelSpec 注册，座位刷新由 LiveAvatar 接收。客户端通过 ClientRestStateApi 读取本地休息提示与玩家名单。

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Public API Contracts](./public-api-contracts.md) | 公开边界分层、`CoreApi` 2.5 与 17 项能力探测、`api.spi` 与 `CoreLifecycleScope`、`ApiLayerDependencyGuardTest` 红线、`Task*`/`GameMode*`/`OptionVote*`/`ItemReclaimHelper`/`MatchRestStateApi`/`MenuGateApi`/`EffectOwnershipApi`/`InventoryMenuClientApi` | 修改或消费任何公开 API 前必读 |
| [Role Extension API v2](./role-extension-api-v2.md) | 双 entrypoint、事务注册与延迟校验矩阵、三槽位快照、`Definition`/`Behavior`/`State`/`Action`/`Capability`/客户端门面、`SkillTargetGuardApi`、`C2SValidationGuards`、`RoleAssignmentProtectionApi` | 新增/修改角色扩展 API 或编写 v2 职业扩展前 |
| [Scene, Match & Replay API](./scene-and-replay-api.md) | `SceneApi`/`SceneMotionApi`/`SceneClientApi`、`SceneLimits`、`SceneAssetCodec` v3 与增量补丁、`MatchPhase`/`MatchEvents`/`MatchRollbackEvents`/`MatchSettlement`、回放 DTO 与 `MatchReplayClientApi` | 对接移动场景、对局生命周期/回滚或 3D 回放客户端桥接时 |

---

## 核心红线速览

1. **零反向实现依赖**：`com.habitrain.core.api.*` 字节码及字符串常量严禁引用实现层包（`ApiLayerDependencyGuardTest` ASM9 强守卫）；唯一允许的内部桥接是 `com.habitrain.core.api.spi.*`（**不是**下游扩展入口）。
2. **三版本分离**：`CoreApi.API_VERSION`（`"2.5"`）与 `ROLE_API_VERSION`（`"2.0"`）必须与 `fabric.mod.json` 完全一致（`VersionConstantsConsistencyTest` 守卫）；下游永远按 `CoreApi.supports("<capability>")` 探测能力，禁止用产物版本号做判断。
3. **颜色与类型纯净**：公开 API 统一使用 `int ARGB`（禁止 `java.awt.Color`），DTO 返回不可变防御视图，客户端专用门面绝不导致专用服类加载崩溃。
4. **跨模组升级联动**：改动公开 API 后，在 `mods/habitrain-core` 运行 `./gradlew build publishToMavenLocal --no-daemon`，再回归验证下游 `habitrain-lottery` 与 `paths-role`。
