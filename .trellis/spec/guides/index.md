# Shared Guides（工作区共享指南）

> 适用于 `Appletrain` 工作区下全部 Minecraft `1.21.1` / Fabric / Java `21` 模组仓库。

---

## 指南索引

| 指南 | 用途 | 何时阅读 |
| --- | --- | --- |
| [Workspace Rules](./workspace-rules.md) | ASCII 路径、`sync`/`build-all`、Maven 本地发布、`shared-libs/`、`dist/`、Java 进程清理、Git 协作边界 | **首次开发或涉及构建/发布时必读** |
| [Cross-Mod Boundaries](./cross-mod-boundaries.md) | L1→L4 依赖链、Maven 坐标与 `:dev` classifier、公开 API 边界、单机双端同 JVM 隔离铁律 | **跨模组修改、改公开 API、升级依赖版本时必读** |
| [Fabric 1.21.1 Pitfalls](./fabric-1.21.1-pitfalls.md) | 服务端/客户端类隔离、Mixin 红线、`RoleData`/`SparseRoleSlotKey` vs CCA、商店/翻译键、HUD 避让与跨平台坑点 | **写 Mixin、网络包、角色或跨平台代码前必读** |
| [Code Reuse Thinking Guide](./code-reuse-thinking-guide.md) | 识别重复逻辑、收拢单一真相源常量与公共守卫 | **新建工具类、常量表或修改重复校验逻辑前** |
| [Cross-Layer Thinking Guide](./cross-layer-thinking-guide.md) | 梳理跨模组 / 双端网络 / 持久化 / Mixin 重映射数据流与边界契约 | **改动跨越 L1–L4、网络协议或存储边界前** |
| [Spec Contribution Guide](./spec-contribution-guide.md) | 6 人团队如何协作维护 `.trellis/spec/`，避免过时与冲突 | **新增或更新规范文档、激活占位模组时** |

---

## 跨层与审查快速触发器

### 动手改代码前（Pre-Modification）
- [ ] 确认本次任务归属的模组目录（`mods/<id>`），先打开对应 `.trellis/spec/<id>/<layer>/index.md`
- [ ] **门禁 #1（角色契约表与冲突停步）**：改动角色机制、商店商品/价格、加减时、按键触发或禁令前，先查阅对应角色契约表（如 [habi-role-port/common/role-contracts.md](../habi-role-port/common/role-contracts.md)）；若口头需求与源码/旧设计冲突，**必须停下来向用户确认，禁止脑补或缝合两套机制**
- [ ] 在目标子仓库执行 `git status`，绝不覆盖、reset 或误提交与本次任务无关的改动
- [ ] 修改常量、配置项、Payload 字段、公开 API 签名、Mixin 目标或翻译键前，先全工作区检索上下游引用
- [ ] 改动 L1（`star-rail-express`）→ 检查 L2–L4 下游 Mixin 与 API 兼容，执行 `publishToMavenLocal`
- [ ] 改动 L2（`habitrain-core`）公开 API → 检查 `habitrain-lottery`、`paths-role` 调用点并执行 `publishToMavenLocal`
- [ ] 改动 L3（`habitrain-lottery`）皮肤/特效/玩家 API → 检查 `habitrain-skins` 兼容、`verifyIndependentSkins` 与 `publishToMavenLocal`
- [ ] 改动客户端退服清理或新增静态单例 → 检查单机集成服务器（双端同 JVM）是否会互相污染

### 审核 AI / 交叉评审结论时
- [ ] 核实数据来源与信任边界（服务端权威 vs 客户端可伪造上报 vs 内置资源清单）
- [ ] 阅读目标代码旁的历史审核注释，区分有意设计与真实缺陷
- [ ] 每条阻塞级结论必须回到当前工作树真实源码复核，不凭过时文档下结论

---

## Quality Check

- [ ] 受影响的每个子模组均已按拓扑顺序执行 `./gradlew build --no-daemon`（上游变更额外加 `publishToMavenLocal`）且单测/守卫全绿
- [ ] **门禁 #2（核心玩法契约单测）**：涉及商店清单、按键绑定链路、角色加减时/禁令/冷却等高回归风险改动，已补纯 JUnit / ASM 契约测试（无需启动 MC 即可随 `build` 拦截漂移）
- [ ] **门禁 #3（代码 + 多语言 + 删死代码原子闭环）**：改动机制后已同步更新 `zh_cn` / `en_us`（及 SRE `zh_tw`）文本，并彻底清理废弃代码分支与废弃翻译键
- [ ] **门禁 #4（Manifest ↔ `dist/` 发布对账）**：交付或全量构建后运行 `python3 scripts/verify-dist.py`，确认 `workspace.manifest.json` 与 `dist/*.jar` 的 `mod_id`/版本一一对应且无漏打/残留旧包
- [ ] **门禁 #5（上游升级高危热点审计）**：涉及 L1 `star-rail-express` 或跨模组 Mixin 改动时运行 `python3 scripts/check-upgrade-hotspots.py`，拦截受保护模组的 `@Redirect`/`ordinal=` 回潮、`defaultRequire < 1` 与 `build: false` 漂移
- [ ] 未向任何 Git 仓库提交 `libs/*.jar`、`shared-libs/*.jar`、`dist/*.jar`、`build/`、`.gradle/`、`run/`、`logs/`、个人绝对路径或凭据密钥
- [ ] 本次命令触发的 Gradle / Java 进程已退出，未留下孤立进程且未误杀无关 Java 进程
- [ ] 改动若涉及跨模组契约、新踩坑或版本升级，已同步更新对应 `.trellis/spec/` 文档
