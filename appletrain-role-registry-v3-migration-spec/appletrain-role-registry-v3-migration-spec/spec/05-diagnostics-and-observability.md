# 05. 注册链路可观测性、自省指令与故障诊断规范

针对“想更方便地了解这个角色是怎么注册的、由谁覆盖的、开启了什么权限”的核心诉求，v3 架构将注册诊断从开发期猜测升级为运行时一等公民。

---

## 1. 修复事务静默回滚黑盒（`RoleDiagnostics` 留痕契约）

### 1.1 现存缺陷
在 L2 `habitrain_core 2.2.0` 的 `ProviderRegistrationTransaction` 中，当某个扩展包的 Builder 抛出 `IllegalStateException` 时，整个 Provider 批次直接回滚，但**没有向 `RoleDiagnostics` 写入 `INVALID` 状态行**，导致开发者进服发现角色消失却无法从诊断表定位具体是哪个字段不合法。

### 1.2 v3 故障隔离与精确留痕规则
1. **单角色粒度故障隔离（Per-Role Fault Isolation）**：
   - 数据包加载阶段，单个 `<role>.json` 的 `Codec` 解析失败或跨注册表引用缺失（如拼错了技能处理器 ID 或物品 ID），**只将该角色标记为 `INVALID`**，绝不连坐回滚同一模组或同一数据包下的其他合法角色。
2. **强制写入结构化诊断记录**：
   无论失败发生在 `sre:role_bootstrap` 入口点还是 `SERVER_DATA` JSON 解析阶段，都必须写入 `RoleDiagnosticEntry`：
   - `roleId`：目标角色 `ResourceLocation`
   - `status`：`ACTIVE` | `OVERRIDDEN` | `DISABLED` | `PENDING_RELOAD` | `INVALID`
   - `sourcePackId`：数据包/资源包标识（如 `mod:noellesroles`、`mod:vanilla_override`、`file/server_patch.zip`）
   - `codeProvider`：`modId@version` 及入口实现类名（由 `EntrypointContainer.getProvider()` 自动捕获）
   - `errorDetail`：完整的 `Codec` `DataResult.Error` 字段路径或异常消息

---

## 2. 游戏内与控制台自省指令规范（`/sre role ...`）

在 L1/L2 注册管理员与开发调试指令 `/sre role`（单人测试端默认开放，联机服需 OP 权限等级 `>= 2`）：

### 2.1 `/sre role inspect <namespace:path>` — 单角色全血统透视
执行 `/sre role inspect fengliang:coward` 时，直接输出该角色的完整注册来源与权限卡片：

```text
================ [SRE Role Inspector] ================
Role ID        : fengliang:coward (Status: ACTIVE)
Aliases        : [noellesroles:coward]
Faction        : starrailexpress:civilian (Spawn: weight=80, minPlayers=6, max=1)

[Registration Lineage]
1. Base Pack   : mod:fengliang (data/fengliang/sre_roles/coward.json) [fengliang@1.1.0]
2. Override #1 : mod:vanilla_override (load_mode=merge: modified spawn.weight 100 -> 80)
3. Client Pack : mod:fengliang (assets/fengliang/sre_roles/coward.json) [Assets OK, zh_cn OK]

[Bound Java Handlers]
- primary_g    : fengliang:sedative_burst
                 Provider: fengliang@1.1.0 (com.fengliang.skill.SedativeBurstSkill)
                 Entrypoint: com.fengliang.FengLiangBootstrap

[Attached Permission Components (DataComponentMap)]
- starrailexpress:cooldown_rule      : [{item_tag="#starrailexpress:guns", multiplier=0.5}]
- starrailexpress:role_change_policy : {locked_while_alive=false}
- starrailexpress:shop_catalog       : 2 items (revolver@150, bandage@50)

[State Storage & Sync]
- State Backend: SparseRoleSlotKey[fengliang:coward_state] (Read-Only Peek Safe: YES)
- Snapshot Hash: sha256:9b4e1c8a... (Client/Server Synced)
======================================================
```

### 2.2 `/sre role list [--mod <mod_id>] [--status <ACTIVE|INVALID|DISABLED>]`
- 按提供方模组、阵营或健康状态筛选当前已加载的全部角色（例如 `/sre role list --status INVALID` 一键列出所有配置写错的角色及原因）。

### 2.3 `/sre role dump` — 导出全量注册表快照报告
- 在服务端或测试客户端生成 `logs/sre-role-registry-report.json` 与可读的 `logs/sre-role-registry-report.md`，包含全生态 190+ 个角色的合并血统、组件矩阵、缺失贴图/缺失 `zh_cn` 翻译告警清单，可直接用于版本发布前的自动化回归门禁。

---

## 3. 字节码零 Mixin 契约门禁（推广 `ProductionBoundaryTest`）

参考 `vanilla-override` 仓库现有的 `src/test/java/.../ProductionBoundaryTest.java`，在 `appletrain-workspace` 中将其标准化为所有角色扩展仓（L3 `habi-role-port` 及全部 L4 角色包）的必选 JUnit 测试：
1. 断言 `src/main/resources/` 下不存在任何角色业务逻辑 `*.mixins.json`（或 `mixins` / `client` 数组为空）；
2. 扫描编译产物 `build/classes/java/main` 字节码常量池，断言不存在 `java/lang/reflect/Field.setAccessible` 指向 `io.wifi.starrailexpress.*` 或 `com.habitrain.core.*` 内部包；
3. 使用 `RoleFileDefinition.CODEC` 在单元测试阶段离线解析本仓库 `src/main/resources/data/<mod_id>/sre_roles/*.json` 与 `assets/<mod_id>/sre_roles/*.json`，确保无需启动游戏客户端即可在 `./gradlew test --no-daemon` 阶段秒级拦截所有 JSON 语法与字段错误。
