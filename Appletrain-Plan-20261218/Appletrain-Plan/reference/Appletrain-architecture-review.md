# Appletrain 模组架构评审与改造建议

2026-12-18 · Minecraft 1.21.1 / Fabric · 供维护者评审

**建议保留多仓、现有模组 ID 和 L1–L4 构建顺序。下一步优先让角色包能独立编译、让临时效果可以按来源撤销、让同一批成品可以重建。** 先用奶酪、牛仔和 Bing 验证改法，暂时不增加玩家需要安装的 JAR。

本次抽查默认分支的源码和构建配置，逐仓核对可读取的生产 Mixin 清单。[工作区清单](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/workspace.manifest.json)列 19 个模组，可读取 12 个模组及工作区本身。另 7 个模组仅参考清单与[第四步本地验收记录](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/docs/phase3/verification.md)，未复跑构建、客户端或多人对局。下文的拟议接口和验收条件尚未实施。

## 1. 当下该保留什么

- 12 个可读模组共 217 条生产 Mixin 声明，其中 SRE 160、Core 42，其余十仓合计 15。工作区全量记录为 218 条。两组数字统计范围不同。继续拦截跨模组私有注入，保留确有需要的原版适配。性能单独用实测判断。
- 可复用的正例是任务选择。[SRE](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/api/java/io/wifi/starrailexpress/contract/economy/QuestEvents.java#L12-L25) 只给候选项并核验返回值，[Core](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/task/TaskSelector.java#L48-L56) 负责合并原版与 DLC 候选，[奶酪](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/src/main/java/com/cheese/rolepack/CheeseRolePack.java#L52-L57) 在肥宅生效时选择任务。职业权重留在职业包里。未来若两个监听器都能选中同一玩家，需明确优先级。当前实现取首个有效结果。
- 将构建顺序与运行时职责分别记录。牛仔先于奶酪编译，不代表所有安装奶酪的服务器都应安装牛仔。生产预设需要原版覆盖包，也不代表所有 SRE 模式都应硬依赖它。

| 位置 | 建议归属 | 约束 |
| --- | --- | --- |
| SRE | 对局执行、战斗与经济结算、原生角色及修饰符注册、原版适配 | 对同一动作只结算一次，向外给出判定所需的只读数据 |
| Core | 跨包角色注册、配置快照、对局标识、状态清理、任务与投票协调 | 普通角色通过 v2 声明行为。SRE 具体类的使用逐步集中到适配代码 |
| Lottery | 跨局资产、库存、邮件、额度、外观持有数据 | 只有它提交相应资产变更，其他包通过明确的查询或命令访问 |
| 角色、外观与平衡包 | 技能、任务权重、模型和特定预设的数值规则 | 通过 ID、公开事件或窄接口协作，禁止替别的包做初始化 |
| Workspace | 依赖关系、组合测试、发布清单 | 区分编译依赖、运行必需、可选联动、特定预设必需 |

## 2. 第一个改动选奶酪和牛仔的“巨化”

**现象。** 奶酪的 [fabric.mod.json](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/src/main/resources/fabric.mod.json#L24-L36) 将牛仔列为建议安装项，[build.gradle](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/build.gradle#L65-L72) 却需要牛仔完整包参与编译。[CowboyGigantismCompat.java](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/src/main/java/com/cheese/rolepack/compat/CowboyGigantismCompat.java#L35-L75) 有加载保护，但仍调用牛仔的注册函数并读取静态字段。牛仔在[自身初始化](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/java/com/cowboymod/CowboyMod.java#L105)时已经注册，[注册函数](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/java/com/cowboymod/modifier/CowboyModifiers.java#L55-L66)也有重复调用保护。这里的主要问题是编译耦合和效果归属。

**需要验证的风险。** 玩家原本已持有巨化时，绑定方法同样返回成功。[OtakuRole.java](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/src/main/java/com/cheese/rolepack/role/OtakuRole.java#L252-L268) 把成功记为已绑定，锻炼达标后执行移除。[底层组件](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/org/agmas/harpymodloader/component/WorldModifierComponent.java#L93-L125)按玩家和修饰符删除，无法区分随机抽中、管理员赋予和职业附加。若玩法要求锻炼只移除职业附加的巨化，就有误删风险。若策划明确要求清掉一切巨化，应单独声明为强制清除并写测试。

1. 先加用例，再替换查询。SRE 已在 [gameplay.api](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/roleApi/gameplay.api#L577-L580) 公开 `HMLModifiers.getModifier(ResourceLocation)`，直接查 `western_cowboy:gigantism`。在注册完毕后解析，未安装时跳过联动。不要在静态初始化阶段永久缓存空值。
2. 返回结果至少区分“不可用、原有、由本次新增”。只对本次新增的记录做普通释放。未安装时跳过目前的逐 Tick 重试。确认主源码、测试和脚本无其他依赖后，移除牛仔完整包编译依赖，把清单中的前置构建关系改为可选联动测试关系。
3. 上一步只覆盖绑定前已存在的情形。若绑定后还有其他来源追加同一效果，在 SRE 的修饰符写入边界记录来源集合。为旧写入路径保留独立来源，最后一个来源释放时才撤销。按对局、玩家、效果和来源标识去重。角色丢失或局末重复释放应无副作用。
4. 复用已有设计经验。[身份遮蔽](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/api/java/io/wifi/starrailexpress/contract/combat/IdentityRestrictions.java#L14-L29)按来源合并，[药水效果](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/spi/EffectOwnershipBridge.java)按来源认领和释放。可以共享归属原则，修饰符、药水和身份遮蔽各自保留叠加规则与同步方式。

| 测试前提 | 完成锻炼或切换职业后的预期 |
| --- | --- |
| 未装牛仔 | 奶酪可独立构建并启动，肥宅任务和翻滚正常 |
| 仅肥宅授予巨化 | 移除巨化一次，重复清理无副作用 |
| 原有巨化，再获得肥宅 | 保留原有巨化 |
| 肥宅先授予，随后另一个来源授予 | 仅释放肥宅来源。此项需完成来源集合迁移 |
| 同一玩家同一地图连续两局 | 上局延迟释放不能影响新局 |

## 3. Core 统一“这是哪一局”，角色自己说明“该清什么”

[SingleMatchGate.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/match/SingleMatchGate.java#L5-L28) 已有服务器实例、局次、维度和阶段，[MatchEventBridge.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/match/MatchEventBridge.java#L91-L120) 也会在结算回调检查当前局。与此同时，[HabiRoundSession.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/role/HabiRoundSession.java#L31-L58) 为重连另发 UUID，[原版覆盖包](https://github.com/Appletrain/vanilla-override/blob/3cf7ac717a915f3cb5d615d1981986467f0254a1/src/main/java/com/habitrain/vanillaoverride/event/EntityRoundScope.java) 为实体标记生成独立令牌。它们解决不同问题，需要一个能相互核对的局次标识。

- 在 [MatchStateApi](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/match/MatchStateApi.java) 增加只读查询，返回从现有 Gate 派生的 `RoundKey(serverId, roundId, dimension)`。阶段作为单独属性，投票转入战斗不能换键。大厅返回空。角色配置快照 ID 代表配置版本，不能充当局次。
- 保留重连 UUID 和实体令牌的兼容读写，先记录它们与局次的对应关系。延迟回调回到服务端线程后，校验局次、允许的阶段和当前角色。若同局可能换走又换回同一职业，还需核对本次分配序号。跨局持久邮件不按这个规则丢弃。
- 以 Bing 试点。[BingSuikaRole.java](https://github.com/Appletrain/Bing/blob/225f43b079d864e0c0cbcf8373bd767ea18b66d0/src/main/java/com/bjs/rolepack/role/BingSuikaRole.java#L394-L433) 在换角、重置和局末分别清理四份集合。先收敛成一个可重复调用的退出函数，再把命中名单、击杀计数、上次形态迁入玩家级临时状态。用 [RoleStateSpec.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/role/v2/state/RoleStateSpec.java#L247-L260) 声明失去职业和局末清理。还原体型、移除属性属于实际游戏操作，必须显式执行，清空状态槽并不会还原实体。
- 对色欲身份限制，保留[当前纠偏逻辑](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/role/sins/component/LustRestrictionService.java#L162-L206)直到死亡、复活、重连和休息区转移都能可靠通知。先记录常规事件与兜底扫描结果的差异，再考虑降低扫描频率。管理员豁免绑定到本次死亡，复活再死重新判定。不要顺带清除其他来源的惩罚。

## 4. 让普通职业开发少接触原生类

SRE 当前七份 [角色声明](https://github.com/Appletrain/star-rail-express/tree/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/roleApi) 共 437 个类型、1,179 个方法、752 个字段。按行首 `class`、`method`、`field` 声明统计。第四步记录为 435、1,174、748，差异与[最近一次接口提交](https://github.com/Appletrain/star-rail-express/commit/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508)相符。声明数说明升级要维护的范围，不能直接推断各包用了多少，更不能据此推断性能。

**保留两条开发路径。** 常规职业优先用 `RoleDefinition.builder`、`RoleHooks`、`RoleStateSpec`。确实依赖原生继承、物品或特殊战斗流程的职业保留 `fromRole` 和 `:role-api`，在单独的适配包中集中引用。[RoleDefinition.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/role/v2/definition/RoleDefinition.java#L69-L83) 会保留原生实例，[RoleSkillSpec.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/role/v2/skill/RoleSkillSpec.java#L14-L35) 仍引用原生技能定义。直接删除角色接口依赖会破坏现有编译链。

- 以 [萃香](https://github.com/Appletrain/Bing/blob/225f43b079d864e0c0cbcf8373bd767ea18b66d0/src/main/java/com/bjs/rolepack/role/SuikaRoleProvider.java#L43-L72) 为例，现有流程先提交角色，再在 `onCommitted` 注册两项技能。先用测试证明自定义角色工厂能在冻结时装配声明的技能。若当前路径不支持，保留现有注册并先改状态管理。支持后将技能随角色一起提交，核对两项技能的 ID、按键、冷却、目标和 HUD，再删除旧注册。保留原生子类直到形态与碰撞行为可替代，避免双重注册。
- 在 [现有审计脚本](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/scripts/audit_api_consumers.py#L134-L199) 记录各仓原生类型引用差异与消费者名单。现有上游检查集中于 SRE、Core、Lottery，[编译检查](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/scripts/compile-isolation.init.gradle#L18-L25)没有同等覆盖牛仔等内容包。增加工作区各产物的类归属索引，检测跨包实现引用。先报告存量，再阻止未声明的新引用。
- 给一个最简单的新角色建立独立编译样例，保存实际所需原生类型清单。若 v2 公共签名要求的原生类型仍多，先加几个稳定的数据类型和转换函数。样例独立编译成功后再要求其他简单角色跟进。Core 的 [SRE :dev 依赖](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/build.gradle#L91) 也按包统计，优先避免界面、回放等新代码扩大直接引用。

## 5. 平衡规则、NPC、资产分别由谁维护

**先迁一个平衡规则。** [SRE 的预设接口](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/api/java/io/wifi/starrailexpress/contract/match/RoleBalancePreset.java)列举具体职业，[ProductionBalance.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/io/wifi/starrailexpress/game/ProductionBalance.java#L46-L75) 直接决定处决者掉枪和考试费用，[原版覆盖包](https://github.com/Appletrain/vanilla-override/blob/3cf7ac717a915f3cb5d615d1981986467f0254a1/src/main/java/com/habitrain/vanillaoverride/event/VanillaBalance.java#L22-L66) 又提供职业映射和装备行为。调数值或改变特定职业行为时容易需要同时改两仓。

以处决者为试点。SRE 在命中判定完成后提供目标、狂暴状态及原版掉枪结果。原版覆盖包在生产预设下返回沿用、强制掉落或禁止掉落。SRE 只执行一次。第一版保留旧判断，仅比较两个结果，差异清零后切换，新旧逻辑只能有一方生成物品。单独核对[损坏枪械掉落](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/io/wifi/starrailexpress/util/BrokenGunDropUtils.java#L50-L65)，以免只迁移一条路径。经典预设沿用原行为。生产预设缺少必需提供者时，建议开局前明确报错并列出缺少的模组。

**牛仔和 NPC 先在仓内分开。** [当前入口](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/resources/fabric.mod.json#L15-L23) 同时加载牛仔和 NPC AI，[NpcAiMod](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/java/com/kghua/npcai/NpcAiMod.java) 还组织网络处理、管理权限和提醒。按角色玩法、NPC 服务、网络接入三个方向分包，先抽走独立的提醒和管理请求处理。维持原有注册 ID、网络包 ID、存档路径和一个发行包。只有确实需要独立安装或发布时再拆 JAR。

**Lottery 保持单一资产写入方。** [LotteryOperations.java](https://github.com/Appletrain/More-miscellaneous-modifications-for-the-Train/blob/dcf604d23097a9414ee198e8cd2b100bb4566a76/src/api/java/com/habitrain/lottery/api/bridge/LotteryOperations.java#L31-L65) 一个服务同时覆盖箱子、邮件、选角、身份额度和皮肤份数。可先给邮件发送、库存查询、额度扣减分别提供窄接口，现有服务继续转发。保留[牛仔邮件桥](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/java/com/kghua/npcai/mailbridge/LotteryMailSender.java#L15-L21) 的 `sendOnce` 业务键。模拟发信成功后回执丢失，重复投递只能生效一次。暂不迁移存档，也不让角色包自行读写资产文件。

## 6. 发布与验证

[公开工作流](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/.github/workflows/build-all.yml#L65-L110) 先克隆各分支，再记录短 SHA，随后计算成品校验值并生成预发布包。建议把开发同步和正式发布分开。开发模式继续跟随分支。发布候选先固定工作区、各模组完整提交号和共享依赖哈希，构建后补齐 API 与发行 JAR 哈希、预设、客户端和服务端清单。存在私有仓的完整锁定清单留在受控环境。保留已验证的成品用于回退，重新编译仅用于验证。二进制可复现性应单独测试。

[现有批量角色测试](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/verification/closeout/server/java/WorkspaceGameTest.java#L88-L108)已覆盖职业分配、禁用时拒绝、不误扣款和移除。下面的组合测试补充成功施放与跨包副作用。

| 批次 | 改动范围 | 通过条件 |
| --- | --- | --- |
| 01 | 工作区记录基线，奶酪按 ID 查询巨化 | 有、无牛仔均能启动。奶酪不再编译引用牛仔实现。旧有巨化保留 |
| 02 | SRE 按来源记录修饰符，Core 公开局次 | 两种赋予顺序都正确。上局延迟回调、同局旧角色回调均失效 |
| 03 | Bing 状态与技能试点 | 变大、变小成功。重复按键不误扣。换角、重连、连续两局均无残留 |
| 04 | 原版覆盖包接管单条掉枪规则 | 两种预设分别覆盖目标、非目标、狂暴和常态。只生成应有的掉落 |
| 05 | 编译边界与发布检查 | 可列出接口变更的所有消费者，完整组合在受控环境通过。缺仓时只标记为子集验证 |

若服务器近期准备更新，优先完成第 01 批以及既有版本的多人验证。后续每批独立合入并保留回退点。涉及存档或跨局资产的改动另行准备数据备份与恢复测试。

## 附录 · 核对范围

工作区版本为 `7c018c39d1`。下表链接固定到本次读取的提交。生产声明数按各模组主资源清单引用的 Mixin JSON 中 common（mixins）、client、server 数组相加，未按运行环境或插件开关过滤。最后一列根据构建脚本直接声明统计。

| 仓库 | 提交 | Mixin 声明 | 引用 :role-api |
| --- | --- | ---: | --- |
| [star-rail-express](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/resources/fabric.mod.json) | 7245aa5bb4 | 160 | 提供方 |
| [StarRail-Express-Further-modifications](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/resources/fabric.mod.json) | 1977d6b499 | 42 | 使用 :dev |
| [More-miscellaneous-modifications-for-the-Train](https://github.com/Appletrain/More-miscellaneous-modifications-for-the-Train/blob/dcf604d23097a9414ee198e8cd2b100bb4566a76/src/main/resources/fabric.mod.json) | dcf604d230 | 4 | 是 |
| [fengliang](https://github.com/Appletrain/fengliang/blob/b27a4c6b1d454d74a70979162b7c21c1190bc1c4/src/main/resources/fabric.mod.json) | b27a4c6b1d | 4 | 是 |
| [Train-double-kghua](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/resources/fabric.mod.json) | 7425cf1e8b | 3 | 是 |
| [CheeseRolePack](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/src/main/resources/fabric.mod.json) | 0734f5db12 | 1 | 是 |
| [habi-role-port](https://github.com/Appletrain/habi-role-port/blob/b7f67cf70f3e3c4f3459a810ff7d95c426aa670c/src/main/resources/fabric.mod.json) | b7f67cf70f | 1 | 是 |
| [Train-Military-Technology-Invasion-DLC](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/blob/a069f6aa4cd6d70041c4c0d7eea04c0d6114f40a/src/main/resources/fabric.mod.json) | a069f6aa4c | 1 | 是 |
| [habitrain-skins](https://github.com/Appletrain/habitrain-skins/blob/fa600244e4688b54db823e92e1856181b1d651a3/src/main/resources/fabric.mod.json) | fa600244e4 | 1 | 否 |
| [vanilla-override](https://github.com/Appletrain/vanilla-override/blob/3cf7ac717a915f3cb5d615d1981986467f0254a1/src/main/resources/fabric.mod.json) | 3cf7ac717a | 0 | 是 |
| [Paths-Role-Addon](https://github.com/Appletrain/Paths-Role-Addon/blob/a10b4a919ee3c8ef6700fbc6ddae0109cf7e9371/src/main/resources/fabric.mod.json) | a10b4a919e | 0 | 是 |
| [Bing](https://github.com/Appletrain/Bing/blob/225f43b079d864e0c0cbcf8373bd767ea18b66d0/src/main/resources/fabric.mod.json) | 225f43b079 | 0 | 是 |

未直接读取源码的模组为 pifu-mod、xiaoyu、tulpa-addon、wofen、projektred、legion、morpheus。本文未对这些模组作独立通过或失败判断。

