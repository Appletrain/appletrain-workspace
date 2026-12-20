# Appletrain · L1 重构任务包

**唯一的首要原则是让一个机制复杂的新角色能在一个 L3 或 L4 包内独立交付，无须修改 L1 引擎源码。**

2026-12-20 规划快照与实施台账。8 个阶段、33 张任务卡、66 组验收用例。原估 58～101 人日，首批 A 阶段 6～11 人日。

**当前仅做 20 项隔离试验，正式范围仍待审。** 以 [用例台账](TESTS.csv) 查技术验证，以 [任务台账](TASKS.csv) 和 [阶段决定](PHASES.csv) 查放行条件。A02 及前序阶段未获批准时，已验证的后续工作仍记为受阻。测试服客户端使用独立副本。自动化对局不计入 T33 真人验收。

最新技术组合为 [FR07-896a634b3a64](evidence/upstream-fr07.json)。[构建与生命周期核验](evidence/verification-fr07.json) 和 [20 仓迁移记录](evidence/MIGRATION.csv) 对应同一份上游。先后发现的[公开面与快照缺口](evidence/GAP-E01.md)、[断线和重连缺口](evidence/GAP-B03.md)及[跨重启回放缺口](evidence/GAP-H04.md)均保留原始反例。两份挑战和整体验收须使用同一组合。试验包不得进入发布清单。

目前已推进至 **H 发布演练，主用例通过 64 / 66**。A～G 主用例均已通过，H 为 6 / 8。A02 的正式范围待审，按任务包的前置要求目前关单 3 / 33，阶段批准 0 / 8。当前建议暂停发布。

- H02-1 的[真人对局](evidence/T33.md)尚为 0 / 4 局。两名真实参与者须在测试服的两档预设各连续打两局，核对重连、语音和结算。
- H03-1 的[06、07 批测量](evidence/H03.md)已完成 80 / 80 个窗口，分配和视图包量共 8 项通过，4 项尾延迟待审。后续[波动排查](evidence/H03-stability.md)在 14 批按用户要求停止，剩余测试跳过，未启动新一轮验收。
- G04 的[命途依赖](evidence/G04-migration.md)待定版。[timegap 补测](evidence/G04-timegap.md)确认三类旧问题。第二提案已通过旧组和 FR07 的双档测试，仍与 20 个原件分离。正式纳入须核准来源和修复方案。

收尾时核对了 20 仓的 13,138 份输入、20 个主包和 [FR07 构建报告](evidence/verification-fr07.json)。构建中 3,682 个 XML 用例零失败、零跳过。三套专服生命周期分别为 110、137、110 项，结算追踪另 1 项。工作区的六组自动化检查共 179 项通过。各组覆盖不同，均不累计到 66 个主用例中。[变更说明](evidence/CHANGES.md)、[挑战复验](evidence/review-G02.md)和[发布评审草案](evidence/H04-review.md)列出职责、回退条件和签字缺口。

## 五分钟开始

1. 解压到单独的 ASCII 路径，保留原始压缩包。双击 [START.html](START.html) 可离线按阶段、关键词、岗位查看卡片并复制分派说明。页面是发包当天的只读快照，不读写台账。
2. 先看 [A01 基线](cards/A01.md)。在 [TASKS.csv](TASKS.csv) 指派集成负责人和独立复核人，用 [基线表](templates/BASELINE.csv) 记录真实组合。当前版本含未提交改动，避免覆盖其他人工作。
3. A01 通过后并行推进 [A02 完整候选校验](cards/A02.md) 和 [A03 接口盘点](cards/A03.md)。前者解决实时构建清单 20 项与两个发布校验仍要求 19 项的冲突。后者给 [A04 最短链路](cards/A04.md) 提供依据。两条线汇入 [A05 行为基线](cards/A05.md)。
4. 开工时按 [推进手册](implement.md) 和 [验证手册](GATES.md) 执行。若只能先看一份技术方案，读 [独立交付试验](PILOT.md)。F 和 G 的两位作者必须用同一份冻结的 L1 和 L2 上游，分别完成 L4 观察员和 L3 援护者。名称与数值仅作验证。
5. 实施阶段按卡片回填 CSV 及证据。以台账状态和复核记录决定是否进入下一阶段。H04 只产出发布评审材料。

## 按问题查资料

