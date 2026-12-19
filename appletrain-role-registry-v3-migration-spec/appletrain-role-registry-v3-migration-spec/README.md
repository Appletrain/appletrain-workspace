# Appletrain 角色注册表 v3（入口点 + 数据包 + 资源包）完整迁移规范

- **适用生态基线**：`Appletrain` 19 仓拓扑工作区（`appletrain-workspace`，L1 `star-rail-express 5.1.0` + L2 `habitrain_core 2.2.0` + L3/L4 扩展仓）
- **运行环境基线**：Minecraft Java Edition `1.21.1`、Fabric Loader `>= 0.18.2`、Java `21`、Mojang Official Mappings、Fabric Loom `1.17.13`
- **规范制定日期**：2026-12-19
- **目标状态**：全生态角色层 **0 生产 Mixin**、**0 跨层私有反射**、**L1 内置 142 角色（含 `noellesroles` 132 角色）与 L3/L4 扩展角色 100% 统一流水线注册**、任意角色单条指令可溯源。

---

## 1. 压缩包目录结构与用途

本规范包可直接解压至 `.trellis/spec/role-registry-v3/` 作为跨仓重构与 AI 编码代理的权威契约：

```text
appletrain-role-registry-v3-migration-spec/
├── README.md                                         # 总览、架构红线、阶段验收标准与目录索引
├── spec/
│   ├── 01-architecture-and-registry-v3.md            # 三层混合架构规范（Fabric 入口点 + 静态能力注册表 + 数据包/资源包）
│   ├── 02-capability-components-and-action-context.md# 10 大标准权限组件（DataComponentMap）与受控特权上下文契约
│   ├── 03-l1-builtin-and-noellesroles-migration.md   # L1 内置 142 角色（TMMRoles / ModRoles / SERoles）及 50 个角色 Mixin 拆解指南
│   ├── 04-downstream-l3-l4-de-mixin-ledger.md        # 下游 L3/L4 十仓逐项迁移台账（18 个残留 Mixin + 99 处反射清零清单）
│   └── 05-diagnostics-and-observability.md           # 注册溯源、失败隔离留痕与 /sre role inspect 自省指令规范
├── schemas/
│   ├── sre_role_data.schema.json                     # 服务端角色数据包 JSON Schema（支持 IDE 自动补全与静态校验）
│   └── sre_role_assets.schema.json                   # 客户端角色资源包 JSON Schema（UI 配色、音效、图标、HUD 绑定）
└── reference-code/
    ├── java/io/wifi/starrailexpress/api/registry/
    │   ├── SreRoleRegistries.java                    # Mojang 1.21.1 静态同步注册表定义
    │   ├── RoleBootstrap.java                        # fabric.mod.json 自定义入口点与注册上下文接口
    │   ├── RoleActionContext.java                    # 受控特权执行上下文（替代反射与越权调用）
    │   └── RoleDataPackReloadListener.java           # 1.21.1 SERVER_DATA 重载监听器与 L2 快照对接实现
    └── resources/
        ├── fabric.mod.example.json                   # 标准无 Mixin 角色扩展包 fabric.mod.json 模板
        ├── data/noellesroles/sre_roles/coward.json   # 服务端角色定义样例（含权限组件、商店与主动技能绑定）
        └── assets/noellesroles/sre_roles/coward.json # 客户端材质/表现定义样例（含 Nocturnal Sleeper 视觉参数与环境音抑制）
```

---

## 2. 核心架构五条红线（强制约束）

1. **Mixin 严格下沉至 L1 引擎平面**：任何角色（无论是 L1 `noellesroles` 内置角色还是 L4 第三方附属包）一律禁止为单个角色编写指向原版类、`ratatouille` 或 `habitrain_core` 的 Mixin。若现有组件无法表达新机制，必须在 L1 `star-rail-express` 新增通用 `RoleComponentType<T>` 与单一标准拦截钩子，再由角色 JSON 声明启用。
2. **内置角色与外部扩展包零特权对等**：彻底废除 `ModRoles.java`（943 行静态字段 `TMMRoles.registerBuiltin`）与 `SERoles.java` 的 `<clinit>` 类初始化注册通道。L1 自身的 142 个角色必须作为内置 `data/<namespace>/sre_roles/*.json` 与 `assets/<namespace>/sre_roles/*.json` 加载，走完全相同的 `Codec` 校验与诊断流水线。
3. **无头服务端 `<clinit>` 纯净度**：共享代码（`src/main`、`sre:role_bootstrap` 入口点、`DataComponentMap` 组件类）严禁直接引用 `net.minecraft.client.*`、`Screen`、`Camera`、`SoundManager` 或客户端渲染器类；所有资源标识统一使用 `ResourceLocation.fromNamespaceAndPath(namespace, path)`。
4. **稀疏状态只读查询零分配**：高频 Tick、渲染与条件判断钩子必须调用只读查询（底层委托 `SparseRoleSlotKey.getNullable` / `maybePeek`），严禁在只读路径调用会自动分配并触发同步的 `get(player)` / `maybeGet(player)`。
5. **对局中热重载快照隔离**：执行 `/reload` 时，新解析的角色定义只能写入 `pending` 快照并输出 `RoleDiagnostics` 校验报告，必须等待对局回到 `lobby` 阶段才原子切换为活跃快照，严禁在对局进行中（`round`）直接覆写活跃角色表或尝试修改已冻结的静态 `Registry`。

---

## 3. 五阶段拓扑推进与验收清单

| 阶段 | 涉及层级与仓库 | 核心交付物 | 自动化与实机验收门槛 |
| :--- | :--- | :--- | :--- |
| **Phase 1** | L1 `star-rail-express` | 建立 3 个静态同步注册表、10 个标准 `RoleComponentType`、收拢 `RoleUtils.changeRole` 至唯一变更服务、统一 `ItemCooldowns` 单点钩子 | `./gradlew build --no-daemon` 通过；无头专用服启动零 `NoClassDefFoundError` |
| **Phase 2** | L1 + L2 `habitrain_core` | 接入 `SERVER_DATA` / `CLIENT_RESOURCES` 重载器、对接 `pending -> lobby` 快照同步、上线 `/sre role inspect`、修复事务静默回滚无 `INVALID` 记录问题 | `/reload` 后故意放入损坏 JSON 能精确打印字段错误且不拖垮正常角色 |
| **Phase 3** | L1 (`TMMRoles` / `noellesroles` / `stupid_express`) | 导出 142 个内置角色为数据包 + 资源包 JSON；拆解消除 `noellesroles.mixins.json`（44 个）与 `stupid_express.mixins.json`（6 个）中的角色专属 Mixin | 单次启动批量探针完成全部角色回归校验；商店条目经历 `SERVER_STARTED` 重载零丢失 |
| **Phase 4** | L3 / L4 全部角色扩展仓 | 迁移 `fromRole` 至 JSON + `sre:role_bootstrap`；用标准组件与公共 API 清零下游 18 个残留 Mixin、99 处反射与重复 `ItemCooldowns` AccessWidener | `1920x1080`（GUI Scale 3/4 + `F6` 低动效模式）图鉴与 HUD 渲染正常；局域网双端联机握手一致 |
| **Phase 5** | L0 `appletrain-workspace` 全量 | 移除 `TMMRoles.registerRole` 废弃逃生舱；在所有角色扩展仓启用 `ProductionBoundaryTest` 字节码零 Mixin 门禁；统一 `loader_version` 基线 | 19 仓拓扑构建全绿；`mixins.json` 审计确认角色扩展层生产 Mixin 数为 `0` |
