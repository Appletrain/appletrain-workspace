# FR07 变更与恢复说明

供维护人审阅。20 项隔离试验使用 [FR07-896a634b3a64](upstream-fr07.json)。工作区、L1 和 Core 的起始提交分别为 `22be31f`、`346966e` 和 `b7de8f2`，其后有未提交的工作。核对[实际源文件与包摘要](verification-fr07.json)。不会仅按 5.1.0 和 2.2.0 两个版本号识别安装组合。

| 任务 | 可观察到的行为 | 维护要求 |
| --- | --- | --- |
| B01～B04 | 预留启动请求被拒、超时或失败后可以重新发起。晚到的旧回调不能释放新预约。两种登录顺序都要恢复正确的账户和权限 | [请求与过期清理](B.md) 所述的 L1 和 Core 桥接须成对安装，留存请求标识和所属世界 |
| C01～C04 | 条件胜负先求值，拒绝后不发结果。合法终结只结算一次。使用完整角色标识区分同名胜者 | [胜负与结算](C.md) 按候选、批准和实际写入分别核对。持久化异常按业务键核查，禁止重放整局奖励 |
| D01～D04 | 同一物品可对应多个明确报价。删除首档、改序、重连或使用旧按钮时不得误购 | [商店兼容矩阵](D.md) 说明双向版本拒绝。订单绑定角色、报价、目录版本和玩家，价格由专服复算 |
| E01～E04 | 上游公开报价身份、票据编解码和胜者译名。断线重连只恢复本人有权收到的快照 | [公开面核验](review-ABI.md) 列出新成员。[会话缺口](GAP-B03.md) 记录事件先后顺序。按 [V5](E.md) 核对五份文件 |
| F、G | L4 观察员和 L3 援护者自带技能、状态和商店，独立作者使用同一冻结 | 仅在验证目录装载。[角色边界](G03.md) 与 [迁移顺序](MIGRATION.csv) 分开追踪 |
| H04 | 恢复旧世界后首局的展板能替换归档内容 | [回放缺口](GAP-H04.md) 记录旧版时钟限制。回退旧服时需等到新时钟超过旧展板的播放时刻再开始下一局 |

另有 [timegap 的三项原有缺陷](G04-timegap.md)。首刻跨局回溯、空投影拒单位移和致死回溯未保留攻击者均已在旧组及 FR07 两种预设复现。两份独立补丁只用于隔离试验，未计入 20 个主包或本轮上游变更。原有输入还原与维护人待办见 [A02](A.md) 和 [G04](G04-migration.md)。

## 上游逐文件复核

[新旧文件清单](upstream-delta-fr07.json)以开工时的实际文件为基线，按两仓原始字节逐个比较。L1 改动 137 份，其中新增 22 份，Core 改动 48 份，其中新增 4 份。两仓均无删除。L1 中的 `SREGameWorldComponent.java`、`TarotAssemblyManager.java`、`CandleBearerPlayerComponent.java`、`RoleShopHandler.java` 和 `gameplay.api` 在开工前已有修改。表中的 `alreadyModified` 标志用于识别这些文件，`before` 记录开工时的实际摘要。

本机独立保留 `build/sre-20261220/review-patches/` 下的 `star-rail-express-fr07.patch` 和 `habitrain-core-fr07.patch`。仅含两个上游相对 A-BASE20-1220 的源码、资源与测试变化，不含工作区脚本、构建产物或 timegap 试验件。使用只含受影响文件的全新副本分别执行正反向检查。正向 185 份文件与 FR07 一致，反向恢复原字节并移除新增项。已有改动的工作树不能重复套用补丁。正式集成仍需审阅涉及已有修改的行。

## 角色作者接入

保留 `sre:role_bootstrap` 与 `sre:role_client_bootstrap` 两侧入口。按 [样例构建](../../../../verification/sre-refactor/README.md) 只从 L1 的 `:api`、`:role-api` 和 Core 的 `:api` 编译，在运行时使用两个主包。两个同名角色以完整命名空间区分。对相同物品不同用途的条目，旧表仅依靠位置的写法无法安全重排。服务端资源为每项提供唯一 `offer_id`，Java 回调使用相同名称。

```json
{"offer_id": "extend", "item": "minecraft:clock", "cost": 500, "max_purchases": 1}
```

完整声明与回调见 [Observer.java](../../../../verification/probe-a/src/main/java/probe/a/Observer.java) 和 [角色资源](../../../../verification/probe-a/src/main/resources/data/probe_a/sre_roles/watch.json)。只需服务端持有的身份和目标历史使用 `SyncPolicy.NONE`，本人进度镜像用 `OWNER`。切换世界应先失效旧授权，再允许重发。客户端在 `Context.hud` 注册组件，并在[客户端资源](../../../../verification/probe-a/src/main/resources/assets/probe_a/sre_roles/watch.json) 为 `hud_widget` 写同一完整标识。缺省资源可以解析，但不会调用绘制。独立实现的伤害和解除规则见 [援护者记录](G01.md)。

L1 负责报价身份及交易校验。经典界面和 Core 的商店都从渲染时的报价提交请求。普通商店使用 `starrailexpress:store_buy_offer_v2`，红苹果商店使用 `habitrain_core:apple_shop_buy_v2`。旧索引消息仍可解码，连接两端版本不一致时提示升级，不回退到按位置扣费。正式更新时客户端和服务端应切同一配套版本。旧存档兼容范围见 [D04](D.md)，生产数据未迁移。

## 运行前和故障时

依次确认正式范围和负责人、处理命途解析差异、签认玩法顺序和性能预算、冻结清洁检出、重建并核对运行输入。任何主包或公开编译包变化都回到 E04。重做受影响的双挑战、兼容和恢复验证。双端连续两局及语音由两名真人在每个预设重启后记录于 [SESSION.csv](SESSION.csv)。

若出现跨人可见、错单、重复结算、丢档或恢复无法对账，立即暂停开局与消费。保留新写入和未决队列，按 [T34](../RELEASE.md) 在新目录恢复成套旧服、旧端、目录、配置及世界。仅合并已核实的新增局记录。余额、邮件和待发订单逐业务键核对，争议项隔离，禁止整库覆盖或重新发奖。逐项核验登录、任务、购买、回放和下一局后交独立复核人。