| 需要了解 | 文件 |
|---|---|
| 目标、范围、风险和完成标准 | [prd.md](prd.md) |
| 各层各管什么，引擎如何收口 | [design.md](design.md) |
| 六个岗位、依赖顺序和人日估算 | [implement.md](implement.md) 和 [PHASES.csv](PHASES.csv) |
| 现有能力、源码位置和需要验证的推断 | [SOURCES.md](SOURCES.md) |
| 派工与验收 | [TASKS.csv](TASKS.csv)、[TESTS.csv](TESTS.csv) 和 cards 下的 33 张卡 |
| 各仓库的依赖、建议批次和代表用例 | [MODULES.csv](MODULES.csv) |
| 独立角色交付与接口不足时的处理 | [PILOT.md](PILOT.md)、[能力表](templates/CAPABILITIES.csv)、[缺口单](templates/GAP.md) |
| 构建、双端、性能和发布恢复 | [GATES.md](GATES.md)、[RELEASE.md](RELEASE.md) |
| 交接和持续跟踪 | [证据](templates/EVIDENCE.md)、[变更说明](templates/PR.md)、[兼容表](templates/COMPAT.csv)、[真人记录](templates/SESSION.csv)、[指标表](templates/METRICS.csv) |

## 台账用法

可用 Excel 或其他表格工具以 UTF-8 打开，编号、版本、人日、组合编号按文本导入，保留 CSV 表头和逗号分隔。不要直接双击后把人日范围保存成日期。只编辑跟踪字段，不能用空白结果表示成功。登记脱敏证据链接或受控编号。建议指定一人维护总台账，各仓用证据模板交接。

| 文件 | 可编辑字段 | 状态取值 |
|---|---|---|
| TASKS.csv | 状态、负责人、复核人、交付证据、备注 | 待办 / 进行中 / 受阻 / 待复核 / 完成 |
| TESTS.csv | 结果、证据、组合编号、备注 | 未执行 / 通过 / 失败 / 受阻 |
| MODULES.csv | 状态、责任人、证据 | 待复核 / 进行中 / 受阻 / 通过 |
| PHASES.csv | 决定、复核人、证据 | 待审 / 退回 / 通过 |

通过或失败的用例要有证据和组合编号。F/G 通过用例使用同一个冻结编号，具体环境写入备注。任务完成需要两组用例通过、交付证据和不同的负责人及复核人。G04 要求全部模组复核。阶段全部卡片完成后，复核人检查公共项目再签认。更换冻结时保留旧台账副本，将受影响项及其后续阶段恢复为未通过状态。

## 工具

在解压后的包根目录执行。仅需 Python 3.10+ 标准库。Windows 可用 `python`。freeze 另需 Git 与独立上游检出。

```bash
python3 -B tools/progress.py
python3 -B tools/plan.py check
python3 -B tools/plan.py next
python3 -B tools/plan.py brief A01
python3 -B tools/plan.py gate A
python3 -B tools/plan.py gate
```

check 验证计划结构、前置关系、任务卡、覆盖与登记一致性。next 给出当前阶段可开工或待处理的任务。brief 输出一张原始卡。gate A 检查到 A 为止，gate 默认检查到 H。未放行时返回 2 是初始预期，格式或依赖错误返回 1。上述工具只读，不代替真实测试、独立评审或发布授权。

在工作区根还可运行 `python3 -B docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/tools/plan.py check --manifest workspace.manifest.json` 比对计划快照与实时启用清单。`tools/scope.json` 是本批计划范围，不能当作正式发布批准文件。实际模组范围变化时先评审差异，再修订任务包与检查基准。`tools/freeze.py` 的输入、示例与局限见 GATES 的 V5。

在工作区根目录运行下列命令可以同时查看台账与这一轮性能窗口的采集进度。省略 `--performance` 可只读台账。汇总器先检查台账结构，运行中的摘要不能作为预算达标或签批依据。

```bash
python3 -B docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/tools/progress.py --manifest workspace.manifest.json --performance build/sre-20261220/perf
python3 -B -m unittest discover -s docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/tools -p 'test_*.py'
```

第二条命令使用独立的临时目录和内存样本，覆盖性能进度、尾延迟统计和 [T33 真人记录](evidence/T33.md) 的字段约束。测试不会改写台账或增加实测局数。

## 交付边界

SHA256SUMS 用于核对原始包内文件，回填台账后相应摘要自然变化。保留原始压缩包。证据目录只收录脱敏记录、报告和摘要。工作区、L1 与 Core 包含本轮实现，其他子仓保留原输入。未执行正式发布、推送或线上切换。
