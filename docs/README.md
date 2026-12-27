# Appletrain 文档中心 (`docs/`)

> 工作区级架构评审、性能测试、分阶段验收、角色 QA 与 L1 重构证据目录。
> 团队日常开发规范与模组分层契约请查阅 [.trellis/spec/index.md](../.trellis/spec/index.md)。

---

## 目录导航

| 目录 | 说明 | 核心入口 |
| --- | --- | --- |
| `architecture/` | L1/L2 架构评审与版本升级角色审计 | [L1/L2 架构评审](./architecture/l1-l2-architecture.md) · [4.3.0 → 5.0.0 谋杀模式角色审计](./architecture/l1-4.3.0-to-5.0.0-classic-murder-role-audit.md) |
| `performance/` | 启动/内存优化方案、L1/L2 性能分析与多轮实测数据 | [40 人自动保存与集中进出复测](./performance/steady40/README.md) · [40 人修复与复测对比](./performance/online40-fixed/README.md) · [40 人专服 CPU 与内存筛查](./performance/online40/README.md) · [尾延迟排查及复测](./performance/paired/tails/README.md) · [三项优化前后对照](./performance/paired/optimization/README.md) · [双端实测与改进顺序](./performance/paired/README.md) · [逐模组审查](./performance/paired/review.md) · [采样与复测](../verification/performance/README.md) · [启动与内存优化方案](./performance/performance-plan.md) · [L1/L2 性能分析](./performance/l1-l2-performance.md) · [S1～S6 交付记录](./performance/l1-l2-delivery-record.md) · [2026-12-19 首轮复测](./performance/20261219/README.md) · [2026-12-20 测试服实测](./performance/pack-20261220/README.md) |
| `phases/` | Appletrain 5.0 分阶段实施与本地验收记录（Phase 0 ～ Phase 3） | [Phase 0](./phases/phase0/verification.md) · [Phase 1](./phases/phase1/verification.md) · [Phase 2](./phases/phase2/verification.md) · [Phase 3](./phases/phase3/verification.md) |
| `role-qa/` | 全量角色文案、功能与视觉 QA 设计、脚本及分角色报告 | [QA 总览](./role-qa/README.md) · [角色文案测试用例](./role-qa/role-description-tests.md) · [batch-01](./role-qa/batch-01-xiaoyu-tulpa.md) · [batch-02](./role-qa/batch-02-bing-pathsrole.md) |
| `Appletrain-SRE-Refactor-20261220/` | L1 重构冻结任务包与阶段验收证据（含 `SHA256SUMS`，请勿改动路径） | [任务包 README](./Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/README.md) · [GATES](./Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/GATES.md) · [RELEASE](./Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/RELEASE.md) |

---

## 维护约定

1. **新文档归位**：架构/审计放入 `architecture/`，性能计划与基准数据放入 `performance/`，阶段验收记录放入 `phases/`，角色 QA 报告放入 `role-qa/`，并同步更新本页索引。
2. **禁止提交原始大体积证据**：截图、录像、压缩包（`.zip`/`.tgz`）、JFR 原始录制与海量 `.jsonl` 日志请保存在本地临时目录或构建目录，勿提交至 `docs/`。
3. **冻结包路径不可变更**：`Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/` 由 `SHA256SUMS` 与发布复核脚本引用，保持原路径与校验和不变。
