# G04 存量迁移与双预设复核

2026-12-20，第二作者复核 [FR07-896a634b3a64](upstream-fr07.json) 的 20 项隔离组合。**G04-1 有构建依据，G04-2 两档各组均有通过的代表样本。** 下列专项建议随迁移批次补测。只读复算本地报告，图形结果据 [H02](H.md) 和[客户端断言](../../../../verification/closeout/client/java/WorkspaceRound.java)，未调取远端原件或重跑。

## 迁移与 H01

[清单](../MODULES.csv)与[迁移表](MIGRATION.csv)逐仓核对，层、ID、版本、前置及批次一致。构建按依赖顺序，停用顺位 1～20 均先消费者后上游，每仓有清理和旧接口删除条件。旧组到 FR07 有 18 仓输入树不变，17 个主包同摘要。[迁移计划](G04-migration.md)已处理歌手报价和开局预约，21 条存量 SPI 引用到期须复审。

复算迁移表共 63 项编译任务，额外和缺失上游类均为零。20 个主包摘要与[验证记录](verification-fr07.json)、`full7/build/verification/SHA256SUMS` 和 `full7/build/closeout/acceptance.json` 一致。构建 XML 共 3,682 项，含 45 项角色边界。另解析 `logs/fr07-{alone,core,lottery,settlement}.xml` 各 110、137、110、1 项，三种组合各跑两档的[六份 GameTest](review-H01.md)也均无失败、错误或跳过。路径相对 `build/sre-20261220/`。

## G04-2 逐组对照

| 分组 | 已有证据 | 建议在隔离副本两档分别补测 |
| --- | --- | --- |
| 基础 2 | [同刻投票与命令竞态](B.md)、迟到取消、[新旧端商店](D.md)、两档 Core 角色写入通过 | 跨局重送旧索引请求，核对拒绝原因、新局号和余额不变 |
| 覆盖 1 | 两档均加载覆盖包。CLASSIC 额外注册为零，PRODUCTION_V5 替换 2 项、修改 17 项（通用 16 项另加 `creeper_color`）。处刑人掉枪、坏项隔离及还原已测 | 逐条触发修改，交换冲突包顺序，核对生效方、颜色和卸包后还原 |
| 角色 10 | 奶酪有无牛仔、萃香形态与重连通过。timegap 专项另记 | 暗卫旧包施技换角、命途只读零分配与重连增量、风凉叠加后跨局清空、萃香撤装、小小恶魔随胜被否决、军团互换、梦境目标离线强停、红的敌我旁观字段分别核对 |
| 玩法 5 | 七海训练假人不落档、牛仔权限和邮件重试、Lottery 库存及额度已测。[结算](C.md)和[恢复](T34.md)另证防重 | 七海训练武器进正式局不误伤，小羽跨世界重连后复活失败不扣费、成功只扣一次，沃芬保留 Lottery，空枪或判死取消不记击杀。牛仔目标离线后核 AI 清理，模拟丢失 `game.endAck` 和 `mail.rewardAck` 后重试，结算和奖励各一次 |
| 外观 2 | 两个提供者注册、衣柜预览和动作回执通过。pifu 分类型预览使用可选匹配 | 离线工作台保存后逐包指定实际 ID，双端切装、换世界、重连核对一致。移除测试资源检查诊断，恢复后无残留 |

复算两档登记数为 260、262，均无无效项。有效字段表各 260 行，生产档替换 `creeper` 和 `delayer`，另有 4 个同名 ID 字段变化。登记与禁技检查不能证明逐技能成功。NPC 回环仅验证握手。[T33](SESSION.csv) 真人和语音、命途 Loader 版本选择、维护人及正式范围仍待确认。本页不代签。

## 追加复核 · timegap 新旧对照

**原 G04-2 的双预设代表样本和回归比较结论可保留。新增边界检查四次均失败，两个缺陷在旧组已存在。** 不能据此认定 timegap 全部通过或允许发布。以下只核本地文件，未运行 JVM。

按[试验脚本](../../../../verification/sre-refactor/migration/trial.py)核对 `build/sre-20261220/migration/`。旧组 `m00a`、FR07 `m07b` 各两档装入与撤下，8 份 XML 均通过且摘要符合各自 `results.json`。新增[跨局检查](../../../../verification/sre-refactor/migration/java/MigrationGameTest.java)只跑装入组合，夹具与基础组不同。旧组 `edge00` 与 FR07 `edge07` 的脚本、Java 及共享输入一致。四组 timegap 主包和实际测试用 dev 包的 SHA-256 前 16 位分别为 `441abf6998da59ab`、`851209ae3b5502fe`。两档 `reports/perf.xml` 按 CLASSIC、PRODUCTION_V5 排列，旧组为 `eb5f0a049490ffa1`、`832d43be9da98d3c`，FR07 为 `17d029c956365611`、`3e315f4738920193`。

