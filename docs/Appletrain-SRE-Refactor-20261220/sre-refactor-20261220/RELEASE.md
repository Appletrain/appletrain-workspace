# 发布评审与回退演练

适用于 H 阶段。沿用项目的候选锁定、T33 与 T34，先通过 A02 的完整集合校验。所有命令仅是演练指引。实际发布、推送、涉及真实交易的切换另行批准。

## 1　冻结组合与兼容表

- 每项变更记录根仓与受影响子仓提交、API 和网络版本、分类器、实际加载文件摘要、预设、存档格式、回退目标和测试结果。相同坐标无法证明字节相同。
- 必测覆盖 SRE 单装、SRE 加 Core、奖励链、旧的已编译插件配新上游、新旧客户端安全兼容或明确拦截、新旧报价目录、旧世界副本、两套正式预设、试验包的单装与撤装。可选联动补提供者存在和缺席两组。按 templates/COMPAT.csv 扩行。
- 清单按受审版本。PRODUCTION_V5 的额外提供者包含 vanilla-override，CLASSIC 的额外列表为空。这两个差异列表不代表全部实际加载包。独立挑战使用独立测试组合。正式发布排除试验包。
- 候选重建后与 E04 不同，先查原因，重新冻结与复验。可以针对锁定重建的正式候选重新执行挑战，在独立副本加载样例，保留正式目录原状。

## 2　候选路径

在已提交、干净、经过批准的隔离检出执行。每轮选择未使用的输出目录。锁定前对照脚本当前帮助和 `.trellis/spec/guides/release-candidates.md`，校验 Java 21、Python 3.10+、PowerShell、缓存与第三方输入。多个批次不要并发写本地 Maven。

```bash
python3 -B scripts/release.py lock build/rc-lock.json
python3 -B scripts/release.py rebuild build/rc-lock.json build/rc
```

在 `build/rc/workspace` 先执行无图形检查并归档该次 build/closeout。本轮图形测试仅用指定测试服上的客户端隔离副本。正式完整检查也需在获准的图形测试环境另行执行，不能从自动化演练推定真人验收通过。

```bash
python3 -B verification/closeout/run.py --headless
python3 -B verification/closeout/run.py
```

回到原工作区顶层。准备隔离的 `build/pair`，分别包含 client 与 server 下的 mods 和 config。使用对应安装包及脱敏测试配置。存档、账本和队列分别保管。

```bash
python3 -B scripts/release.py check build/rc
python3 -B scripts/release.py record build/rc build/pair
python3 -B scripts/release.py verify build/rc build/pair
```

保存 inputs、outputs、candidate、校验和与脱敏结果。headless-only 只完成无图形检查。local-pass 后仍需下面两项。

## 3　T33 真人验收

见[现场步骤](evidence/T33.md)、[四局登记表](evidence/SESSION.csv)和[待填评审记录](templates/T33.json)。

预生产专服分别按两档预设各重启一次。每档至少两名真实客户端连续两局，总计至少四局。每局记录局号、投票、地图、任务、技能、商店、重连、观察权限、唯一结算、账本、回放与语音。切换前后记录双端摘要。每个预设至少一次验证下一局可重开。失败保留输入，在同一修复组合重新验收受影响组。

## 4　T34 恢复演练

先在副本模拟局末暂停开局和消费。保存旧双端安装包与配置、世界副本、交易检查点、未决订单、邮件及待发队列，记录最后已确认业务键。预先测量可恢复时间和可接受停机窗口。

```bash
python3 -B scripts/release.py archive build/old-pair build/backup
python3 -B scripts/release.py restore build/backup build/restored --manifest-sha256 "$PAIR_SHA256"
```

仅恢复到新目录，核对 files.json、双端安装包和配置。按业务键比较检查点后的增量，隔离不明确交易，禁止覆盖新交易、重放全部奖励或直接把开发 dist 当备份。再验证登录、换角、购买、任务、邮件、资产、结算、回放、下一局与队列归零或可解释的未决数。记录耗时、差异及复核人。

双端备份的 `files.json` 摘要由备份方在独立位置保存并作为 `PAIR_SHA256` 传入。分别保存评审索引和世界备份索引摘要，授权后由独立复核人执行以下检查。缺任一原始记录、授权或完整性校验时保持阻断。

```bash
python3 -B scripts/review_release.py build/rc build/pair docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220 \
  --index-sha256 "$INDEX_SHA256" --backup-sha256 "$BACKUP_SHA256"
```

回退前另查维修模式的活动玩家和未归还快照。版本 1 的可选来源字段及玩家授权标签需由新组合收尾，再在副本用旧组验证。当前的 [回放演练](evidence/GAP-H04.md) 仅核对测试身份和业务记录。原版维修背包与玩家数据分开落盘，异常断电时不能假设两者同时提交。

## 5　何时停止和如何扩大

| 触发 | 立即行动 | 重新进入条件 |
|---|---|---|
| 版本或输入不符、试验包污染、隐藏信息可见 | 阻断该组合，隔离证据 | 重建并按受影响阶段重验 |
| 误扣费、重复发放、错误赢家、无法开局 | 暂停相关消费和新局，保存状态与队列 | 配套恢复，按业务键对账，复验故障场景与下一局 |
| 性能超预算 | 暂停扩大范围，分离可撤回的优化 | 同条件复测，正确性与预算都通过 |
| 文档或兼容条件不明 | 留在内测并补足证据 | 独立作者按文档复现 |

通过 H04 只代表材料齐备。由发布负责人另行决定内部试用、小范围试用和扩大。每一步明确值守人、观察指标与回退窗口，建议观察一到两天并覆盖实际高峰。观察结束后另立旧接口删除和后续迁移任务。
