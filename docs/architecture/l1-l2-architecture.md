# Appletrain 的 L1 与 L2 架构评审

2026-12-19 至 2026-12-20 · Star Rail Express 5.1.0 与 HabiTrain Core 2.2.0 · 以两仓未提交工作树为准。L1、L2 的 HEAD 分别为 `1533462`、`edf9407`，仅凭这两个提交无法重建本次快照。

## 1. 结论与决策

**保留两个模组，原生角色写入归 L1，扩展策略归 L2。** L1 可以只带必要的第三方依赖独立运行。L2 为整合服提供扩展、配置和对局编排。两层仍各自拥有具体角色，原有角色 ID、组件身份、注册顺序和配置路径继续使用。

决定一个功能放哪一层时，先问三个问题。

1. 谁拥有最终写入？角色 ID、玩家持有的原生角色、扣款、原生技能消耗和引擎结算由 L1 处理。
2. 谁决定本局如何使用这些能力？托管扩展、配置覆盖、投票和局次隔离由 L2 处理。L1 通过自己定义的接口取得答案，并保留默认值。
3. 去掉具体角色名后还有复用价值吗？如果只剩某个角色的特例，就留在内容提供方。新投稿优先用独立附属包。现有 L1 和 L2 内容先在仓内隔离，迁出另做兼容评估。

第 1 至 6 步已落实到工作树。角色分配和原生关系集合都通过 L1 操作。L2 的公开 API、25 个生产规则源文件和 2 个示例使用隔离的编译路径。Core 实现直接引用的未导出 L1 类型从第 1 步的 146 个降到 110 个，调用关系从 255 对降到 183 对。Core 主程序和集成测试仍需要 `:dev`。第 6 节列出每步交付和回退范围，第 9 节记录验证与限制。

## 2. 依赖图和规模

```text
编译和安装             L2 Core ──依赖──→ L1 SRE ──→ Fabric / MC / 第三方依赖
运行时装配             L2 ──安装──→ L1 定义的 RoundRules、RoleCatalog、任务策略
运行时查询             L1 ──调用接口──→ L2 实现 ──返回策略──→ L1 执行
角色扩展               角色包 ──入口与数据──→ L1 目录
                          └──按需绑定──→ L2 的状态、动作、补丁、客户端服务
```

[工作区清单](../../workspace.manifest.json) 中 L1 没有工作区上游，L2 只依赖 L1。其余 17 个活跃模组里有 16 个直接声明 L1、15 个直接声明 L2。这里只统计构建图，不能据此推断每个下游都在运行时强制安装 Core。

| 观察点 | L1 · star-rail-express | L2 · habitrain-core |
| --- | --- | --- |
| 安装身份 | `starrailexpress`，兼容 `noellesroles`、`stupid_express`、`starrailexpress_coin_api` | `habitrain_core`，兼容 `habitrain_taskapi`，要求 SRE ≥ 5.1.0 及金币 API |
| Java 文件数 | main 2,097，api 49 | main 851，其中 25 个单独编译，api 264 |
| 基础定义与配对表现 | 177 组，12 个命名空间 | 16 组，1 个命名空间 |
| JSON 显式技能与非空商店 | 54 个角色共 76 个技能项，131 个角色共 625 个商品行 | 9 个角色共 10 个技能项，9 个角色共 65 个商品行 |
| Fabric 清单中的 Mixin | 通用 66，客户端 82 | 通用 7，客户端 22 |
| 公开面 | `:api` 放通用契约与 bootstrap，`:role-api` 枚举原生类型和成员 | `:api` 放公开服务，内部装配使用 `api.spi`，不供扩展直接调用 |

统计只覆盖两个模组的 `src/main`、`src/api` 和本地指定制品。角色按基础 `data/<namespace>/sre_roles/<path>.json` 的 replace 项去重。每个 ID 均有同名 assets 文件，两层无重名。合计 193 个 ID 包含基础身份、特殊模式和占位身份。最终可抽数量还受数据包、模式、禁用、人数、权重、替换和互斥过滤。Java 被动、动态商店和可选资源包不计入 JSON 行数。Mixin 计声明项，不能等同于注入点或运行时实际启用数。

### 两个包里分别有什么

| 区域 | 现有职责 | 建议边界 |
| --- | --- | --- |
| L1 `io.wifi.starrailexpress` | 原生游戏模式、角色对象、CCA 世界状态、战斗、技能、任务组件、经济、网络、客户端 | 引擎状态及副作用归这里。以事件、命令和只读视图对外 |
| L1 `org.agmas.harpymodloader` | 派角池、人数与权重、禁用、词条、强制分配 | 最终选择和分配入口留在 L1，向 Core 暴露候选资格及拒绝理由 |
| L1 `org.agmas.noellesroles` 与 `pro.fazeclan.river.stupid_express` | 大量具体角色、物品、状态、词条、技能和监听器 | 视作内置内容包。禁止新增由 Core 直接操作某个角色组件的逻辑 |
| L1 `net.exmo.sre`、ConfigCompact 和兼容入口 | 会议、镜头、战绩、界面、配置同步、Wathe 兼容 | 保留独立运行能力，为特定展示需求开放只读数据 |
| L2 `api`、`internal`、`role` | 能力探测、SPI 装配、注册事务、快照、行为钩子、状态、动作、诊断 | 公开服务与实现隔离，统一由受控入口安装。避免公开签名暴露未导出的 L1 类型 |
| L2 `game/sre` | 模式、局次、任务、复活与休息区、配置同步、回放，以及 16 个具体角色和美德词条 | 分开平台适配和内容提供者。角色特例移到内容侧的监听器 |
| L2 `client`、`scene`、`network`、`config`、`vote` | 启动、背包/档案、场景、投票、配置、回放和同步 | Core 保留服务端权威与独立客户端镜像。只依赖 L1 的展示数据和通用事件 |

L1 的 NoellesRoles 目录有 961 个 main Java 文件，SRE 主目录有 940 个。L2 的 client 有 255 个，scene 有 192 个，game 有 187 个，role 有 89 个。按文件数看，只整理角色注册依然会留下相当大的客户端和场景集成面。

### 构建边界

[Core 构建](../../mods/habitrain-core/build.gradle) 保留关闭传递依赖的 named `:dev` 包。原生模式、命令、重放渲染和既有客户端适配仍需它。[编译隔离配置](../../mods/habitrain-core/gradle/api-sourceset-isolation.gradle) 按 Gradle 组件标识排除完整 SRE，让下列任务只消费 SRE 的 `:api` 与 `:role-api`。其他外部依赖和 Minecraft 的命名不变。接口包只用于编译，游戏运行时装同批主包。

| 编译任务 | Core 源文件数 | 可见的 Core 输出 | 产物 |
| --- | --- | --- | --- |
| `compileApiJava` | 264 | 无 | `:api` 及主包 |
| `compileRoleRulesJava` | 25 | API | 主包内的 47 个类，包括内部类 |
| `compileRoleExampleJava` | 2 | API | 仅样例，验证后不进入主包 |
| `compileJava` | 826 | API 和规则 | 主包，允许完整 SRE |