| [边界用例](../../../../verification/sre-refactor/migration/java/TimegapTrial.java)四次共同观察 | 隔离副本源码解释与复测建议 |
| --- | --- |
| 时隙在第二局首次采样前读到与当前位置不同的快照。均为 `stale=true cast=false jumped=false`，未看到跨局传送，快照具体采样时点未知。 | `TimeSlotComponent.java` 第 35～52、66～67 行重置游标后仍可能读取旧槽 0，`TimeSlotAbilityHandler.java` 第 139～145 行只重置限购和缓刑。开局显式清空历史，零样本返回空。复测解除其他禁技条件，断言首次拒绝且次数、冷却不变，随后不足 100 tick 只回到本局最早记录。 |
| 刺玫信标只记录本人，扣 100 后余额 1,100。再购沙漏均为 `rejectedMove=true session=true paid=false`。当场位移并留会话，余额和累计花费未变，未标记已用。未测会话持续时间。 | `TimeGapShopHandler.java` 第 153～165 行先传送再查投影数。`VendelaProjectionHandler.java` 第 77～101 行先结算旧会话，忽略实体加入结果，零投影也登记。建议仅计实际生成成功的投影，有效后再提交位移和会话。复测仅本人、目标离线、生成失败及重复购买，失败无副作用，正常购买只扣一次 400。 |

建议修复副本单独编号，保留四份失败原件，两档重跑装撤和边界用例。修复结果另核。

## 第二次复核 · timegap 解除禁技与隔离修复

