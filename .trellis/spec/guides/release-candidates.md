# 候选锁定、验证和回退

## 适用范围

整组发布或同坐标重建。完整集合由独立评审的 `scripts/release-scope.json` 定义。当前修订 `20261220-1` 含 timegap 共 20 项，`approved=false`，仅供隔离试验。顶层与子仓各自提交。开发同步仍走 sync，正式候选只读取锁定的完整提交。以下命令从顶层运行，Windows 用 python 替换 python3。每轮使用新的、只允许维护者读取的目录。

## 命令与顺序

1. 准备 Java 21、Python 3.10+、PowerShell、全部 wrapper、离线缓存和 shared-libs。运行 `python3 -B scripts/release.py lock build/rc-lock.json`。锁按提交取源，未提交的业务代码不会进入候选。若有待发布改动，先提交再锁定。
2. 运行 `python3 -B scripts/release.py rebuild build/rc-lock.json build/rc`。隔离检出顶层与全部受审子仓，复制并校验共享包，使用本机 Bash 或 PowerShell 联编。失败保留目录和日志，排查后改用新目录。工作区本机 Maven 会更新，避免不同批次并发写入同一仓库。
3. 在 `build/rc/workspace` 运行 `python3 -B verification/closeout/run.py --headless`，归档 build/closeout 后运行 `python3 -B verification/closeout/run.py`。额外的双客户端探针和真人对局分别留证。
4. 回到顶层运行 `python3 -B scripts/release.py check build/rc`。将实际部署副本按下述结构放入受控目录，运行 `python3 -B scripts/release.py record build/rc build/pair`。交付前运行 `python3 -B scripts/release.py verify build/rc build/pair`。分别保存 inputs.json、outputs.json、candidate.json 与日志，禁止包含密钥和玩家信息的配置进入公开附件。

## 输入与证据

- `check_scope(modules, presets, *, local=False)` 和 `require_full(info, *, local=False)` 共用同一份清单。锁和运行报告逐项检查 `id`、`dir`、`repo`、`mod_id`、`version` 与两套预设。前四项分别按大小写折叠去重。锁额外固定清单修订与文件摘要。仅本地联编可用 `local=True` 检查未批准集合，其余检查仍执行。变更清单时保留独立审核。
- L1 的 `provides` 与 Core 的 `depends` 必须同有或同无 `starrailexpress_lifecycle_v2`，同版本号的混搭也拒绝。角色包的编译依赖另由 `scripts/role_boundaries.py` 核对。详见[对局、商店与断线契约](../star-rail-express/common/round-contracts.md)。
- 构建只按 workspace.manifest.json 的 depends_on 排序。build/verification/release-plan.json 将成品的 depends、suggests 和 recommends、双端环境及 workspace.presets.json 的额外要求分别记录。生产预设需要 vanilla-override。可选联动测有包与无包两种组合。
- 联编先保存每个 JavaCompile 的完整类路径清单，再用所有发行类反查归属。只允许 Core 使用 SRE 实现。缺清单或旧格式时重建。用 `python3 -B scripts/audit_api_consumers.py --require-isolation --compare previous/api-consumers.json` 对比两批新版报告。api-impact.json 记录接口类变化、旧新消费者并集、传递重编译和重测组合。指纹包含类字节，方法体变化也可能触发复测。
- 双端目录结构为 `client/mods`、`client/config`、`server/mods`、`server/config`。分别核对工作区成品并登记第三方文件。目录应仅含待核对的安装包、适配配置，存档、账本、真实交易和队列单独保留。第三方包是否适用仍由 Fabric 启动及联机验证。

## 验证与错误处理

缺仓、同名类、未公开实现、版本或摘要不符、缺本地验收均中止对应步骤。Actions 公开子集记录 unknown，禁止晋级。headless-only 仅说明无图形检查通过。local-pass 要有客户端证据。两种状态都保留 T33、T34 外部放行条件。

| 输入 | 预期 |
|---|---|
| 本地全量，范围未批准 | 身份与预设仍须匹配。正式 lock 和候选校验拒绝 |
| 等量替换、重复目录、未知来源或缺预设提供者 | 拒绝，指向变更项 |
| 旧版配套双端或新版配套双端 | 核对安装包与配置后才可继续兼容验证 |
| 恢复源更改、外部索引摘要不符或非空目标 | 停止恢复，保留输入并重新核实 |
| 缺 F/G 任一挑战、真人对局、恢复记录或审查摘要不符 | 评审拒绝，指向证据或任务。签字和发布另行决定 |

## 正例、基准与反例

奶酪通过 ID 查询巨化可以通过。按全量审计结果建立初始基准。直接引用 CowboyModifiers 时，报告应指明消费仓、来源和类型。用同名 JAR 覆盖后再次 verify 必须失败。

## 必测场景

运行 `python3 -B -m unittest discover -s scripts -p 'test_*.py'`。T33 在预生产专服按两档预设各重启一次，每档至少两名真实客户端连续两局，逐局记录局号、投票、地图、任务、施放、重连、唯一结算、账本、回放和语音。T34 在局末暂停开局和消费，保存交易检查点和待发队列，核对恢复后的双端、邮件、资产和下一局。通过后由发布负责人安排切换，观察一至两天并覆盖实际高峰，过渡接口清理另立任务。

## 回退操作

开发 dist 无法替代线上备份。用旧存档覆盖新交易会丢失业务键。在切换前执行 `python3 -B scripts/release.py archive build/old-pair build/backup`，另行保管 `files.json` 的 SHA-256、必要存档与最新交易。以下命令在新目录核对安装和配置，随后独立检查评审材料。三个外部摘要分别对应双端备份清单、评审索引和旧备份索引。

```bash
python3 -B scripts/release.py restore build/backup build/restored --manifest-sha256 "$PAIR_SHA256"
python3 -B scripts/review_release.py build/rc build/pair docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220 \
  --index-sha256 "$INDEX_SHA256" --backup-sha256 "$BACKUP_SHA256"
```

按原业务键对账，再验证登录、换角、任务、邮件、结算、回放和下一局。缺少外部摘要时，兼容模式只能核实备份内部一致性。运行 `python3 -B -m unittest discover -s verification/sre-refactor/launcher -p 'test_*.py'`，断言旧业务键、结算次数和未决队列受保护。测试服的合成局只导出计数与摘要。
