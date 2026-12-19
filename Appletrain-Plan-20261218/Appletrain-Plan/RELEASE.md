# 验证、发布与回退

## 1　先保留原始记录

将方案包解压到 appletrain-workspace 的同级目录，两个文件夹分别命名 Appletrain-Plan 和 appletrain-workspace。以下命令在工作区根目录执行。工作区使用纯英文无空格路径，准备 Java 21、Python 3.10+、Git、共享依赖和完整模块，pifu 的相关校验还需 PowerShell 7。优先在独立测试工作区执行，完整构建会写本地 Maven、dist 和构建缓存。

**快照辅助工具。** 它只读取受信任的本地工作区，将结果打印为 JSON。把结果存到工作区外，避免记录文件本身污染 Git 状态。下列文件名仅为示例，每次候选使用独立文件名，避免覆盖历史证据。

Linux / macOS

```bash
python3 -B ../Appletrain-Plan/tools/snapshot.py . > ../before.json
python3 -B scripts/check_mixin_ratchet.py --workspace . --strict --mod qihai
```

Windows PowerShell 7

```powershell
python -B ../Appletrain-Plan/tools/snapshot.py . > ../before.json
python -B scripts/check_mixin_ratchet.py --workspace . --strict --mod qihai
```

每条命令分别核对退出码。快照返回 0 表示未发现工具覆盖范围内的异常，1 表示比较时发现差异，2 表示快照有待核问题，3 表示输入错误。七海的初始检查预计失败，完成 01B 与 01C 后应恢复通过。

快照记录各 Git 仓完整 HEAD 与是否有改动、工作区清单摘要、共享及 dist 目录顶层 JAR 和模块 build/libs 下现有的 *-api.jar 摘要。通过内置 fabric.mod.json 对账成品，识别缺失、重复和版本不符。它不保存未提交补丁，不校验远端来源，不判断所有 API 包是否齐备，也不会核查线上实际安装目录。evidence/baseline.json 是远程源码复核资料，格式与本地快照不同。

## 2　逐仓构建，再执行组合检查

开发时使用仓库自带 wrapper，在受影响模块目录执行下列命令。依赖顺序按清单排列，发布了上游接口后应重新构建消费者，注意原坐标下的旧 Loom 映射缓存。

```bash
# 需要向本地 Maven 提供构件的上游
./gradlew build publishToMavenLocal --no-daemon
# 叶子模块
./gradlew build --no-daemon
```

Windows 将 ./gradlew 换成 .\\gradlew.bat。以下回到工作区根目录。正常完整构建已经调用 verify_workspace.py。单独复查旧产物前，先确认它们确实来自当前源码。

```bash
./build-all.sh
python3 -B scripts/verify_workspace.py
python3 -B scripts/audit_api_consumers.py --require-isolation
python3 -B -m unittest discover -s scripts -p 'test_*.py'
python3 -B verification/closeout/run.py --headless
```

Windows 使用 .\\build-all.ps1 和 python。任意必测命令失败都要先记录原因。无图形结果 headless-only 不能替代带客户端的 local-pass。重新执行前归档已有 build/closeout 记录，脚本会刷新测试目录。

```bash
python3 -B verification/closeout/run.py
python3 -B ../Appletrain-Plan/tools/snapshot.py . > ../candidate.json
python3 -B ../Appletrain-Plan/tools/snapshot.py . --compare ../before.json
```

比较列出变更字段路径。预期改动逐条关联 PR，非预期漂移先排查。源代码提交相同但成品摘要不同，需检查依赖、工具链和归档时间等，不能仅凭差异认定玩法改变。发布前再和 candidate.json 比较，确认候选未被其他构建覆盖。

## 3　完整候选需要哪些证据

- 工作区与 19 仓完整提交、共享包和接口包摘要、Java 与 Gradle 版本、两套预设、构建日志和实际成品摘要。分开记录服务端和客户端目录，勿把 :api、:role-api、:dev 包装入运行目录。
- build/verification 下的接口消费者、Mixin 清单与校验值，build/closeout/acceptance.json 及日志，另附 34 项验收表。已有自动化不能自动覆盖所有新增场景。
- 预生产用独立测试存档。PRODUCTION_V5 和 CLASSIC 分别重启切换，每档至少两名真实客户端连续两局。记录地图轮换、语音、掉线重连、角色成功施放、奖励到账和回放。若要承诺 40 人容量，另做高峰技能负载试验。
- 归档完整旧双端包、实际配置和必要存档备份。快照不含这些文件。确定待发奖励、邮件队列与账本检查点，禁止将令牌或玩家隐私数据放入公开附件。

## 4　何时停止与如何恢复

| 触发情况 | 即时动作 | 复验 |
| --- | --- | --- |
| 缺仓、编译失败、严格检查失败或候选摘要异常 | 停止晋级，保留失败日志与原部署 | 修复后从固定输入重建受影响组合 |
| 身份被误改、角色信息泄漏、跨局残留、掉落异常 | 暂停新对局，保留局号、玩家匿名标识和日志 | 用原用例及反向顺序复测 |
| 重复发奖、库存不一致、待发队列不明 | 暂停相关消费与重试，保存交易检查点 | 按原业务键对账，确认一次到账后再恢复 |
| 客户端与专服不匹配 | 停止混用，恢复同一批次双端 JAR 与配置 | 先核对哈希，再测试进服与完整结算 |

回退建议先禁止新开局，结束或安全终止当前局，保留故障成品和最新交易记录。恢复前一批已验证的双端组合及适配配置，核对摘要和存档兼容。禁止直接用旧资产备份覆盖切换后的真实交易。验证登录、换角、任务、结算、邮件、回放和下一局，再恢复对外开放。

## 5　包内自测

在方案目录运行 `python3 -B tools/test_snapshot.py -v`。它仅在临时目录创建测试 Git 仓与模拟 JAR，检验稳定快照、摘要变化、缺仓、脏工作树、版本不符、重复与缺包。六个测试函数的结果保存在 evidence/tool-tests.txt。游戏与正式工作区的验证结果需另行填写。