新规则放在 `com/habitrain/core/role/rules/` 下即自动隔离。现有换角事务、握手判断、快照版本、角色查询、能力判断及部分具体角色逻辑沿用原路径，按配置列入同一源集。归档任务验证每个规则类在主包中恰好出现一次。集成服和测试仍从同一代码来源装载 Core。

L1 主包没有反向引用 `com.habitrain.core`。Core 的 29 个生产 Mixin 中有 27 个 Minecraft 目标和 2 个语音目标。当前的主要耦合来自普通 Java 调用和宿主装配。Java 的 `public` 修饰符或包名中的 `api` 都不能证明类型和成员已进入[原生导出声明](../../mods/star-rail-express/src/roleApi/README.md)。

## 3. 角色如何进入一局

### 3.1 角色从哪里来

| 所属 | 资源命名空间或角色 | 数量 |
| --- | --- | --- |
| L1 | `noellesroles` | 133 |
| L1 | `th_redhouse` 8、`th_misc` 7、`th_mount` 3、`th_lost_forest` 2、`th_magic_forest` 1 | 21 |
| L1 | `bouns` 7、`meetingrole` 3、`wifi` 2、`xiao_hei_hand` 1 | 13 |
| L1 | `starrailexpress` 5、`stupid_express` 5 | 10 |
| L2 | `crime_scapegoat`、`flower_girl`、`mike`、`snake_fruit`、`idiot`、`doll_tailor`、`swift_wind`、`mime_killer`、`drone_operator` | 9 |
| L2 | `sin_pride`、`sin_envy`、`sin_wrath`、`sin_greed`、`sin_gluttony`、`sin_lust`、`sin_sloth` | 7 |

