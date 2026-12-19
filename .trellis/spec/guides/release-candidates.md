# 候选锁定、验证和回退

## 适用范围

19 仓整组发布或同坐标重建。顶层与子仓各自提交。开发同步仍走 sync，正式候选只读取锁定的完整提交。以下命令从顶层运行，Windows 用 python 替换 python3。每轮使用新的、只允许维护者读取的目录。

## 命令与顺序

1. 准备 Java 21、Python 3.10+、PowerShell、全部 wrapper、离线缓存和 shared-libs。运行 `python3 -B scripts/release.py lock build/rc-lock.json`。锁按提交取源，未提交的业务代码不会进入候选。若有待发布改动，先提交再锁定。
2. 运行 `python3 -B scripts/release.py rebuild build/rc-lock.json build/rc`。隔离检出 20 个仓库，复制并校验共享包，使用本机 Bash 或 PowerShell 联编。失败保留目录和日志，排查后改用新目录。工作区本机 Maven 会更新，避免不同批次并发发布。
3. 在 `build/rc/workspace` 运行 `python3 -B verification/closeout/run.py --headless`，归档 build/closeout 后运行 `python3 -B verification/closeout/run.py`。额外的双客户端探针和真人对局分别留证。
4. 回到顶层运行 `python3 -B scripts/release.py check build/rc`。将实际部署副本按下述结构放入受控目录，运行 `python3 -B scripts/release.py record build/rc build/pair`。交付前运行 `python3 -B scripts/release.py verify build/rc build/pair`。分别保存 inputs.json、outputs.json、candidate.json 与日志，禁止包含密钥和玩家信息的配置进入公开附件。

## 输入与证据

- 构建只按 workspace.manifest.json 的 depends_on 排序。build/verification/release-plan.json 将成品的 depends、suggests 和 recommends、双端环境及 workspace.presets.json 的额外要求分别记录。生产预设需要 vanilla-override。可选联动测有包与无包两种组合。
- 联编先保存每个 JavaCompile 的完整类路径清单，再用所有发行类反查归属。只允许 Core 使用 SRE 实现。缺清单或旧格式时重建。用 `python3 -B scripts/audit_api_consumers.py --require-isolation --compare previous/api-consumers.json` 对比两批新版报告。api-impact.json 记录接口类变化、旧新消费者并集、传递重编译和重测组合。指纹包含类字节，方法体变化也可能触发复测。
- 双端目录结构为 `client/mods`、`client/config`、`server/mods`、`server/config`。分别核对工作区成品并登记第三方文件。目录应仅含待核对的安装包、适配配置，存档、账本、真实交易和队列单独保留。第三方包是否适用仍由 Fabric 启动及联机验证。

## 验证与错误处理

缺仓、同名类、未公开实现、版本或摘要不符、缺本地验收均中止对应步骤。Actions 公开子集记录 unknown，禁止晋级。headless-only 仅说明无图形检查通过。local-pass 要有客户端证据。两种状态都保留 T33、T34 外部放行条件。

## 正例、基准与反例

奶酪通过 ID 查询巨化可以通过。按全量审计结果建立初始基准。直接引用 CowboyModifiers 时，报告应指明消费仓、来源和类型。用同名 JAR 覆盖后再次 verify 必须失败。

## 必测场景

运行 `python3 -B -m unittest discover -s scripts -p 'test_*.py'`。T33 在预生产专服按两档预设各重启一次，每档至少两名真实客户端连续两局，逐局记录局号、投票、地图、任务、施放、重连、唯一结算、账本、回放和语音。T34 在局末暂停开局和消费，保存交易检查点和待发队列，核对恢复后的双端、邮件、资产和下一局。通过后由发布负责人安排切换，观察一至两天并覆盖实际高峰，过渡接口清理另立任务。

## 回退操作

错误做法是把开发 dist 当线上备份或用旧存档覆盖新交易。正确做法是在切换前执行 `python3 -B scripts/release.py archive build/old-pair build/backup`，另行保存必要存档与最新交易。执行 `python3 -B scripts/release.py restore build/backup build/restored` 将校验过的安装包与配置还原到全新目录。核对 files.json 后按局末窗口整组切换，按原业务键对账，再验证登录、换角、任务、邮件、结算、回放和下一局。
