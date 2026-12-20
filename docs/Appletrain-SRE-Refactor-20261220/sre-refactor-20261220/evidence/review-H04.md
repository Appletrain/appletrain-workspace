# H04-2 发布评审材料完整性复核

2026-12-20，独立技术复核人 Audit。此次只验证本地检查器。20 项仍限于隔离试验，正式范围待审。未使用客户端、线上服务、真实玩家或交易，未填写阶段决定，也未生成正式评审索引。

## 实测结果

在工作区根目录执行以下命令。

```bash
python3 -B -m unittest discover -s scripts -p 'test_*release*.py' -v
python3 -B scripts/test_review_release.py ReviewTests.compare_plan -v
python3 -B scripts/review_release.py --help
```

发布相关 37 项测试通过，其中原有 23 项，新增 14 项。单独的历史对照测试也通过。正例在临时目录创建合成的 20 项候选、双端部署目录、8 阶段、33 任务、66 用例及 15 行兼容表。实际调用 `release.candidate`、`check_scope` 和安装目录校验。测试用临时范围文件模拟已审输入，用固定的输入锁替代 Git、Java 和 wrapper 环境采集。候选、清单和证据在检查前后的文件集合及字节摘要相同。正例检查 190 份文件，结果仍为 `release=blocked`。

历史对照在同一套临时台账逐次删除一个文件，每次均保留原引用。对照的 `tools/plan.py` SHA-256 为 `74c1b8ef8f4a08fe7d1ae2812be2a5c80a3dc650be72dad077b46079f9c0e026`。原登记命令 `gate H` 共 13 次仍返回 0。新检查器共 13 次拒绝，错误含具体任务或验收环节及缺失路径。

| 删除材料 | 次数 | 新检查定位 |
| --- | ---: | --- |
| 两次挑战与 H 阶段的用例证据 | 4 | F04-1、G01-1、H02-1、H04-1 |
| 挑战、双端及关键验收的独立记录 | 5 | F、G、H02、T33、T34 |
| CLASSIC 第二局原始日志 | 1 | T33 CLASSIC round 2 |
| 备份索引、未决处理说明、逐笔对账表 | 3 | T34 backup、pending review、reconciliation |

还逐项验证了空白文件、旧摘要、未纳入索引、路径越界、文件或目录软链接、篡改候选和部署、仅无图形检查、混用冻结或候选、两次挑战同作者或复用证据、任一上游产物错配、兼容行失败、例外到期等反例。对记录内容的反例会在临时包重算文件和索引摘要，以确认字段检查也能阻断。未决项完整保留并隔离、未决项及队列均为空两种对照均通过材料检查。

## 只读核对方法

正式评审沿用 [发布步骤](../RELEASE.md) 和 [原登记检查](review-H.md)。先核定范围及候选、完成独立验收并保留可信摘要。下列命令使用工作区相对路径，示意如何调用，未在正式候选上执行。

```bash
python3 -B scripts/review_release.py build/rc build/pair \
  docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220 \
  --index-sha256 "$INDEX_SHA256" --backup-sha256 "$BACKUP_SHA256"
```

`INDEX_SHA256` 和 `BACKUP_SHA256` 分别取自受控渠道独立留存的评审索引与旧备份索引摘要。现场对待核验文件重新算出的值不能证明来源可信。检查器不写入候选、不构建、不恢复世界、不更改签批。检查失败会以非零状态退出。即使材料齐全，也保留候选原有的 T33、T34 为 `pending`，发布为 `blocked`。

### 索引与记录约定

默认索引为任务包内的 `evidence/release-review.json`，可用 `--index` 指向包内相对路径。完整的合成结构示例在 `scripts/test_review_release.py` 的 `ReviewTests.build_evidence`。所有 SHA-256 使用原文件字节的小写十六进制值。不要将玩家身份、账本原文、配置密钥或真实世界文件放入公开文档。

| 索引字段 | 约定 |
| --- | --- |
| `schema`、`combination` | 版本 1 和唯一冻结编号。E04、F、G、H 的通过用例均引用该编号 |
| `candidateSha256`、`rolePolicySha256` | 候选根的 `candidate.json` 和候选工作区的 `scripts/role_edges.json`。正式范围须已审，候选须为 `local-pass`，双端均有配置文件 |
| `files` | 任务包相对路径到摘要的映射，包含四张台账、兼容表、冻结快照、九份独立记录及各处引用的原始证据。索引自身由外部摘要固定。原始证据引用使用 `evidence/` 下的相对路径 |
| `upstream` | 按 `tools/freeze.py` 生成的快照路径。对照候选锁定的两仓提交、SRE 主包及两个 API 分类器、Core 主包及 API 分类器，共五份互异摘要 |
| `compatibility` | 按 [兼容表](../templates/COMPAT.csv) 填写的 CSV 路径。保留 15 项并可扩行，`上游摘要` 填本次快照文件 SHA-256。核对两预设 T33 和旧组合恢复 T34 |
| `exceptions` | 无额外例外时为空数组。有例外时逐条填写 `owner`、`removalTest`、`expires`、`evidence`。同时按 UTC 日期检查候选角色依赖例外，到期当天即阻断 |
| `records` | E04、F、G、H01、H02、H03、H04、T33、T34 到独立 JSON 复核记录路径的映射 |

九份记录均填写 `kind`、`combination`、`upstreamSha256`、`reviewer`、`passed` 和另附的 `evidence` 路径。F、G 的 `author` 分别与 F01、G01 负责人相符，作者不同，原始证据摘要不同。H01 至 H04 和 T33、T34 还填写相同的 `candidateSha256`。

- H01 检查三份非空、互异的生命周期 XML，拒绝错误、失败与跳过。H02 核对两世界单人切换、权限与清理及独立的图形和无图形检查记录。
- H03 要求预登记预算及 20、40 人两组各至少三对独立样本，每对可见性触发计数为正。H04 附变更、分步试用及暂停条件。
- T33 在 `profiles` 分列 CLASSIC 与 PRODUCTION_V5 的重启编号及证据、至少两个真人代号和至少两局连续记录。逐局核对独立局号、投票、地图、任务、技能、商店、重连、权限、一次结算、账本、回放、语音及证据。局间核对能继续下一局。
- T34 的 `backupIndex` 为旧备份索引路径，由外部独立摘要再次核验。版本 1 记录 `source`、旧双端 `files.json` 摘要 `pairSha256`、`checkpointSha256` 与 `world` 文件摘要映射。世界至少含 `level.dat` 和 `habitrain_lottery/records/index.jsonl`。
- T34 的 `before` 和 `after` 是恢复操作前后按业务键整理的 `confirmed`、`awards`、`pending`、`queue`。包含检查点后新增的确认和奖励，逐类去重、比对，保留 `lastConfirmed` 并附 `reconciliation`。未决和待发的并集须全列入 `quarantined`，非空时另附 `pendingReview`。暂停开局与消费、旧世界可读、新写入保留、登录到下一局的核验也须逐项有结论。

## 复核边界

该工具检查材料完整性及一致性。真实身份与独立性、日志内容和采集时间、世界实际可读、账本逐笔归属、性能样本与预登记预算、例外清单是否完整，仍需据原始材料人工复核。冻结工作树内容须另按 V5 核验，实际依赖边须另按 G03 审计。T34 世界恢复演练结果另行留存。合成验收记录和本报告均不能替代两档真人对局、正式恢复复核、阶段签批或发布决定。