**修订观察结论。** [新版夹具](../../../../verification/sre-refactor/migration/java/TimegapTrial.java#L77)在第二局首次采样前同时移除保护、禁技和冻结。两档新旧组均读到旧快照、成功施放、发生位移且次数改变。第一轮仅证实读到旧历史，本轮证实可实际触发，但未单独区分哪种效果曾阻止施放。刺玫未扣沙漏费用却位移并留会话。`retryChanged=true` 表示重试后仍偏离首次购买前状态，不能据此断言第二次又发生了位移。

逐份核对 `build/sre-20261220/migration/` 下 18 份 XML、启动参数、目录和实际类路径。六组使用的两个 GameTest 夹具类分别逐字节相同。下表 SHA-256 截取前 16 位，失败组保留输入和两份失败 XML，未生成通过汇总。

| 组合与目录 | `inputs.json` | CLASSIC、PRODUCTION_V5 结果 |
| --- | --- | --- |
| 旧组 `m00b`、`edge00b` | `9d437f81f4ed60bc` | 常规装撤 4 次通过，边界 2 次失败 |
| FR07 `m07d`、`edge07b` | `a27447103777dca5` | 常规装撤 4 次通过，边界 2 次失败 |
| 提案 `fix07-normal`、`fix07` | `a92905337e4b5d2f` | 常规装撤 4 次及边界 2 次通过 |

[补丁](../../../../verification/sre-refactor/migration/timegap-proposal.patch)摘要为 `141d920f16662ca1`。直接对 FR07 执行 `git apply --check` 在两份 CRLF 文件上失败。[还原脚本](../../../../verification/sre-refactor/migration/prepare_proposal.py)仅向隔离副本应用补丁，再按文件恢复行尾并核验摘要。实核 `rebuilt-proposal` 与 `proposal` 的 timegap 模组排除构建和缓存等目录后 62 份文件逐字节一致。相对 FR07 仅 4 份 Java 源码变化，主包与 dev 包各有 5 个 class 条目变化。

两个提案目录与 FR07 的输入记录仅差 `experiment`，且 `releaseEligible=false`。177 项类路径只替换 timegap dev 包，摘要由 `851209ae3b5502fe` 变为 `1883ce0a13cf4db4`，撤装后 176 项无该包。未替换 FR07 主包。G04-2 的原代表样本结论保留，两项存量缺陷仍阻断正式纳入，修复通过只适用于提案。

- 时隙开局重置游标，空历史返回空。两次手动采样后取本局最早位置已实测。满 100 次仍按原环形索引读取，建议补测第 99、100、101 次、空历史时的冷却和致死被动。开局会重置全服在线玩家历史，若多维度独立开局需核对其他局不受影响。
- 沙漏先确认实体加入成功并登记非空会话，再传送。仅本人时连续两次拒单均保持原状，正常购买只计一次 400。已有会话改为直接拒绝。建议补测旧会话未结算、目标离线、实体加入失败，以及会话登记后传送中断时是否残留投影。上述风险尚未复现。

## 第三次复核 · 时隙缓刑来源与第二提案

独立读取 `build/sre-20261220/migration/` 原始输入、类路径、`checks.txt`、XML 和运行日志，复算后核对[各批汇总](reactions-fr07.json)。**双预设对照中 6 次失败、4 次通过。旧组和 FR07 原包均失败，第一提案仍丢失攻击者，第二提案在两组均通过。** 另有 `r07a` 4 次诊断均失败，每次仅 22 项，缺第二局平民死亡对照，原包两档还记录 React7 被列车撞死，不能据此认定旧缓刑跨局生效。

### 两档分别核对

[新版夹具](../../../../verification/sre-refactor/migration/reactions/java/TimegapReactionTest.java)在 `r07b` 和 `r00a` 的编译字节一致。每次 23 项顺序与取值完整，XML 各一例，结果与失败标志相符，无跳过或异常中止。共 230 项，190 真、40 假。按 CLASSIC 和 PRODUCTION_V5 分别核对。两批输入摘要依次为 `d454b363984b43fe`、`eebc300b86e649f0`。

| 目录 | 装入的 timegap | 每档结果 |
| --- | --- | --- |
| `r07b/original`、`r00a/original` | 原包 | 9 项失败。清空后仍有历史，重复开启投影丢失原会话，目标离线时拒单仍位移并留会话，攻击者死亡或离线后受害者仍死，新局历史非空且主被动均可触发 |
| `r07b/trial-1` | 第一提案 | 仅 `sourceEliminated` 与 `sourceDisconnected` 两项失败 |
| `r07b/trial-2`、`r00a/trial-1` | 第二提案 | 23 项通过。两组使用相同的第二提案 dev 包 |

- 游戏回放能识别四次有来源攻击，原包和第一提案的前五条缓刑却都记为 `none`。[追加补丁](../../../../verification/sre-refactor/migration/timegap-keep-source.patch)移除以空来源处理致死伤害的监听，只保留接收攻击者的事件。第二提案依次记录 React0、React1、无来源、React1、React11。React0 死亡和 React11 断线后，React2 和 React10 存活。React3 的攻击者仍活，React4 无来源，两人在第 100 tick 末处理前仍活，第 101 tick 检查时均已淘汰。React5 再受致死攻击即淘汰。`sourcedOfThree` 只计等待判断来源的 React2、React3、React10，第二提案每档均为 3/3。
- 回溯前已移开超过 2.9 格，主动次数增加一次，主被动成功后冷却均为 3,000。第二局另设平民死亡对照，分开验证空历史主动、被动和旧缓刑。99、100、101 次采样分别读第 1、1、2 条，同维度回溯成功，保留原快照后跨维度回溯被拒。投影重启直接调用处理器核对会话和实体身份，离线购买前仍有本人和目标记录，原包拒单后虽未扣费却登记零投影会话。
- 跨维度用例手动创建组件，未测不同世界同时开局，也未注入实体加入失败或传送中断。这 10 次运行都记录了离线认证、首次读取服务器属性和山羊角标签错误。

### 补丁与原边界复验

本节摘要均取 SHA-256 前 16 位。原补丁 `build/sre-20261220/migration/timegap-keep-source.patch` 为 `ebbca0ad8ef55835`，[整理版](../../../../verification/sre-refactor/migration/timegap-keep-source.patch)为 `a1612bcaac69efab`。分别在内存还原并恢复 CRLF 后均得到 `ed7983f7a54c54a1` 的同一份源码。[还原脚本](../../../../verification/sre-refactor/migration/prepare_rewind.py)生成的 `rebuilt-proposal2` 和实测 `proposal2` 的 timegap 输入 62 份逐字节相同。相对第一提案只改 `TimeSlotAbilityHandler.java`，主包和 dev 包各仅处理器与其 `$Pending` 两个 class 条目变化，资源不变。第二提案主包为 `5844cf624ddc909e`，实际只替换 dev 包 `16b2f68333842f86`。

另核第二提案的 `fix07b` 原边界 2 次和 `fix07b-normal` 常规装撤 4 次，6 份 XML 全部通过，输入摘要均为 `891109733aaadad7`，结果摘要分别为 `a40b8b711556a860`、`269d8e71224d6d56`。两档撤下后角色数由 260、262 降到 258、260，timegap 物品由 4 降至 0。试验标记 `releaseEligible=false`。原 G04-2 代表样本和新增失败均保留，第二提案未纳入冻结组合，本次不作发布签批。