旧迁移方案中的 142 是当时的范围。当前 [BuiltinRoleBootstrap](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/registry/BuiltinRoleBootstrap.java#L44) 有 177 处 `context.bindBehavior` 调用，[CoreRoleExtensionProvider](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/CoreRoleExtensionProvider.java#L52) 有 16 处 `registrar.bind`。这两组计数与基础定义数分别相符。调用次数相符无法证明运行时每个绑定都成功，仍需用目录诊断按 ID 核对。

### 3.2 注册、覆盖、选角

1. **发现与预检。** [RoleHostOrder](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/registry/RoleHostOrder.java) 从声明 `sre:role_bootstrap` 的提供方读取 `sre:role_host`。先处理内置与唯一宿主，再按原顺序处理其他提供方及宿主声明的 `load_last`。无宿主时保留独立运行路径。L1 在构造提供方前保护三组原生缓存，用暂存的编解码器验证资源，拒绝重复 ID 和缺少定义的扩展。
2. **安装服务。** 无 Core 时 [SRE](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/SRE.java#L104) 直接调用 `RolePacks.bootstrapExtensions(null)`。装 Core 时，[HabiTrainCore](../../mods/habitrain-core/src/main/java/com/habitrain/core/HabiTrainCore.java#L83) 安装目录和对局规则，再由 [RoleExtensionServiceImpl](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/RoleExtensionServiceImpl.java#L24) 传入 Host。每个提供方取得一个 Session，按需使用 `RoleBindings` 绑定状态、动作、钩子和覆盖。需要 Core 的提供方应声明依赖。[RoleDiscovery](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/registry/RoleDiscovery.java) 把预检、发布和发布后的通知分开。Core 只撤销自己的绑定。原生注册表发生部分写入时隔离失败项，不对冻结的表强行反注册。
3. **加载原始目录。** [RoleDataPackReloadListener](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/registry/RoleDataPackReloadListener.java#L69) 支持 replace、merge、disabled。spawn 按字段合并，组件按 ID 整项替换，null 移除组件。角色数据经 Codec 校验，存在无 Java 绑定时使用普通角色的路径。[TMMRoles.ROLES](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/TMMRoles.java#L15) 是指向 RolePacks 当前目录的只读视图，缓存该 Map 不能冻结一局。
4. **生成有效目录。** [RoleSnapshotCompiler](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/snapshot/RoleSnapshotCompiler.java#L63) 固定一次 `RolePackView`，从同一版读取默认值和别名，过滤禁用和被替换的角色，解析别名和替换，叠加 MODIFY。REPLACE 可以保留原 ID，也可发布新 ID 并保留别名。查询时区分原始 ID、当前有效角色和玩家仍持有的对象。使用 `RoleCatalogApi` 和 `RoleCatalogConsumer`，仅诊断原始定义时直接读 L1 目录。
5. **派角与执行。** L1 的 [RoleSelectionRules](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/RoleSelectionRules.java#L20) 同时读取数据包上限和本局抽出的上限。Core 在角色确认后处理七宗罪互斥和保护。原生 G 技能走 L1 的 SkillExecutionService，Core Action 另有握手、序号、目标、限流和冷却。两个入口可以共享目标判定，每次实际动作只应有一个消费方。
6. **装配客户端。** [RoleClientAssets](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/client/RoleClientAssets.java#L35) 负责发现 `sre:role_client_bootstrap`、暂存 HUD 和控制器。[RoleClientExtensionRegistry](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/client/RoleClientExtensionRegistry.java#L66) 提供 Session 与绑定。客户端仅做预览，服务端仍须校验目标、角色和技能。复用 Fabric 客户端初始化方法的角色提供方实现 `RoleClientBootstrap.Initializer`，仅挂在 `sre:role_client_bootstrap` 下。成功返回且绑定提交之后才记为已加载。普通客户端入口与角色入口重复执行同一适配器会使工作区检查失败。

### 3.3 哪份数据最终生效

| 字段 | 生效规则 | 边界 |
| --- | --- | --- |
| 角色 ID 与别名 | L1 解析数据包，Core 再叠加启用、替换和别名。隐藏的目标不进入有效目录 | ID 相同的替代对象保持自己的定义。L1 只给数据包拥有的原对象应用默认值 |
| 阵营 | 先取 Java 基线或 MODIFY 的六项标记。数据包阵营相同时保留细分标记，阵营变化时由 `RolePackDefaults.resolve` 统一计算 | 不覆盖其他队伍、胜利和回调规则 |
| 最大数量与最低人数 | 原对象用包内 `maxCount` 和 `minPlayers`。省略最低人数时保留原生非正数的无限制语义 | 开启概率、最大人数及额外抽选条件继续由原路径判断 |
| 初始金币与商店 | 初始金币由 L1 应用数据包值。动态商品、回调和变换来自 Java，L1 按包投影，服务端执行购买 | 保留价格、奖励和旧账本归类。相同物品类型重复使用时仍应检查回调匹配次序 |
| 技能 | Java 绑定逻辑与目标，数据包提供槽位、冷却、充能和 HUD，Core 保留显式 MODIFY 操作 | 移除最后一项覆盖时回到原始基线。撤销失败变更时同时恢复技能表 |
| 原生关系 | `RoleRelations.capture` 提供独立只读集合。L2 解析键和方向，L1 负责移除、反向链接与原地恢复 | 临时数据包冲突只参与运行时判定，不写进原生关系基线 |
| 玩家角色 | L1 维护原生映射、分配代次、可见性失效和发布。Core 编排校验、组件、钩子与历史 | 旧 `getRoles()` 返回副本，`roleView()` 是实时只读视图 |
| 状态存储 | L1 使用 RoleData、稀疏槽和既有 CCA，Core 提供受管状态与持久化 | 每项状态只保留一份权威值，保留现有组件 ID 和存档键 |

**以卖花女为例。** [Core 提供者](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/CoreRoleExtensionProvider.java#L83) 声明赠花回调、30 秒冷却、花束和专属商店。[数据文件](../../mods/habitrain-core/src/main/resources/data/habitrain_core/sre_roles/flower_girl.json) 另写 600 tick、两行价格 200 和 150。[HabiRoleShops](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/role/HabiRoleShops.java#L111) 构造带逻辑的商品，[RoleSkills](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/registry/RoleSkills.java#L29) 用 JSON 参数重建技能，[RoleShops](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/registry/RoleShops.java#L14) 按物品类型取第一个尚未匹配的回调。[FlowerGifts](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/rules/FlowerGifts.java) 管理静止计时、每位赠花者的护盾下限与高亮。使用服务端测试玩家核对了连续购买、静止 5 秒奖励 50、重复领取与分开撤销。若两种商品复用同一种原版物品并发生重排，匹配可能失去语义。缺匹配会构造普通商品。商品键迁移及同物品、不同 NBT 的重排仍需单独设计。

### 3.4 重载、换角与结算

- **重载。** [RolePacks](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/registry/RolePacks.java) 在提交线程提供候选目录。[RoleSnapshotManager](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/snapshot/RoleSnapshotManager.java) 协调大厅、对局、结算、待激活四个槽。开局冻结清单，局内与结算保留旧版，大厅按最新数据和配置重新编译。应用失败时恢复原生字段、关系、技能和覆盖状态，保留上次成功目录及待重试项。
- **同步。** 加入或版本切换时，L1 原生目录包和 Core 快照放进同一原版网络包束。保持已有负载编码。对端仍逐项检查提供方、定义摘要和快照版本。断线只清客户端会话，重连读取服务端当前目录。
- **换角。** 原生与托管入口共享否决规则。L2 先预检，L1 在 [SRERoleWorldComponent](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/cca/SRERoleWorldComponent.java) 中暂存变更并返回一次性 `RoleAssignment`。L2 在提交前完成需要回滚的初始化，成功后由 L1 发布统计与事件。失败只撤销当前玩家的本次写入。过期令牌不能覆盖后来的换角，拒绝不扣费。
- **结算的顺序是契约。** [GameUtils.finalizeGame](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/game/GameUtils.java#L968) 控制原生收尾。Core 用 [MatchLifecycleHooks](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/match/MatchLifecycleHooks.java#L30) 调整色欲结算次序，在 AFTER_WIN_STATS 补判后通知 MatchEventBridge。保留 RoleMethodDispatcher.onEndGame 早于 MatchRecordService.recordFinishedMatch。结束时保留结算快照，清理后下一 tick 才允许切到下一局。

## 4. 角色以外的分工

| 业务链 | L1 做什么 | L2 做什么 | 修改时保留的条件 |
| --- | --- | --- | --- |
| 模式与开局 | 原生 GameMode、地图、玩家确认、派角与 GameUtils | GameModeRegistry 映射经典谋杀和 6 个桥接模式，SREModeStartAdapter 请求原生启动，SingleMatchGate 管预约与释放 | 投票、管理命令和原生开局竞争时只认领一次。失败回滚不能释放新局 |
| 任务 | SREPlayerTaskComponent 保存原生实例并执行任务 | [CoreTaskGeneration](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/task/CoreTaskGeneration.java#L29) 归并原生和 DLC 权重，TaskRegistry 管扩展，SreTaskMirrors 提供配置映射 | 原生镜像保留 `poolEligible(false)`，只抽一次，成功奖励一次 |
| 战斗、词条、复活 | 权威伤害和复活入口、倒地和角色可见性、词条状态 | [CoreRoundRules](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/CoreRoundRules.java#L22) 提供局次、隐私、停电与武器策略，休息区、色欲、暴怒等订阅规则 | 复活、重连和跨维度旁观不得绕过服务端过滤。一次分配的撤销不能影响另一次分配 |
| 经济 | ShopContent、价格投影、余额变更与购买执行 | [RoleCommerceHooks](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/role/RoleCommerceHooks.java#L26) 参与价格、购买限制和行为通知 | 保留折扣顺序、拒绝原因和实际到账数。拒绝、重放、失败不能重复扣款 |
| 战绩和回放 | 原生角色时间线、结算事件、MatchRecordService | 结算对象、MVP、轨迹与声音录制、归档、客户端播放和导出 | 原生战绩与回放媒体可分别失败。录制失败不能中断引擎清局 |
| 地图与场景 | 原生地图与实体运行、基础界面事件 | 模式地图投票、维修排除、移动场景实例、资源缓存和渲染 | 场景实例、对局令牌和网络连接各自有生命周期，不能用一个全局布尔值代替 |
| 网络和客户端 | 原生状态包、角色目录、原生 HUD 与视角 | 扩展清单、成员状态、动作确认、档案、背包、标题、回放与动效 | 服务端验证 C2S，客户端旧连接回调丢弃。单机客户端断开不得清理同 JVM 服务端权威对象 |

这里有两类合理的重复。原生任务镜像是配置索引，单独删除会失去配置能力。原生目录和有效快照分别回答“存在什么”和“这一局允许什么”，合并成全局可变 Map 会丢失结算和回滚隔离。

## 5. 测量与问题排序

### 5.1 编译后实际依赖

下表按两个 `build/libs` 主包的常量池逐类统计，API 身份取自同目录的三个重映射接口包。调用方按最外层类合并，目标保留嵌套类。每一列的两个数字分别是目标类型数和调用方数，各行列存在交集。

| Core 来源 | SRE 通用 API | SRE 原生角色 API | 两个接口包均未收录 | 涉及 L1 的 Core 调用方并集 |
| --- | --- | --- | --- | --- |
| Core 接口包 | 8 / 5 | 17 / 33 | **0 / 0** | 37 |
| Core 实现 | 122 / 44 | 189 / 217 | **110 / 83** | 241 |

第 1 步后还有 255 对“调用方 → 未导出类型”，现在是 183 对，减少 72 对。剩余 83 个调用方包括客户端 46、游戏 20、角色 10、场景 4，另有任务、投票和总入口各 1。110 个目标中有 30 个属于 NoellesRoles。按关联目标数排序，HabiTrainCoreClient 有 10 个，SREIntegration、CorePresentation、RoleScreen 各 7 个。下一批适合从客户端入口和地图适配入手。公开接口不再依赖未导出类型，但仅靠类型统计不能发现成员缺失，因此三条隔离编译任务也必须通过。

“未导出”表示目标类型未被 SRE 的两个编译接口包包含。Core 目前被允许依赖 `:dev`，这些引用并不都违反现有工作区规定。类型在接口包内也不保证其全部成员已公开。统计不覆盖反射拼接、调用次数、运行时分支或耗时。

### 5.2 P0 级可复现问题

**公开签名缺口已修复。** [RolePatch.SpecialMapPatch.map()](../../mods/habitrain-core/src/api/java/com/habitrain/core/api/role/v3/definition/RolePatch.java#L65) 的返回类型是 [SRERole.SpecialMapRoleMap](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/SRERole.java#L367)。旧的 SRE `:role-api` 导出了外部类型及 MoodType，缺少这个枚举。Core 的 CompiledModifyOverlay、EffectiveRoleProfile、RoleQuery、RoleCompatibilityProfile 和 RolePatch 均引用它。以下最小消费代码用 JDK 21、`-proc:none` 和修复前三个接口包编译，能复现 `cannot access SpecialMapRoleMap`。

```java
import com.habitrain.core.api.role.v3.definition.RolePatch;
class ApiProbe {
    Object read(RolePatch.SpecialMapPatch patch) {
        return patch.map();
    }
}
```

[L1 原生声明](../../mods/star-rail-express/src/roleApi/roles.api#L377) 现已包含枚举、内外两端的 InnerClasses 关系、12 个常量、`values()` 和 `valueOf(String)`。[Core 编译样例](../../mods/habitrain-core/src/roleExample/java/example/MinimalRoleMapProbe.java) 覆盖构造补丁、读取枚举和访问常量。保留现有 Java 签名，下游无需引用完整开发包。

**同版本混包。** 评审时观察到旧 Core 主包 `8e02994541f8` 仍调用 `RoleClientAssets.context(Object)`，而 SRE 主包 `6dedc6cf8740` 已移除该方法。用 javap 检查了调用点和目标方法。迁移过程还曾出现 Core 源码与接口包有 129 个顶层类按新旧包名错位。新 Core 构建 `31e361220a3b` 已使用 Session，两个宿主的静态签名检查通过。该结论只适用于指定组合。发布时以当前 `--dist` 与下游联编结果为准。

**版本识别。** 本次最新源码中 [CoreApi](../../mods/habitrain-core/src/api/java/com/habitrain/core/api/CoreApi.java#L78) 与 [Fabric 清单](../../mods/habitrain-core/src/main/resources/fabric.mod.json#L30) 对应公开 API 2.5、角色 API 3.0。受管类位于 `api.role.v3`，能力键已有 `role.v3` 和 `role.v3.override`。历史资料曾同时出现 2.0、旧入口、三槽快照和四份 Mixin 清单。当前应按 v3 入口、四个快照槽、三份 Mixin 清单核对。Java 包名迁移会改变二进制类名。同一个 Core 2.2.0 或角色版本 3.0 字符串不能保证新旧包兼容。[v3 接入说明](../../mods/habitrain-core/docs/role-registry-v3.md) 明确旧包无转发类，引用旧类型的附属模组需重编并双端同批更新。原配置文件 `config/habitrain_role_v2.json` 保留，不能用配置文件名判断 API 版本。

### 5.3 已关闭的写入和事务风险

| 原问题 | 当前代码边界 | 回归证据 |
| --- | --- | --- |
| Core 直接移除原生角色，旧路径会落下统计或可见性缓存 | [RoleChangeServiceImpl](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/change/RoleChangeServiceImpl.java) 使用 L1 提供的暂存、撤销和发布操作 | 原生与托管否决、移除、同 ID 重派、延迟回滚、事件及统计只执行一次 |
| 提供方失败后两层各自修复同一组缓存 | [ProviderRegistrationTransaction](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/ProviderRegistrationTransaction.java) 处理 Core 声明，L1 处理原生缓存与已写入项隔离 | 缺少 JSON、重复 ID、状态注册异常、原生回调中途失败、提交后的异常和后续提供方 |
| 配置叠加后又被原生默认值覆盖，重连时两个目录跨版本 | [RoleRuntimeOverlayApplier](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/RoleRuntimeOverlayApplier.java) 按已编译字段激活，L1 与 Core 联合提交，失败还原 | 同局改包和配置、结算延迟激活、首个 setter 异常、重试、恢复、双客户端重连 |
| 要求客户端扩展的角色包只声明了 Fabric 普通客户端入口 | 7 个提供方使用 L1 的 `RoleClientBootstrap.Initializer` 接入既有初始化方法 | 各自的发布包检查、两档三进程握手、缺失提供方负例。方法体逐字节不变 |
| 相同版本的客户端和服务器仍报告角色定义不一致 | [RoleManifestDefinitionCollector](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/config/RoleManifestDefinitionCollector.java) 对技能公告使用稳定模式名，对状态重置条件按名称排序 | 三端逐行比较声明。不同公告模式、缺失提供方和不同定义摘要仍会被拒绝 |
| 开发端与正式端将同一状态类型写成两种类名 | L2 通过 Fabric 映射统一 Minecraft 类名，沿用发行端的 `intermediary` 名称。保留数组维数和类型差异 | `moon_duel_view` 的 `CompoundTag` 在两端写作 `net.minecraft.class_2487`。对照修复前的完整发行声明 |
| 同名地图等长改写，修改时间相同，L2 复用过期扫描结果 | [MapContentVersion](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/game/MapContentVersion.java) 在核对版本时流式读取 JSON。原有 v2 内容摘要、编辑代次和扫描缓存格式保持不变 | L1 固定修改时间后改写再还原，L2 必须拒绝旧磁盘记录并重新扫描。地图内容不变时仍能复用空结果和非空结果 |

### 5.4 内容与表现隔离

- 卖花女保留原组件与存档键。死灵转化只在原技能调用点申请复活额度，L1 检查原生角色与实际参局资格。
- 无人机的投掷种类、原生实体创建和物品行为由 [RoleItemActions](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/role/RoleItemActions.java) 承担。Core 保留投放、耗电和触发规则。
- 七宗罪保留强制派角优先、UUID 决胜、仅一个席位、自然色欲 24 人和自然嫉妒至少两名具备杀手能力的条件。回合内保护与互斥仍由 Core 判断。
- 背包中 15 类原生控件由 L1 提取展示数据，Core 负责布局。点击和判定留在原按钮。停电效果通过 `BlackoutPresentation` 委托，会议屏幕由 `RoleClient` 判断。L1 不再按 Core 的模组 ID 识别宿主。仍有两个已登记的源码标记，分别用于可选 Mixin 兼容判断和地图名称显示。
- [CoreRoleExtensionProvider](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/CoreRoleExtensionProvider.java#L249) 对 11 个带组件的角色关闭上游自动初始化，保留手动钩子。禁止在搬迁时同时开启两套初始化。现有 Core 组件和持久化 ID 沿用，逐个核对回合清理及重连恢复。

## 6. 分步交付与回退

本轮保持模组版本、角色 ID、既有存档键、玩法阈值与网络负载格式。新旧主包共用相同版本坐标。新入口、宿主装配和声明摘要要求服务端与客户端使用同一批构建。上线或回退前先结束对局并备份配置。

| 步骤 | 已实施变更 | Core 未导出目标类型 / 调用关系 | 回退边界 |
| --- | --- | --- | --- |
| 0 · 评审 | 源码和字节码检查、失败样例、审查基线 | 147 / 264，另有 1 个 API 缺口 | 仅检查工具 |
| 1 · 接口 | 地图枚举、最小编译样例及 v3 文档 | 146 / 255，API 缺口清零 | L1 声明、Core 样例及对应接口包 |
| 2 · 写入 | 暂存令牌、角色映射和可见性失效归 L1 | 145 / 253 | 先换回 L2 调用方，再撤 L1 接口 |
| 3 · 注册 | L1 保护原生缓存，L2 只撤销自身声明 | 144 / 252 | 重启同批主包，避免运行时强行反注册 |
| 4 · 目录 | 联合提交、失败恢复、同批快照同步 | 144 / 252 | 双端一起回退，保留原配置和包文件 |
| 5 · 角色与表现 | 四组角色、背包与停电、7 个客户端入口、稳定声明摘要 | 112 / 204 | 7 个入口与 L1 适配器、Core 握手按同批回退 |
| 6 · 编译隔离 | 独立生产规则源集、补成员、只读目录和关系、编译输入审计 | 110 / 183 | 构建配置、声明、使用方和校验成组回退，刷新本地 Maven 与 Loom 缓存 |

计数按最外层调用方与 L1 类型去重。第 0 步列只统计实现层，公开接口缺口另列。第 2 至 6 步是本地工作树中的阶段记录，未生成独立 Git 提交。

### 回归场景

| 组合 | 核心断言 |
| --- | --- |
| 仅 L1 加必要外部依赖 | 服务端和客户端各发现一次提供方，原生开局、商店、换角、停局正常，缺 Core 时走默认规则 |
| L1 加 Core | 标准局、强制派角、替换、同 ID 重派、直接移除、回滚、色欲补判、任务、主题商店和复活分别检查执行次数 |
| 数据包重载 | 大厅、局内、结算各做 replace、merge、disabled、坏 JSON 和同时改配置。用 `/sre role inspect habitrain_core:flower_girl` 查看来源，用 `/sre role list --status INVALID` 核对失败条目 |
| 单机集成服与双客户端 | HUD、商店报价、权限过滤、重连、换维度、结算到下一局。客户端断开不清服务端状态。专服启动不能触发客户端类型加载 |
| 完整整合与回退 | 下游按清单拓扑重编，检查原生和 Core 接口包、任务、模式投票、回放、档案。先结束对局，再切同一批主包，保存各包摘要和对应配置备份 |

按层级依次执行两层单测、独立 L1、双模组、全量整合和双客户端测试。公共签名变化时先在 L1、再在 L2 执行 `./gradlew build publishToMavenLocal --no-daemon`，Windows 使用 `.\gradlew.bat`。全量发包前从工作区根目录执行 `./build-all.sh` 或 `.\build-all.ps1`，使用新制品重新验证依赖与运行时。

## 7. 日常使用与本次验收

在工作区根目录运行。源码模式使用 Python 3.9+ 和工作区已有脚本。二进制模式需 JDK 21 的 javap、两个主包和三个重映射接口包。严格模式还会用 javac 在临时目录编译样例并自动清理。Windows 可将 python3 换为 py -3。所有模式均不重建模组、不发布、不改基线。

```bash
python3 -B scripts/check_l1_l2.py
python3 -B scripts/check_l1_l2.py --built
python3 -B scripts/check_l1_l2.py --dist
python3 -B scripts/check_l1_l2.py --dist --strict-api
python3 -B scripts/check_l1_l2.py --dist --json
python3 -B -m unittest discover -s scripts -p 'test_check_l1_l2.py'
```

- **源码模式** 检查清单依赖方向、版本、入口、角色资源配对、跨层 Mixin、反向引用、直接集合写入和类名字符串。词法分析不能完全识别别名或动态反射。
- **构建模式** `--built` 使用两个子仓的主包和三份接口包。`--dist` 还核对工作区主包与子仓产物摘要。字节码检查会拒绝从 Core 直接访问原生关系字段，包括通过局部别名使用集合。
- **判断标准** 普通模式对新增越界关系、输入缺失或不一致返回非零。已知 API 缺口仍打印 API GAP。`--strict-api` 对已有的 Core 接口包到未导出 L1 类型的引用也返回非零，默认检查 dist。包内私有实现也会进入常量池，命中后须定位实际公开签名。JSON 中 `modules` 含角色清单，`binary.references` 可按目标查调用方，`observed` 可同 [审核基线](../../scripts/l1_l2_baseline.json) 比较。
- **更新基线** 只删除已修复关系。新增条目必须逐项说明原因、替代方案和退出条件，不能把新输出整份覆盖旧文件。迁移类名先确认调用职责没变。[完整工作区校验](../../scripts/verify_workspace.py) 在生成发布摘要前已调用 `--dist --strict-api`。它要求两仓源码、样例与工作区脚本同批更新。

### 第 0 步的历史对照

| 检查 | 结果 |
| --- | --- |
| 基础源码、现存 build/libs、dist 普通模式 | 通过。以当前审核清单为基准，已知类型缺口单列 |
| 严格接口检查 | 未通过。1 个未导出的枚举影响 Core 接口包 5 个最外层类。v3 最小 Java 探针可复现 |
| Python 测试 | 新增 8 项及已有接口审计 11 项、工作区制品检查 10 项均通过 |
| 运行时 | 本轮未重构玩法，未自行执行 Gradle 联编、游戏启动或真人联机。运行时风险列为待验证项 |

本次对账组合为 SRE `6dedc6cf8740d0ffad8dabebba9cd09bc23865337ee4dc3aa1ca356c85de34f8` 和 Core `31e361220a3b48980b9a7aad0be668854b73afbccefe49d21c8037cce8f99d49`。分析期间有其他工作同步更新源码和制品。重建后应重新执行检查，不能沿用旧摘要作发布依据。

## 8. 第 1 步验收记录（历史）

**通过本地验收（`local-pass`）。** 适用组合为 SRE `6dedc6cf8740` 和包含同期注册修正的 Core `b27d8f998845`。旧 Core `31e361220a3b` 在整合服启动时暴露的注册问题见下文。不要仅凭模组版本号混用这两批制品。
以下制品摘要和测试数量只对应第 1 步。第 2 至 6 步改变了两个主包，当前交付与复跑方法见第 9 节。

### 编译缺口与兼容范围

同一份 [MinimalRoleMapProbe.java](../../mods/habitrain-core/src/roleExample/java/example/MinimalRoleMapProbe.java) 只使用 SRE `:api`、SRE `:role-api` 和 Core `:api`。旧包编译报找不到 `SpecialMapRoleMap`，新包通过。检查使用 JDK 21、禁用注解处理、指定空源码目录，防止其他源码或开发包补齐缺失类型。Core 的 [verifyRoleExample](../../mods/habitrain-core/gradle/api-sourceset-isolation.gradle) 另行检查 Loom 重映射后的消费路径，并阻止样例进入主包或接口包。

| 对照项 | 修复前 | 修复后 |
| --- | --- | --- |
| SRE 通用接口 / Core 通用接口 | 214 / 428 个类型 | 214 / 428 个类型，两个接口包字节均相同 |
| SRE 角色接口 | 440 个类型，SHA-256 前缀 `934a3df38fdd` | 441 个类型，前缀 `4b9b8d79ccdb`。增加嵌套枚举，更新外层类型的内部类声明，原有成员描述符不变 |
| Core 接口包引用未导出类型 | 1 个目标，5 个调用方 | 0 个目标，0 个调用方，审核豁免已清空 |
| 游戏安装包 | SRE `6dedc6cf8740`，Core `31e361220a3b` | 固定两仓源码，只切换角色接口包，两个主包均逐字节相同 |

### 并行迁移与运行时

第一轮整合服使用 Core `31e361220a3b`。在 PRODUCTION_V5 启动时，`vanilla_override:creeper_primed` 和 `vanilla_override:delayer_mark` 两个处理器未注册，角色目录出现两条 INVALID。独立 SRE 的 87 项游戏测试通过。只更新编译接口无法修复该启动问题，运行时也不应安装接口包。

工作区同期更新了 [ProviderRegistrationTransaction](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/ProviderRegistrationTransaction.java#L247)、[RoleExtensionRegistry](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/RoleExtensionRegistry.java#L470) 和 [RoleExtensionServiceImpl](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/RoleExtensionServiceImpl.java#L24)。这批独立变更让替换角色在数据校验前绑定行为，并复用绑定的对象。用同一份更新后的 Core 源码分别配旧、新角色接口，生成的主包均为 `b27d8f998845a6c8f2525bbcaefba7e8e5a0bf9a773b058660b37d7deb3990d2`。其通用接口包也与上一批相同。应以整组制品摘要区分这两次验证。

### 联编、制品与测试

- **构建范围**　JDK 21，使用各仓 Wrapper、`--no-daemon`、离线依赖和隔离 Maven 本地仓库。按清单完成 L1、L2、3 个 L3、14 个 L4 模组构建。更新后的 Core 公开包和原包相同，下游编译使用相同的接口字节。19 份编译输入清单、19 个正式包及 181 项 Mixin 声明通过工作区检查。未发现旧角色入口或下游对上游实现包的编译依赖。
- **测试覆盖**　53 项工作区脚本测试通过。各模组最终 XML 合计 3,609 项，其中 3,607 项通过、2 项跳过、0 项失败或错误。14 个角色扩展模块均通过地图能力过滤测试。已用与项目校验值相同的本地 FFmpeg 补测回放导出。两项跳过分别为场景资产重编码和增量压缩基准，需通过 `HABITRAIN_SCENE_SAMPLES` 提供真实 `.hscene` 文件。合计未重复计算重跑结果，也未加入无 XML 的自检。
- **区分并行改动**　同源码分别用旧、新接口生成主包，Core、bing、cheese-role-pack、morpheus、paths-role、vanilla-override、xiaoyu 共 7 个主包逐字节相同。其余 12 个主包与修复前留存的正式包逐字节相同。对照构建使用 `remapJar`，正式验收使用包含测试的 `build`。
- **核对运行输入**　工作区 `dist` 的 19 个摘要与离线验收目录中的正式包全部一致。独立重建的 paths-role 和 vanilla-override 各有一个匿名类与现存包的构造参数调试名称不同。通过 `javap` 比较指令与描述符，再以 ASM 跳过调试信息比较整包，两处均一致。未覆盖工作区现有的发布包。

### 本地游戏验收

| 组合 | 通过的断言 |
| --- | --- |
| 正式包专服 | Fabric Knot 实际转换 60 个服务端目标。Core 核实 57 个原生钩子和 7 个处理器。游戏验收前后 19 份正式包摘要一致。 |
| 独立 SRE 与可选组合 | 87 项生命周期 GameTest 全部通过。SRE、Core、Cheese 组合在两种配置下各通过 1 项测试。 |
| 19 模组开发环境专服 | PRODUCTION_V5 目录有 260 个角色，274 次限制检查。CLASSIC 目录有 258 个角色，272 次限制检查。前者仅多 `vanilla_override:creeper` 和 `vanilla_override:delayer`，均可选。两组均验证局内与结算隔离、坏数据及恢复、换角、任务、投票、复活与 NPC 本地重连。 |
| 图形客户端 | 5 次本地联机和 5 次切回单机，5 次均匹配 260 个角色及同一专服目录摘要 `754e8d586fec`。完成 6 份独立回放，13 类账目各校验 6 次，HUD 和标签检查通过。 |

游戏场景通过 [closeout](../../verification/closeout/run.py) 自动执行。生产映射检查使用正式包，行为场景由 Loom 加载开发包。联机使用本地回环，未覆盖外网多人实测。测试设备无可用麦克风，未验证真实语音采集。目录数量不代表同一对局所有角色都可抽取。

### 复跑与回退

1. 在工作区根目录执行 `./build-all.sh` 或 `.\build-all.ps1`。联编从 L1 开始，依次发布上游并刷新下游 Loom 映射。全量校验会检查 19 个模组的编译输入、发布包和接口依赖。
2. 单独定位签名问题可用 `python3 -B scripts/check_l1_l2.py --dist --strict-api --json`，检查 `binary.map_probe`、`observed["api/impl"]` 与 `errors`。仅靠版本号无法发现同坐标的旧接口缓存。
3. 在可启动图形客户端、具备离线依赖与游戏资源的环境执行 `python3 -B verification/closeout/run.py`。查阅 `build/closeout/acceptance.json` 与 `build/verification/SHA256SUMS`。使用 `--headless` 会跳过客户端验收。
4. 仅编译侧回退时，L1 声明、L2 样例、工作区检查和基线需成组恢复并重新发布到本地 Maven。旧接口包无法编译公开地图补丁，优先向前修复。若要回退独立的注册变更，需要另行验证角色目录，避免重新引入上述 INVALID。

## 9. 第 2 至 6 步验收记录

### 构建、隔离和游戏逻辑

以第 1 步后的本地工作树和留存包为对照。使用 Java 21、各仓 Wrapper 和 `--no-daemon` 按依赖顺序构建并发布上游到本地 Maven。19 个主包通过校验，19 份编译输入记录完整，没有旧接口包。工作区 58 项脚本测试通过。严格模式核对 181 条生产 Mixin 声明，生产映射下用 Knot 转换 60 个服务器目标，匹配 57 个原生注入点和 7 个处理器。

| 验证项 | 结果 |
| --- | --- |
| L1 `:api` 和 `:role-api`、Core `:api` | 226、447、428 个类型。地图枚举样例通过。公开层没有依赖未导出类型 |
| [编译隔离探针](../../verification/closeout/core/isolation.init.gradle) | 在 API、生产规则和样例三条实际编译路径上，3 个公开查询编译通过。跨入 L1 实现、Core 实现、原始目录、恢复原生关系、直接清空关系的 15 次尝试均被拒绝 |
| Gradle 常规和专项测试 | 19 仓联编时 3,634 项，3,632 项通过，2 项跳过。两层最终复验增加 2 个用例。按模块保留最新 XML 后合计 3,636 项，3,634 项通过，2 项跳过，失败和错误为 0。含未变更任务的缓存结果 |
| 独立 L1 | 88 项服务端 GameTest 通过。单独的图形客户端完成两次进入世界、暂停、恢复、结束和返回标题页 |
| [两层事务](../../verification/closeout/core/java/RoleCommitGameTest.java) | 两档均验证原生与托管否决、首次派角、换角、同 ID 重派和移除。提交前故障撤销角色与托管状态，旧查验授权保持失效。成功按选项仅记录一次统计、通知和历史 |
| 注册和重载 | 重复 ID、缺失定义、托管状态失败、原生注册部分写入及发布后异常均未阻断后续提供方。数据包与配置共同变更时，局内与结算仍读取原目录。大厅激活失败可恢复、重试和重连 |
| [内容回归](../../verification/closeout/core/java/RoleContentProbe.java) | 两档均检查卖花女商店、赠花与技能，死灵复活和入池，七宗罪互斥与无人机投放规则 |

注册后的通知或不可逆换角事件发生异常时，记录故障并保留已提交结果。原生注册表已写入的失败项会被隔离。外部提供方自行产生的副作用无法由框架统一撤销。

### 七个扩展逐仓核对

每仓只更换原客户端类的接口与导入，并把同一个类从 `client` 移到 `sre:role_client_bootstrap`。原方法体、角色定义、`requiresClient()` 和游戏规则保留。每仓独立构建，再参加全量联编。逐一检查入口唯一、类实现适配器、资源配对、仓内与 `dist` 主包相同。下表用 Fabric ID 对照运行时提供方，测试数包含每仓 3 项角色边界测试。

| 仓库 | Fabric ID | 客户端类 | 角色数 | 通过的用例 | 主包 SHA-256 前缀 |
| --- | --- | --- | --- | --- | --- |
| legion | legion | LegionClient | 2 | 3 | `4257a08ffb73` |
| bing | b_js | RolePackClient | 1 | 3 | `d4cd852be930` |
| wofen | wofen | WofenClient | 1 | 3 | `0e1d1e25d075` |
| paths-role | pathsrole | PathsRoleModClient | 6 | 16 | `99a0507e898d` |
| projektred | projektred | ProjektRedClient | 1 | 3 | `ed9284d7f926` |
| tulpa-addon | tulpaaddon | TulpaAddonClient | 2 | 3 | `a0e23bc51c93` |
| morpheus | morpheus | MorpheusClient | 1 | 3 | `8b07e817e4a2` |

其余 10 个下游主包与本轮开始时逐字节相同。以上 7 仓中 6 个主包仅变更入口类和 Fabric 清单。`paths-role` 的构建清单还记录了不同的 Loader 与 Mixin 工具版本。`ReimuShopHandler$1` 的构造参数名称变化，`javap -p -c -s` 对比的指令和描述符相同。

### 同批制品

| 制品 | SHA-256 |
| --- | --- |
| L1 主包 | `71b36321048a341bb50e7f4577a289b847d933c4c4a8b10f688a39256fec635f` |
| L1 `:api` | `07ca6204ebae8f5981bd56bffe4b116f247ccb5d1c81462293ce9e0224cb033f` |
| L1 `:role-api` | `d41f9f2e4bc7f70cdcecd8550bad0e8a4548fa5d62414728b1b8be235c13d720` |
| L2 主包 | `45b7bcd337d4dfc15fed0b5fc64e6eb8b1d2ded58a4a38f7e0f9af82ac980f25` |
| L2 `:api` | `07c36678bdb79360b821a4e6346d4bb571f4645a2b935164dcde76a83719d45a` |

上表对应测试机的 `release/build/verification/SHA256SUMS`。本地 `dist/` 和 `build/verification/SHA256SUMS` 仍是首次联编的 L1 `3d52dc66` 与 Core `2180b729`。测试机使用独立 Maven 仓库和离线依赖，按 L1、L2 的顺序用各自的 Wrapper 重新构建。L1 角色接口生成脚本的 ASM 仓库在远端构建副本中指向相同版本的离线制品。三个编译接口包及 17 个下游主包与首次联编完全一致。两个主包解压后只涉及地图内容版本类、移除的内部缓存记录类和角色声明收集类。双端一起更新，回退时一起恢复主包、7 个客户端入口和对应配置。

### 远端部署和正式包验证

本机测试按要求停止，未完成的本机图形验收不计为通过。以下结果来自 SSH 测试机。使用专用账户、独立世界和回环监听，保留原有 RC3 两套服务。两套常驻服务均启用正版验证，关闭 RCON、Query 和 NPC 外部桥接。每档服务使用 19 个工作区主包、18 个第三方依赖和 Fabric Loader 0.18.2。配套客户端另含 Mod Menu。远端逐包校验 SHA-256，实际状态请求均返回 Minecraft 1.21.1、协议 767。

| 预设 | 常驻服原生目录 | 有效角色 | 技能被拒且余额不变 | 握手声明行数 | 字段对照表 SHA-256 前缀 |
| --- | --- | --- | --- | --- | --- |
| CLASSIC | ACTIVE 258 | 258 | 272 | 588 | `ba0e079e448f` |
| PRODUCTION_V5 | ACTIVE 249，OVERRIDDEN 11 | 258 | 274 | 607 | `b4b099949bda` |

原生目录按 `sre role dump` 的记录计数，有效角色按 Core 快照计数，口径不同。两档均无 INVALID 和 PENDING_RELOAD，7 仓的 14 个角色全部 ACTIVE。常驻服、独立整合 GameTest 与相应的集成服目录摘要一致。两档的 [字段对照表](../../verification/closeout/server/java/RoleCatalogAudit.java) 与第 4 步改造前相同。逐行比较覆盖六项阵营标记、人数和概率、出生参数、初始金币、入池资格、角色对象、技能 ID、冷却与充能。没有据此推断所有可能的玩法组合都完全等价。

- **编译后兼容性。** 在远端按调用方 JAR、目标类、成员名和描述符去重，对比工作区改动前后的正式包。17 个下游旧包与新包各有 4,027 条跨层方法或字段引用，均能在本批环境中解析。Core 对 L1 的此类引用从 1,486 条变为 1,426 条，没有丢失原有目标、缩小访问级别或改变静态属性。已计入父类和接口继承。该项不覆盖反射、网络语义和旧客户端入口。
- **远端行为验收。** 在隔离目录用 Java 21 编译测试入口，分别启动独立 L1、两层、Cheese 可选扩展和 19 模组整合。两档均通过目录与运行时对象比对、局内和结算期重载、失败恢复、NPC 本地重连与 2 至 40 个模拟玩家的负载采样。检查用的目录写入器自行创建输出目录，首次在空白世界运行无需预置旧报告。
- **图形客户端。** 远端虚拟显示环境中的独立 L1 完成两次世界循环。整合服在 PRODUCTION_V5 下完成 5 次联机与 5 次单机切换、5 次目录摘要对照、6 次回放加载和 13 类账本各 6 轮核对。仓库的 [双客户端脚本](../../verification/closeout/pair/run.py) 会比对双方必需提供方、所有声明、临时变更、重连及恢复后的快照。每档均确认 11 个必需提供方包含本轮 7 个扩展。临时修改卖花女最低人数后，用同一身份重连第二个客户端，再还原数值，三个进程均按初始、变更、恢复的顺序切换目录。

### 开发环境与正式包的连接方向

每种可连接的组合均使用一个服务器进程和两个独立的图形客户端。四种组合各跑两个预设，每次两局，共 16 局。每组检查两轮投票、任务重复结算、余额、奖励、累计战绩、角色清理和回放。使用独立世界、自动化操作和验收入口，临时降低开局人数并关闭平坦测试世界的摔落伤害。常驻服务和交付模组包中没有这些测试入口。

| 服务端 | 客户端 | CLASSIC | PRODUCTION_V5 |
| --- | --- | --- | --- |
| 正式 | 两台正式 | 两局通过 | 两局通过 |
| 正式 | 两台开发 | 两局通过 | 两局通过 |
| 正式 | 一台正式和一台开发 | 开发客户端重连，两局通过 | 正式客户端重连，两局通过 |
| 开发 | 两台开发 | 两局通过 | 两局通过 |
| 开发 | 正式 | Fabric 物品注册表拒绝 | Fabric 物品注册表拒绝 |

**握手内容。** 开发与正式端原本只有 `habi_role_port:moon_duel_view` 一行不同。修正后，同一预设下 4 组共 12 份排序声明与最初的正式包完全相同。CLASSIC 声明文件的 SHA-256 前缀为 `857e801497fe`，PRODUCTION_V5 为 `6d70e25c5d60`。所有必需提供方、初始版本、变更版本、恢复版本在同档内相同。公告方式、类型和提供方检查均保留。

**反向限制。** Ratatouille 1.4.3 的 `RatatouilleItems` 根据 Fabric 的 `isDevelopmentEnvironment()` 注册四件 `test_armor_*` 物品。正式客户端缺少这四项，在角色握手前被 Fabric 拒绝。开发与正式客户端混合组队时使用正式包服务器。两次拒绝作为独立记录保留，未计入连接通过次数。未改第三方依赖，也未关闭注册表同步。

**构建与耗时。** 测试机 L1 的 342 项、L2 的 2,220 项中通过 2,560 项，2 项需要通过 `HABITRAIN_SCENE_SAMPLES` 提供真实 `.hscene` 数据。两层最终包都通过专服转换、注入点验证和编译隔离核查。第 5 步有一次 40 人空间碰撞基准仅 1.45 倍，未达 1.5 倍门槛。未更改门槛，最终远端的密集、分散场景分别为 4.85、3.03 倍。单次基准会随主机负载波动。

**边界与复跑。** 仅在临时客户端关闭 Mod Menu 的在线更新，避免独占加载线程。一次 CLASSIC 的地址检查遇到 Mojang 连接重置，客户端未进入世界，换用全新进程重跑后通过。检查脚本保留失败尝试。测试机没有实体麦克风，音频设备报错和语音连接日志均无法证明真实通话。常驻服保留与先前 RC3 一致的 13 条 Ratatouille 护甲标签错误。未进行真人对局、公网压测或生产发布。

### 地图缓存的正确性和读取成本

[L1 地图版本测试](../../mods/star-rail-express/src/test/java/org/agmas/noellesroles/utils/MapScannerCacheTest.java) 和 [L2 任务方块扫描测试](../../mods/habitrain-core/src/test/java/com/habitrain/core/game/sre/task/CustomTaskBlockScannerTest.java) 在旧实现中均复现过期结果。新版会读取具名地图 JSON 的实际内容。文件等长、修改时间完全相同的场景已通过，两层仍能复用有效的扫描结果。

测试机在构建和客户端测试结束后，用合成 JSON 反复执行 `MapContentVersion.resolveVersion`。下表计一次版本查询的耗时，单位为微秒，文件系统缓存已预热。旧包在命中元数据缓存时跳过文件内容校验。

| JSON 大小 | 每个版本采样数 | 旧包中位数 | 新包中位数 | 新包 P95 |
| --- | --- | --- | --- | --- |
| 8 KiB | 240 | 14.52 | 58.23 | 181.58 |
| 64 KiB | 240 | 7.97 | 58.46 | 110.74 |
| 256 KiB | 240 | 5.48 | 148.37 | 197.87 |
| 1 MiB | 96 | 4.30 | 457.51 | 503.46 |
| 4 MiB | 96 | 3.34 | 1,772.05 | 1,850.48 |

[原生重置任务](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/game/ServerTaskInfoClasses.java#L67) 和 [任务方块扫描](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/task/CustomTaskBlockScanner.java#L467) 在任务执行过程中都可能反复查版本。大文件会增加服务端线程的读取成本，4 MiB 样本单次最高约 5.78 毫秒。实际开局耗时还取决于文件大小、存储和调用频率。若有大地图延迟，应先记录每轮重置与扫描的查询次数，再评估能否合并同一操作内的重复读取。保留发布结果前的最终内容校验。

### 切换与验收口径

2026-12-20 00:15（UTC+8）两档完成切换。切换前核对空服、历史登录记录与服务进程，逐台正常保存停服，复制世界和配置并校验 `level.dat`，启动后再导出角色目录。此前的 QA 世界与主包独立保留。新旧目录各自保存后续进度。常驻服在 SSH 会话断开后继续运行，未配置主机重启时自动启动。

24 组通过记录包含 7 组开发映射服务端、7 组正式包服务端、8 组双客户端和 2 组图形客户端。两个反向连接限制、额外复跑、单元测试和性能采样均单列。交付的 `qa-acceptance.json` 记录两档状态与各组结果，`qa-evidence.zip` 包含角色字段、握手声明、重连、回放、引用、制品摘要和切换记录。用 `deployment/transition.json` 查阅各档切换阶段，用 `verification/map-version-proof.json` 与 `verification/map-costs-isolated.tsv` 查阅缓存复现和采样。

最终结论以测试机构建、制品摘要与运行记录为依据。没有为额外核对再次传输整份私有源码，未对本地与远端源码树作最终逐字节比对。已清理临时构建副本，保留验收用例、测试记录和可复跑的独立环境。

**部署后复验。** 用独立命令另建临时世界时，CLASSIC 有一次在启动监听前停住。两次线程采样均显示服务端等待出生点区块，唯一的后台工作线程在 `IOWorker.isOldChunkAround` 等待。仅给复验用的双客户端临时服务端把 `ActiveProcessorCount` 从 2 调到 3，保留 `max.bg.threads=2`、原有超时和断言。相同组合换用新世界后完成两局，588 行声明一致。该观察无法单独证明所有启动停滞都由线程数引起。常驻服务、客户端和交付 JAR 均未因此改变。
