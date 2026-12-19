# 全角色文案验收 · 补充派发单

2026-12-16 工作区快照。配套 [Excel 验收表](role-description-tests.xlsx) 供分批筛选和填写。以下均为待执行的测试设计。

## 可直接追加到原任务的提示词

> 连接测试机后，按本派发单和同目录的 `role-description-tests.xlsx` 补充实机测试。先核对当前 manifest、中文资源、实际运行包、游戏模式及最终注册 ID。以“角色场景”中的批次分派，每批最多 10 条。每条先做指定对照，再按“文案分项”逐段补齐技能、条件、例外、商品、被动和胜负分支。逐项对照简述、公告及实机图鉴。文案与实现冲突时同时保留原文、实际数值和源码位置。
>
> 先读测试客户端的 agent-qa 使用说明。已有剧本按 case_id 复核每个断言，在独立副本补写缺失步骤和新剧本。表内条目是验收场景，不能直接当作 runner 的 JSON 执行。先跑一组双端可见性对照，确认两个真实渲染客户端在同一世界，接着分批推进。测试工具可布置前置状态，触发与验收要经过实际输入、事件或自然计时。未加载的包、不可用模式、缺失观察端分别记阻塞，继续其他条目。
>
> 对每个技能分别记录本人操作、F5 背面和正面、另一真实客户端、目标或队友看到的效果。按事件、tick 和步骤对齐触发前、生效、取消或结束后的原图或连续帧。核对谁应该看见和谁不应该看见。检查形态、名牌、持物、装扮、碰撞、视点及跨局恢复。填写“表现实现”中的渲染方式、类、方法、路径及行号。不能凭单端视角、假人、状态值或文件存在判通过。
>
> 同一行多个分支拆成独立子编号，保留每项结果、实际值及证据。先隔离单个机制，再跑 X01–X12 组合和 M、C 项。未明确的边界记录实测并标待复核。每批交付可续测的表格副本、剧本、原始证据及缺口，分别统计角色、技能分支和画面验收进度。不要覆盖基线或修改模组业务源码。

## 使用范围

15 个模组的 30 份中文资源经哈希核对。276 条目录记录含 258 条角色说明、17 条覆写及 1 条仅公告记录。工作簿整理了 2313 行文案分项和 693 行补充文案。行数不等于技能数或运行时注册数。

本地测试客户端共有 81 份剧本，按 `role` 字段精确匹配 43 条主测记录。剧本可能将其他角色用作陪测。引用旧剧本前核对哈希和实际断言。来源链接在本地多仓库工作区内使用。

- 原版与覆写按配置分开。尤其是滞时鬼的锚点与标记、两套静语者、两份伊吹萃香文案、两种对决者。别名与中文同名不能作为合并依据。
- R084 只有公告，R110 为占位，R250、R251 机制待补，R270 为旧版兼容。先确认可用范围。涉及自然生成的结论须有自然开局证据。
- 有明确阈值时，分别测略低、相等、略高。测试计时先确认实际开始事件和首次生效时刻。涉及概率时记录样本数与分布，区分未触发和已验证。
- 结果可用未测、通过、失败、待复核、阻塞、不适用。失败要给复现步骤，不适用要说明原因。按技能保留分支结果，部分分支通过时，不能将整个角色判为通过。

## 组合专项

### X01　太渊上卿 → 游魂（R272、R274）

经宿主死亡自然转换与直接赋予游魂各一局，分别在14、16、24、26秒尝试附身。以转换事件为零点。

上卿图鉴写15秒，游魂图鉴写25秒。单列可附身窗口、隐身和生存时间，记录是否因附身暂停。未明确前标文案待核。

B看外观和皮肤，A记录倒计时。30秒完成或被驱逐后核对宿主、镜头、金币和局终复原。

### X02　吉良吉影 → 东方仗助（R238、R239）

A标记B，核实10金币支出、头像标识和B的静音。B使用净化后A尝试操作旧头像。另以未净化目标对照。

清除标记和关联状态。旧标记不能继续生效。对照组单测每人90支出、40奖励、5秒冷却，记录实际tick。

A录头像变化，B录状态恢复，旁人检查隐藏标记有无泄露。

### X03　德古拉 × 范海辛 × 血仆（R202、R210、R211）

18人开局，保留两主角及血仆，存活数由8降至7。分别测试对决分胜负与180秒超时。

门槛是严格小于8。进入对决时处理现存血仆，第三方不能控制双方。未分胜负则两人均出局。

区分之前仅范海辛可见的棕色标记和对决时全图白色轮廓，结束清场。

### X04　荒 × 高小弟 × 倒戈者（R268、R269、R270）

先自然开局核对绑定和总人数，再分别让无商店、有商店的平民复活。跑完整局并回放。

活着时保留原职业技能和商店，阵营转为杀手侧。结算和回放显示中立倒戈者，检查皇冠。旧ID另测兼容。

三方核对复活通报、身份栏、队友互认与观战名单。

### X05　旱冰运动员 × 轻灵（R265、feather）

同材质、同起点、同速度，在疾跑速度1.2倍两侧分别与另一玩家交会。重复有无轻灵两组。

无轻灵且超过阈值时双方眩晕2秒并清移速加成。有轻灵时穿过且均不眩晕。

观察端取侧面连续帧，双方分别记录移动、转向锁及恢复。

### X06　卖花女 × 其他护盾（R187、R238）

先记录仗助原生一层护盾，受赠后静止5秒，随后让赠送者转职。普通无盾目标作对照。

赠送者获得50金币，转职只回收本人来源的未消耗花束、对应护盾和轮廓。

落叶和轮廓分开录。60秒轮廓仅赠送者看到，旁人不能据此定位目标。

### X07　亡语杀手 × 验尸官（R165、R037）

同场留一具真尸，让亡语杀手在扫描前装死，扫描中解除，等待下一轮。

验尸官每20秒透视尸体5秒，装死状态也应入选。解除后检查下轮名单。

B录扫描，C录普通视角。检查本体与假尸不会同帧重复或一直消失。

### X08　帕秋莉 × 芙兰朵露（R126、R064）

两人间距4.9、5、5.1格，先保持再封禁帕秋莉技能，最后出圈。

核对每1.5秒刷新与2秒效果过期的区别，分别记录缓慢、隐身和禁用物品。

检查双方轮廓与第三方看到的模型，区分本人透视和全局发光。

### X09　政客 × 呆呆鸟（R136、R054）

在24人和25人会议中先让政客投普通目标，再投呆呆鸟。另开一局使政客得票最高。

基准权重分别为2和3。记录与1.5倍叠加的顺序及取整，文案没写的部分不预设结果。政客应免于票决。

投票动画、公开结果和服务端最终票数分别存证。

### X10　两名妖姬 × 变形目标（R273、C03）

A变形B，第19秒由C再次变形B。另测中途死亡、断线重连、正常到期。

第二次重新随机并从此次起计20秒，抽到同一动物也可能合法。分别检查语音、技能、物品恢复。

对照B的F5与A看到的模型、装备和帽子，排查双模型和还原失败。

### X11　乘务员 × 暗卫 × 故障机器人（R010、R069、R208、R217、R225、R230）

先确认覆写开关。停电后分别安排戴眼镜和未戴眼镜玩家，在5格内外发动开灯。

单独检查灯具、黑暗和失明清除、30秒夜视、暗卫20秒窗口。分别做无眼镜和无开灯对照。

各自录制状态栏，外部录临时装备的出现与回收。不要将戴镜净化归因于开灯。

### X12　伊吹萃香 × 蚁人（R083、R201、R254）

先确认两位同名角色各自的最终ID。裸身记录基准，分别单独变大，再交换两种效果的先后和到期顺序。

单独核对2倍与1.35倍的作用对象。叠加规则待核实，记录每个阶段的实际尺寸和全部解除后基准。

同一位置前后F5与侧面观察，检查碰撞、视点、饰品及跨局残留。

## 角色对照场景


### star-rail-express-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R001 | 会计 · `starrailexpress:accountant` | 目标余额299/300轮流查收入，查支出另测20秒净变动±99、±100、±101及中途离线 | 录下两种报告分档，旁人检查是否误见余额 | [info.screen.roleid.accountant](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L51) |
| R002 | 爱慕者 · `starrailexpress:admirer` | 让绑定对象离开再死亡，等一次检查周期后对旧、新对象分别凝视 | 核对绑定指示移交，不保留双目标 | [info.screen.roleid.admirer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L53) |
| R003 | 冒险家 · `starrailexpress:adventurer` | 分别触发文案列出的环境事件和强制退出，短间隔重复触发 | 区分免疫提示冷却与免疫本身 | [info.screen.roleid.adventurer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L55) |
| R004 | 探员 · `starrailexpress:agent` | 搜查后让目标移动0.49、0.5、0.51格及断线 | 审查界面在超距或失效时关闭，不能继续读取 | [info.screen.roleid.agent](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L57) |
| R005 | 药剂师 · `starrailexpress:alchemist` | 潜行19秒起身再蹲1秒，与连续20秒对照 | 核查材料数量、配方切换提示及手部动作 | [info.screen.roleid.alchemist](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L59) |
| R006 | 失忆患者 · `starrailexpress:amnesiac` | 对假尸、排除名单和可继承真尸各交互一次 | 核查继承后的身份、装备与原尸显示 | [info.screen.roleid.amnesiac](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L61) |
| R007 | 阿蒙 · `starrailexpress:amon` | 总人数11与12分别种满上限，成熟前让一名宿主离开 | 跟踪75秒前后种子数及寄生提示对象 | [info.screen.roleid.amon](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L63) |
| R008 | 纵火犯 · `starrailexpress:arsonist` | 存活14/15/16人时测首次及再次泼油，跨过30%门槛再减少一名已泼油者 | 对照两个冷却图标及实际受影响名单 | [info.screen.roleid.arsonist](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L65) |
| R009 | 运动员 · `starrailexpress:athlete` | 开局59/60秒尝试，计时20秒后再次冲刺 | 对比双端位移、速度恢复及后续120秒冷却 | [info.screen.roleid.athlete](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L67) |
| R010 | 乘务员 · `starrailexpress:attendant` | 停电时在5格立方体的角落和外侧各留一盏灯 | 双端对照亮灯范围，覆写净化另计 | [info.screen.roleid.attendant](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L69) |

### star-rail-express-02

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R011 | 扒手 · `starrailexpress:avaricious` | 安全期结束后改变8格内人数与平均距离，等完整60秒 | 记账前后值，排除常规工资 | [info.screen.roleid.avaricious](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L71) |
| R012 | 复仇者 · `starrailexpress:avenger` | 开局核对守护目标阵营，分别在难民复活启用和未启用时让目标死亡 | 记录觉醒时间和绑定标识变化 | [info.screen.roleid.avenger](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L73) |
| R013 | 记者 · `starrailexpress:awesome_binglus` | 空白与已写便签各试一次，再切换潜行和普通状态 | 检查第三人称附着位置、数量及到期移除 | [info.screen.roleid.awesome_binglus](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L75) |
| R014 | 射命丸文 · `starrailexpress:ayayaya` | 让双方在6格内打开交易，再拉远或关闭其中一端 | 两端核对物品归属及窗口关闭 | [info.screen.roleid.ayayaya](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L77) |
| R015 | 琪露诺 · `starrailexpress:baka` | 琪露诺本人和普通玩家分别交正确与错误答案 | 对照金币、理智、错误反馈的接收者 | [info.screen.roleid.baka](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L79) |
| R016 | 强盗 · `starrailexpress:bandit` | 目标余额101，分别由本人和他人完成淘汰 | 记录双方账本，验证向下取整与归属 | [info.screen.roleid.bandit](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L81) |
| R017 | 酒保 · `starrailexpress:bartender` | 同一人饮用后再获得其他可见状态，40秒后解除一项 | 检查叠加顺序和绿色轮廓清理 | [info.screen.roleid.bartender](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L83) |
| R018 | 棒球员 · `starrailexpress:baseball_player` | 分别接触敌对目标和无辜平民，记录误判惩罚 | 核对持物姿态及结算归属 | [info.screen.roleid.baseball_player](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L85) |
| R019 | 更好的义警 · `starrailexpress:best_vigilante` | 记录初始专属道具数量，比较单目标与多人混战的结算 | 核对使用后库存和误伤反馈 | [info.screen.roleid.best_vigilante](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L87) |
| R020 | 红海军 · `starrailexpress:better_vigilante` | 存活好人由3降到2再到1，重复等待判定周期 | 只触发一次觉醒，检查雷鸣与物品到账 | [info.screen.roleid.better_vigilante](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L89) |

### star-rail-express-03

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R021 | 仇杀客 · `starrailexpress:blood_feudist` | 同样的死亡分别由误杀惩罚和其他原因产生 | 对照100金币、计数及手动激活前后状态 | [info.screen.roleid.blood_feudist](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L91) |
| R022 | 炸弹客 · `starrailexpress:bomber` | 用99/100金币发起技能，切主副手并等倒计时结束 | 本人核对计时，外部确认手持与外观隐藏 | [info.screen.roleid.bomber](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L93) |
| R023 | 广播员 · `starrailexpress:broadcaster` | 广播发送199/200/201字符，再测第6和第7次 | 两端核对字符完整性、扣费及次数 | [info.screen.roleid.broadcaster](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L95) |
| R024 | 建筑师 · `starrailexpress:builder` | 初始120秒前后分别切换建造和拆除，重复使用同一位置 | 确认两端方块一致且无残影 | [info.screen.roleid.builder](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L97) |
| R025 | 蛋糕师 · `starrailexpress:cake_maker` | 分别完成进食、喝水和其他任务 | 单列额外25金币，检查烟熏炉放置与清理 | [info.screen.roleid.cake_maker](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L99) |
| R026 | 加拿大鹅 · `starrailexpress:canada_goose` | 比较他人导致的死亡和难民转化，记录会议发起点 | 核对会议次数、全员切屏和退出恢复 | [info.screen.roleid.canada_goose](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L101) |
| R027 | 秉烛人 · `starrailexpress:candlebearer` | 从1层用到0层再补至5层以上 | 检查18秒隐身边界、名牌和持物 | [info.screen.roleid.candlebearer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L103) |
| R028 | 猫娘杀手 · `starrailexpress:cat_killer` | 复活后计量狂暴时长，与常规时长对照 | 跟踪1.1倍结束、模型消失与状态清理 | [info.screen.roleid.cat_killer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L105) |
| R029 | 猫娘召唤师 · `starrailexpress:cat_necromancer` | 普通杀手、猫娘杀手、已复活者分别阵亡 | 核对可用次数和复活后实体唯一性 | [info.screen.roleid.cat_necromancer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L107) |
| R030 | 厨师 · `starrailexpress:chef` | 分别进食与饮用，完成任务前后核算食材 | 对比40秒绿色轮廓与酒保视角 | [info.screen.roleid.chef](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L109) |

### star-rail-express-04

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R031 | 平民 · `starrailexpress:civilian` | 按技能键并做普通任务，作为无主动技能基线 | 保留普通模型、动作和HUD对照图 | [info.screen.roleid.civilian](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L111) |
| R032 | 清道夫 · `starrailexpress:cleaner` | 5格碰撞箱内外各放掉落物，再测对角位置 | 双端核对消失清单及90秒冷却 | [info.screen.roleid.cleaner](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L113) |
| R033 | 钟表匠 · `starrailexpress:clockmaker` | 开局锁结束后用124/125金币测剩余89/90/91秒 | 核对扣款、全局倒计时和连按锁 | [info.screen.roleid.clockmaker](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L115) |
| R034 | 指挥官 · `starrailexpress:commander` | 普通与杀手频道各发同一句话，切换存活与观战 | 分端检查聊天与语音收件人，缺语音端单列 | [info.screen.roleid.commander](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L117) |
| R035 | 船长 · `starrailexpress:conductor` | 用万能钥匙与普通开锁器触发相同小游戏失败 | 核对耐久、门状态和开门动作 | [info.screen.roleid.conductor](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L119) |
| R036 | 阴谋家 · `starrailexpress:conspirator` | 名单中尝试本人、队友及有效目标，分别猜对和猜错 | 核对名单过滤、奖励及目标收到的提示 | [info.screen.roleid.conspirator](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L121) |
| R037 | 验尸官 · `starrailexpress:coroner` | 真尸与亡语杀手假尸同屏等待20秒 | 检查5秒高亮及准星信息差异 | [info.screen.roleid.coroner](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L123) |
| R038 | 信使 · `starrailexpress:courier` | 单选与组合信件附加项，确认前取消一次 | 核对累计价格、双方通知和冷却 | [info.screen.roleid.courier](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L125) |
| R039 | 彩虹苦力怕 · `starrailexpress:creeper` | 对照原版和覆写身份，在引燃期间记录倒计时 | 对齐音效、外观、倒计时结束帧 | [info.screen.roleid.creeper](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L127) |
| R040 | 布谷鸟 · `starrailexpress:cuckoo` | 地面与悬空各试一次，已有蛋分别放在水平10和垂直3格边缘 | 核对蛋数量、缩放与重复放置拒绝 | [info.screen.roleid.cuckoo](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L129) |

### star-rail-express-05

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R041 | 丘比特 · `starrailexpress:cupid` | 首个目标重复选取，再选恋人、人格分裂和合法第二人 | 双端核对配对关系及提示隐私 | [info.screen.roleid.cupid](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L131) |
| R042 | 职业待定 · `starrailexpress:custom_pending` | 在自选模式手选和等满20秒各开一局 | 过渡身份只替换一次，关闭旧界面 | [info.screen.roleid.custom_pending](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L133) |
| R043 | 大妖精 · `starrailexpress:daiyousei` | 分别对普通任务和小游戏中的目标施放，另测6格外 | 核对任务清空与心情变化，不留小游戏 | [info.screen.roleid.daiyousei](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L135) |
| R044 | 滞时鬼 · `starrailexpress:delayer` | 原版锚定后改变坐标、金币和状态，等15秒 | 比较双端回溯位置，区分覆写标记 | [info.screen.roleid.delayer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L137) |
| R045 | 迪奥 · `starrailexpress:dio` | 在3秒读条前中断、完成后重复交互同一尸体 | 核对趴姿恢复、奖励和累计次数 | [info.screen.roleid.dio](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L139) |
| R046 | 土块 · `starrailexpress:dirt_id` | 只在对应模式分别尝试两类护盾 | 观察防护消耗与专属商店可见性 | [info.screen.roleid.dirt_id](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L141) |
| R047 | 游客 · `starrailexpress:discovery_civilian` | 对局仅增减游客，保持其他阵营人数不变 | 比较结算人数及游客界面 | [info.screen.roleid.discovery_civilian](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L143) |
| R048 | 潜水员 · `starrailexpress:diver` | 分别在空背包和满背包时快速卸装 | 核对头脚装备、掉落与水下状态清理 | [info.screen.roleid.diver](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L145) |
| R049 | 占卜家 · `starrailexpress:diviner` | 引导9秒时移动，之后静止满10秒再对同一具尸体尝试 | 记录引导取消、读数和单尸次数 | [info.screen.roleid.diviner](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L147) |
| R050 | 医生 · `starrailexpress:doctor` | 保护标记生效后在120秒前后触发死亡 | 对照30秒后尸体与复苏实体，排除重复模型 | [info.screen.roleid.doctor](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L149) |

### star-rail-express-06

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R051 | 宿命的罪人 · `starrailexpress:doomed_sinner` | 16和32人局分别重复同一死因再增加新死因 | 核对去重、奖励与胜利门槛 | [info.screen.roleid.doomed_sinner](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L151) |
| R052 | 梦境杀手 · `starrailexpress:dream` | 背包有酒和无酒时分别酿造，饮用中断后再完整饮用 | 检查10秒隐身与恢复，避免重复发放 | [info.screen.roleid.dream](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L153) |
| R053 | 鸭 · `starrailexpress:duck` | 在鸭鹅模式按G关灯后进入会议 | 对照鹅端照明与会议期间技能状态 | [info.screen.roleid.duck](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L411) |
| R054 | 呆呆鸟 · `starrailexpress:dummy_bird` | 分别投奇数和偶数票，比较最高票与非投票出局 | 核对1.5倍计票和独立结算 | [info.screen.roleid.dummy_bird](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L155) |
| R055 | 游侠 · `starrailexpress:elf` | 安全时间内外分别触发职业判定，再测试死亡掉落 | 核对死亡前后外观与掉落转换 | [info.screen.roleid.elf](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L157) |
| R056 | 嬉命人 · `starrailexpress:embalmer` | 仅1人和2名非旁观玩家时各触发一次 | 观察30秒内身份外观与到期恢复 | [info.screen.roleid.embalmer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L159) |
| R057 | 工程师 · `starrailexpress:engineer` | 逐件购入门控商品，与没有工具的平民对照 | 检查门状态和破坏者定位提示 | [info.screen.roleid.engineer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L161) |
| R058 | 小镇做题家 · `starrailexpress:exampler` | 发起统考，分别答满、答错和90秒超时 | 三题界面与安全期玩家豁免分开记录 | [info.screen.roleid.exampler](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L163) |
| R059 | 刽子手 · `starrailexpress:executioner` | 目标与非目标分别在普通和狂暴期间测试 | 核对取消、目标提示及覆写差异 | [info.screen.roleid.executioner](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L165) |
| R060 | 斗士 · `starrailexpress:fighter` | 在2.5秒防御窗前后比较普通与明确豁免之外的事件 | 记录防御动作和结束帧 | [info.screen.roleid.fighter](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L167) |

### star-rail-express-07

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R061 | 消防员 · `starrailexpress:firefighter` | 分别完成限购商品首次及重复购买，触发救援场景 | 对照环境变化和两端救援结果 | [info.screen.roleid.firefighter](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L169) |
| R062 | 钳工 · `starrailexpress:fitter` | 比较不同游戏道具的交互提示及读条中断 | 只核对游戏状态、道具消耗和双方反馈 | [info.screen.roleid.fitter](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L171) |
| R063 | 算命大师 · `starrailexpress:fortuneteller` | 给两人先后施加护命标记，测试隔墙和余额不足 | 追踪各自120秒状态，不串目标 | [info.screen.roleid.fortuneteller](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L173) |
| R064 | 芙兰朵露 · `starrailexpress:furandoru` | 同场加入红魔关联角色，帕秋莉在5格内外移动 | 记录互免关系与1.5秒周期反馈 | [info.screen.roleid.furandoru](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L175) |
| R065 | 赌徒 · `starrailexpress:gambler` | 完成任务和自然满120秒分别触发抽牌 | 逐一核对候选均来自启用池 | [info.screen.roleid.gambler](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L177) |
| R066 | 悍匪 · `starrailexpress:gangsters` | 比较附着在角色和方块时其他客户端显示的差异 | 对齐游戏提示、声音起点与结束后残留 | [info.screen.roleid.gangsters](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L179) |
| R067 | 小透明 · `starrailexpress:ghost` | 与普通玩家做同样移动，让敌方开启本能 | 对照轮廓、脚步事件与近距离可见模型 | [info.screen.roleid.ghost](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L181) |
| R068 | 鬼眼·杨间 · `starrailexpress:ghost_eye` | 在20格内外各站一人，等待16秒扫描 | 仅本人看到2秒白色轮廓，另端同步取证 | [info.screen.roleid.ghost_eye](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L183) |
| R069 | 故障机器人 · `starrailexpress:glitch_robot` | 等待30秒触发卡顿，再在头部空槽及占用时按键 | 核对3.5秒恢复和眼镜实际佩戴者 | [info.screen.roleid.glitch_robot](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L185) |
| R070 | 教父 · `starrailexpress:godfather` | 16格内外、隔墙及已有4名成员时分别招募 | 核对名单上限、阵营变化与身份显示 | [info.screen.roleid.godfather](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L187) |

### star-rail-express-08

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R071 | 鹅 · `starrailexpress:goose` | 在鹅模式上报尸体、投票并结束会议 | 验证俯视切换、技能冻结和相机恢复 | [info.screen.roleid.goose](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L412) |
| R072 | 大侦探 · `starrailexpress:great_detective` | 同一具尸体冷却结束后重复查，新尸体再查 | 核对线索去重、来源与已查标识 | [info.screen.roleid.great_detective](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L189) |
| R073 | 保安 · `starrailexpress:guard` | 在副手空置和占用时反复架盾、收回 | 核对双端持盾姿势与物品唯一性 | [info.screen.roleid.guard](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L191) |
| R074 | 诡客 · `starrailexpress:guest_ghost` | 在布袋鬼领域内外触发专属道具 | 检查领域和护盾变化是否同步 | [info.screen.roleid.guest_ghost](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L193) |
| R075 | 博丽灵梦 · `starrailexpress:hakurei_reimu` | 允许跳跃与禁跳地图分别触发，飞行中离开边界 | 核对5秒飞行与落地恢复 | [info.screen.roleid.hakurei_reimu](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L195) |
| R076 | 姬海棠果 · `starrailexpress:hatate` | 未签名和已签名报纸分别尝试编辑流转 | 核对他人读取内容及签名归属 | [info.screen.roleid.hatate](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L197) |
| R077 | 寻找者 · `starrailexpress:hide_and_seek_seeker` | 只在捉迷藏模式验证显形停电 | 对照寻找者与躲藏者的可见集合 | [info.screen.roleid.hide_and_seek_seeker](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L199) |
| R078 | 比那名居天子 · `starrailexpress:hinanawi_tenshi` | 确认冷却前后游戏判定，另测角色阵亡 | 核对15秒冷却与掉落转换 | [info.screen.roleid.hinanawi_tenshi](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L201) |
| R079 | 红美铃 · `starrailexpress:hoan_meirin` | 打破首层护甲后在6格内外各留观察者 | 记录冲击波、位移和重复触发 | [info.screen.roleid.hoan_meirin](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L203) |
| R080 | 蓬莱山辉夜 · `starrailexpress:houraisan_kaguya` | 妹红存活、复活读条中、已出局时分别触发辉夜死亡 | 比较复活门槛与恋人同步，排除双实体 | [info.screen.roleid.houraisan_kaguya](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L205) |

### star-rail-express-09

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R081 | 猎人 · `starrailexpress:hunter` | 首次和连续成功事件分别记录奖励计数 | 核查手持显示和5秒冷却 | [info.screen.roleid.hunter](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L207) |
| R082 | 藤原妹红 · `starrailexpress:huziwara_no_mokou` | 辉夜处于复活读条时让妹红出局，剩余8/9人对照 | 观察双人复活链是否正确结束 | [info.screen.roleid.huziwara_no_mokou](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L209) |
| R083 | 伊吹萃香 · `starrailexpress:ibuki_suika` | 在已有控制效果时启动巨大化，对照Bing同名角色 | 观察2倍体型、移动和解除后碰撞恢复 | [info.screen.roleid.ibuki_suika](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L211) |
| R084 | 迷幻师 · `starrailexpress:illusionist` | 先验证运行时注册及适用模式，再验证公告所述视野变化 | 只有公告，记录干扰对象与恢复，其他参数待查 | [announcement.star.goals.illusionist](../../mods/star-rail-express/src/main/resources/assets/noellesroles/lang/zh_cn.json#L725) |
| R085 | 模仿者 · `starrailexpress:imitator` | 可继承与不可继承职业尸体各试，3秒内中断后重试 | 观察已吸取发光标志及继承结果 | [info.screen.roleid.imitator](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L213) |
| R086 | 疫使 · `starrailexpress:infected` | 比较疫使同类、杀手队伍、故障机器人和普通对象 | 核对拒绝状态及常规和加速冷却 | [info.screen.roleid.infected](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L215) |
| R087 | 初学者 · `starrailexpress:initiate` | 分别在119和120金币时完成初学者试炼 | 核对补足金额、转职池和原身份清理 | [info.screen.roleid.initiate](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L217) |
| R088 | 玉将军 · `starrailexpress:jade_general` | 疾跑途中发动技能，比较初始30秒和之后35秒 | 双端查看飞踢轨迹、停跑和体力清空 | [info.screen.roleid.jade_general](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L219) |
| R089 | 家族侍卫 · `starrailexpress:janitor` | 家族成员与外人同时进入20格，随后教父离场 | 检查阵营过滤和家族状态清理 | [info.screen.roleid.janitor](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L221) |
| R090 | 小丑 · `starrailexpress:jester` | 靠近小门后离开，等待3秒并再次靠近 | 核对无碰撞起止与模型穿门 | [info.screen.roleid.jester](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L223) |

### star-rail-express-10

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R091 | 承太郎 · `starrailexpress:jojo` | 在本人和他人发动的时停中比较行动名单 | 对时5秒冻结及补时，恢复后无镜头锁死 | [info.screen.roleid.jojo](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L225) |
| R092 | 河城荷取 · `starrailexpress:kawashiro_nitori` | 目标199/200金币，满包与空槽分别交易，另测禁售品 | 核对整组转移及双方金币守恒 | [info.screen.roleid.kawashiro_nitori](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L227) |
| R093 | 杀手 · `starrailexpress:killer` | 开关本能并切换正常和停电环境 | 记录高亮集合及无限体力基线 | [info.screen.roleid.killer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L229) |
| R094 | 雾雨魔理沙 · `starrailexpress:kirisame_marisa` | 同伴和敌人在6格内外同时站位 | 记录5秒状态及效果结束后清理 | [info.screen.roleid.kirisame_marisa](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L231) |
| R095 | 小恶魔 · `starrailexpress:koakuma` | 先记录目标编号，再变更目标并触发帕秋莉联动 | 比较本人记录和其他人可见信息 | [info.screen.roleid.koakuma](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L233) |
| R096 | 皮革噶的 · `starrailexpress:leather_pig` | 149/150金币分别启用，等待30秒结束再测45秒冷却 | 核对狂暴状态、外观和消耗 | [info.screen.roleid.leather_pig](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L235) |
| R097 | 神权冷笑 · `starrailexpress:lengxiao` | 背包先后选两人，在15秒内外尝试改绑 | 检查旧绑定失效及被绑定者的可见提示 | [info.screen.roleid.lengxiao](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L237) |
| R098 | 里昂 · `starrailexpress:leon` | 在前方3.5格内外和身后分别站人 | 核对飞踢朝向、位移及12秒冷却 | [info.screen.roleid.leon](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L239) |
| R099 | 锁匠 · `starrailexpress:locksmith` | 注视门9秒后移开再试，连续积到18点后继续 | 检查灵感计数及满额提示 | [info.screen.roleid.locksmith](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L241) |
| R100 | 亡命徒 · `starrailexpress:loose_end` | 先后复生两名亡命徒 | 记录停电、全局加时次数和复生形态 | [info.screen.roleid.loose_end](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L243) |

### star-rail-express-11

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R101 | 迷失杀手 · `starrailexpress:lost_killer` | 与普通杀手并排查看手表和本能 | 核对时间隐藏与阵营提示差异 | [info.screen.roleid.lost_killer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L245) |
| R102 | 布袋鬼 · `starrailexpress:ma_chen_xu` | 对照远离、近距和直视三组，记录全局理智损失 | 检查四阶段解锁顺序及变身边界 | [info.screen.roleid.ma_chen_xu](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L247) |
| R103 | 家族教徒 · `starrailexpress:mafioso` | 教父招募前后与家族、非家族分别交互 | 记录原阵营退出及本能过滤 | [info.screen.roleid.mafioso](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L249) |
| R104 | 魔术师 · `starrailexpress:magician` | 让杀手开本能，再让葬仪触发队友通告 | 比较伪装色、秘报接收人及假狂暴外观 | [info.screen.roleid.magician](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L251) |
| R105 | 女仆咲夜 · `starrailexpress:maid_sakuya` | 与承太郎轮流触发时停并等待恢复 | 检查行动白名单、5秒补时与重叠时钟 | [info.screen.roleid.maid_sakuya](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L253) |
| R106 | 操纵师 · `starrailexpress:manipulator` | 在200格内外选择目标，控制中令目标退出 | 检查两端镜头、动作控制权和恢复 | [info.screen.roleid.manipulator](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L255) |
| R107 | 武术教官 · `starrailexpress:martial_arts_instructor` | 保持起点一致分别背靠空地、墙和侧墙 | 对比方向、碰撞判定和实际位移 | [info.screen.roleid.martial_arts_instructor](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L257) |
| R108 | 肉汁 · `starrailexpress:meatball` | 旁人仅改变水平4格或垂直3格距离 | 逐轴核对保护条件及反馈 | [info.screen.roleid.meatball](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L259) |
| R109 | 雇佣兵 · `starrailexpress:mercenary` | 未接单、接单后分别检查基础护盾 | 观察2层护盾与全身发光是否随接单解除 | [info.screen.roleid.mercenary](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L261) |
| R110 | 传教士 · `starrailexpress:missionary` | 核实当前注册与可用模式，若可指派则进入会议 | 占位角色仅记实际能力，不假定存在转化技 | [info.screen.roleid.missionary](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L263) |

### star-rail-express-12

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R111 | 监察员 · `starrailexpress:monitor` | 施加监察后再选其他目标，原目标退服 | 检查标记上限与退出后的追踪残留 | [info.screen.roleid.monitor](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L265) |
| R112 | 黑白 · `starrailexpress:monokuma` | 留存三阶段各一次状态快照，多轮记录随机分支 | 核对词条、身份与空弹反馈，不以单次定概率 | [info.screen.roleid.monokuma](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L267) |
| R113 | 森近霖之助 · `starrailexpress:morichika_rinnosuke` | 盘点44种商店候选，购买后逐类测试丢弃 | 比对商店、落地实体和实际库存 | [info.screen.roleid.morichika_rinnosuke](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L269) |
| R114 | 变形者 · `starrailexpress:morphling` | 分别选择存活者和已淘汰者，在生效中更换皮肤 | 对比本人F5、外部皮肤和名牌恢复 | [info.screen.roleid.morphling](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L271) |
| R115 | 殡仪员 · `starrailexpress:mortician` | 同一具普通尸体先后搜两次，与范围外对照 | 核对120秒冷却、遗物数量及已搜标记 | [info.screen.roleid.mortician](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L273) |
| R116 | 葬仪 · `starrailexpress:mortician_bodymaker` | 切换三种模式，拖拽真尸、假尸并中断 | 观察尸体跟随、松开位置和重复渲染 | [info.screen.roleid.mortician_bodymaker](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L275) |
| R117 | 幻音师 · `starrailexpress:musician_phantom` | 场内仅有30格近点及超过30格远点，各试一次 | 记录落点、费用、假音效和实体是否匹配 | [info.screen.roleid.musician_phantom](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L277) |
| R118 | 死灵法师 · `starrailexpress:necromancer` | 按普通杀手、猫杀、已复活者顺序触发死亡 | 核对累计次数和复活实体去重 | [info.screen.roleid.necromancer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L279) |
| R119 | 年兽 · `starrailexpress:nianshou` | 连续完成第1至第4项任务后分别检查红包 | 核对每两项发放、交付人与收件人 | [info.screen.roleid.nianshou](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L281) |
| R120 | 忍者 · `starrailexpress:ninja` | 正常照明等级5和6、停电各测同一收益事件 | 拆分常规收益和暗影额外收益 | [info.screen.roleid.ninja](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L283) |

### star-rail-express-13

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R121 | 大嗓门 · `starrailexpress:noisemaker` | 同层无遮挡、隔墙、不同高度各留一名观察者 | 比较位移和6秒语音窗口，听感单列 | [info.screen.roleid.noisemaker](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L285) |
| R122 | 怀旧者 · `starrailexpress:nostalgist` | 开局检查是否实际保持怀旧者身份，再进入和退出里世界 | 外部录下模型、脚步和现身过程 | [info.screen.roleid.nostalgist](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L287) |
| R123 | 家族保姆 · `starrailexpress:nutritionist` | 招募前后各开商店，安排家族与外人同屏 | 核对专属商品和20格透视过滤 | [info.screen.roleid.nutritionist](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L289) |
| R124 | 老人 · `starrailexpress:oldman` | 刷出运动任务后上下轮椅，另测无法疾跑 | 计时清零与骑乘坐姿在两端一致 | [info.screen.roleid.oldman](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L291) |
| R125 | 小野冢小町 · `starrailexpress:onozuka_komachi` | 让两名消费不同的玩家先后出局 | 核对各自消费账本、分账与清零 | [info.screen.roleid.onozuka_komachi](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L293) |
| R126 | 帕秋莉 · `starrailexpress:pachuri` | 保持芙兰在5格内，随后离开或使技能被封禁 | 按1.5秒周期核对光环开始与停止 | [info.screen.roleid.pachuri](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L295) |
| R127 | 画家 · `starrailexpress:painter` | 使用已收录和未收录图案，再测试重复提交 | 核对识别反馈、消耗和生成物品数量 | [info.screen.roleid.painter](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L297) |
| R128 | 家族保护伞 · `starrailexpress:parasol` | 招募后靠近家族和外人，再离开20格 | 检查家族互免和本能对象 | [info.screen.roleid.parasol](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L299) |
| R129 | 派对狂 · `starrailexpress:party_killer` | 首次、重复及自选邀请分别执行 | 核对已记录名单与35秒冷却 | [info.screen.roleid.party_killer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L301) |
| R130 | 巡警 · `starrailexpress:patroller` | 首次他杀、第二次他杀和非他杀分开测试 | 确认每局觉醒次数、距离和首次冷却 | [info.screen.roleid.patroller](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L303) |

### star-rail-express-14

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R131 | 鹈鹕 · `starrailexpress:pelican` | 比较2.15格内外、隔墙与同类对象 | 检查吞入后实体消失及释放位置 | [info.screen.roleid.pelican](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L305) |
| R132 | 幽灵 · `starrailexpress:phantom` | 用实际技能键隐身后主动结束，再跑满30秒 | 检查模型、名牌和90秒冷却，排除语音抢键 | [info.screen.roleid.phantom](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L307) |
| R133 | 摄影师 · `starrailexpress:photographer` | 12格内外分别设置偏轴34°/35°/36°目标，另加墙体 | 区分闪光和高亮，复查隐身目标在各端的可见性 | [info.screen.roleid.photographer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L309) |
| R134 | 飞行员 · `starrailexpress:pilot` | 分段消耗喷气背包再重新装备 | 检查累计60秒耐久、飞行姿势和落地 | [info.screen.roleid.pilot](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L311) |
| R135 | 毒师 · `starrailexpress:poisoner` | 分开触发不同来源状态，倒计时中再叠加一次 | 核对提示归属、到期次序和重复结算 | [info.screen.roleid.poisoner](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L313) |
| R136 | 政客 · `starrailexpress:politician` | 开会时存活24/25人各投一票，再让政客得最高票 | 核对实际2/3票、豁免和下一场重置 | [info.screen.roleid.politician](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L315) |
| R137 | 捣蛋鬼 · `starrailexpress:prankster` | 对同一扇门使用不同干扰商品，再移除干扰 | 检查购买扣款、门反馈和客户端同步 | [info.screen.roleid.prankster](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L317) |
| R138 | 心理学家 · `starrailexpress:psychologist` | 低理智玩家进入4格再离开，等待末次刷新后5秒 | 记录滤镜恢复和本人是否受影响 | [info.screen.roleid.psychologist](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L319) |
| R139 | 傀儡师 · `starrailexpress:puppeteer` | 同一具尸体重复收集，再补足进阶门槛 | 核对库存、阶段切换和尸体消失 | [info.screen.roleid.puppeteer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L321) |
| R140 | 渡鸦 · `starrailexpress:raven` | 改变总人数，记录第5层前后再尝试积能 | 核对阈值、层数上限和进度展示 | [info.screen.roleid.raven](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L323) |

### star-rail-express-15

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R141 | 推理师 · `starrailexpress:reasoner` | 五题提交后改变局内状态，35秒前后再次提交 | 核对实时答案、错误反馈与重复提交锁 | [info.screen.roleid.reasoner](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L325) |
| R142 | 召回者 · `starrailexpress:recaller` | 不同位置连续设置锚点后执行召回 | 核对维度、实际落点及旧锚点残留 | [info.screen.roleid.recaller](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L327) |
| R143 | 记录员 · `starrailexpress:recorder` | 猜错后等冷却再猜同一人，换人再猜 | 检查一次限制、得分和错误计数 | [info.screen.roleid.recorder](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L329) |
| R144 | 灵乌路空 · `starrailexpress:reiuji_utsuho` | 让6和7名其他玩家进入4格范围 | 逐端记录实际命中名单和自身排除 | [info.screen.roleid.reiuji_utsuho](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L331) |
| R145 | 蕾米莉亚 · `starrailexpress:remilia` | 分别对普通尸体与宿命罪人假尸操作 | 核对展示信息变化和原始结算信息 | [info.screen.roleid.remilia](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L333) |
| R146 | 搜救员 · `starrailexpress:rescuer` | 同目标隔墙与无遮挡分别救援 | 核对位移、道具消耗、失败冷却和尸体清理 | [info.screen.roleid.rescuer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L335) |
| R147 | 归途旅人 · `starrailexpress:return_traveler` | 两种模式交替操作，在旧渡前摇中切换 | 记录目的地和镜头恢复，区分两种冷却 | [info.screen.roleid.return_traveler](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L337) |
| R148 | 咸鱼 · `starrailexpress:salted_fish` | 手动起身和躺满80秒各一次 | 观察躺姿、替身清理与40秒冷却 | [info.screen.roleid.salted_fish](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L339) |
| R149 | 海王 · `starrailexpress:sea_king` | 记录物品飞出及返回期间切槽的结果 | 双端检查返回动画和库存唯一性 | [info.screen.roleid.sea_king](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L341) |
| R150 | 影隼 · `starrailexpress:shadow_falcon` | 开局60秒前后启动，等待20秒结束 | 核对形态恢复及后续240秒冷却 | [info.screen.roleid.shadow_falcon](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L343) |

### star-rail-express-16

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R151 | 警卫 · `starrailexpress:sheriff` | 领用前后分别阵亡，另测只完成一项任务 | 核对任务计数与地面掉落物唯一性 | [info.screen.roleid.sheriff](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L345) |
| R152 | 四季映姬 · 夜摩仙那度 · `starrailexpress:shikieiki` | 比较5格高亮、6格判定和15秒追罪时间边缘 | 区分橙色提示和60秒青色标记 | [info.screen.roleid.shikieiki](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L347) |
| R153 | 静语者 · `starrailexpress:silencer` | 剩余好人2/3人各试，正常分支在6格内外救援 | 核对40/45秒分支、语音与打字权限及匿名提示 | [info.screen.roleid.silencer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L349) |
| R154 | 歌手 · `starrailexpress:singer` | 两名歌手错开购买唱片 | 核对60秒作用窗及240秒共享冷却 | [info.screen.roleid.singer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L351) |
| R155 | 窃皮者 · `starrailexpress:skincrawler` | 在3格轴向与对角位置同时布置候选 | 核对实际选中对象、外部皮肤和还原 | [info.screen.roleid.skincrawler](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L353) |
| R156 | 破法者 · `starrailexpress:spellbreaker` | 在50格边缘布置不同阵营目标 | 观察封禁提示、实际输入限制和恢复 | [info.screen.roleid.spellbreaker](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L355) |
| R157 | 潜行者 · `starrailexpress:stalker` | 分别通过免死和凝视成长，持续跟踪至第三阶段 | 核对护盾、阶段外观和技能栏切换 | [info.screen.roleid.stalker](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L357) |
| R158 | 明星 · `starrailexpress:star` | 让15格内外观察者背对明星再触发 | 核对强制转向对象和后续视角控制 | [info.screen.roleid.star](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L359) |
| R159 | 超级亡命徒 · `starrailexpress:super_loose_end` | 在不同护盾层数下切模式使用第一段战技 | 核对消耗层数、表现强度与模式状态 | [info.screen.roleid.super_loose_end](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L361) |
| R160 | 交换者 · `starrailexpress:swapper` | 选定两人后在2.5秒前摇内让一人离场，再完整交换 | 核对双方落点、相机和失败清理 | [info.screen.roleid.swapper](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L363) |

### star-rail-express-17

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R161 | 特警 · `starrailexpress:swast` | 让另一名存活玩家进入和离开5格 | 记录心情损耗免除的起止 | [info.screen.roleid.swast](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L365) |
| R162 | 驯马师 · `starrailexpress:tamer` | 购买马匹用品后换人骑乘再下马 | 核对载具归属、骑姿和装备显示 | [info.screen.roleid.tamer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L367) |
| R163 | 电报员 · `starrailexpress:telegrapher` | 依次提交14/15/16字及第6/7封电报 | 核对收件文本、次数和零金币消耗 | [info.screen.roleid.telegrapher](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L369) |
| R164 | 愚者 · `starrailexpress:the_fool` | 让普通角色与鹈鹕靠近便签，测试第12/13名加入 | 核对成员上限、发光和秘密名单可见性 | [info.screen.roleid.the_fool](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L371) |
| R165 | 亡语杀手 · `starrailexpress:the_insane_damned_paranoid_killer` | 开局10秒后装死、移动再解除 | 外部检查假尸与本体互斥及45秒冷却 | [info.screen.roleid.the_insane_damned_paranoid_killer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L373) |
| R166 | 小偷 · `starrailexpress:thief` | 切换三种模式，摸金目标分别持99/100金币 | 核对4格视线、扣款和模式提示 | [info.screen.roleid.thief](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L375) |
| R167 | 叛徒 · `starrailexpress:traitor` | 普通反叛者与恋人反叛者分别触发同一事件 | 核对转职条件与阵营更新 | [info.screen.roleid.traitor](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L377) |
| R168 | 设陷者 · `starrailexpress:trapper` | 比较绊线计数4/5及陷阱合计5/6 | 检查上限拒绝、队友过滤及残留模型 | [info.screen.roleid.trapper](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L379) |
| R169 | 亡灵之主 · `starrailexpress:undead_lord` | 总人数11/12分别召满后再触发感染 | 核对上限与感染判定分离，检查召唤归属 | [info.screen.roleid.undead_lord](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L381) |
| R170 | 退伍军人 · `starrailexpress:veteran` | 14格内外分别触发警戒，满足条件后重复一次 | 检查0.5秒扫描与单局限赠 | [info.screen.roleid.veteran](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L383) |

### star-rail-express-18

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R171 | 义警 · `starrailexpress:vigilante` | 开局和死亡各记录一次专属物品清单 | 双端核对掉落及拾取后的唯一性 | [info.screen.roleid.vigilante](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L385) |
| R172 | 变声怪杰 · `starrailexpress:voice_changer` | 5格内隔墙、无遮挡各标记一次，随后再标另一人 | 检查隐形标记、声源切换和多目标记录 | [info.screen.roleid.voice_changer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L387) |
| R173 | 巫毒师 · `starrailexpress:voodoo` | 在开局100秒和改绑15秒两条边界分别操作 | 检查旧对象解绑及秘标展示 | [info.screen.roleid.voodoo](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L389) |
| R174 | 秃鹫 · `starrailexpress:vulture` | 尝试普通尸体、已食用尸体和特殊假尸 | 核对俯身动作、吞食计数与3秒冷却 | [info.screen.roleid.vulture](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L391) |
| R175 | 咒术师 · `starrailexpress:warlock` | 同一直线上放两人并逐个遮挡，再尝试重复取同一人精魂 | 验证8格首个有效对象和单人限次 | [info.screen.roleid.warlock](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L393) |
| R176 | 观者 · `starrailexpress:watcher` | 打破初始护甲，切换姿态再回平静 | 核对护甲不补发、姿态图标和60秒冷却 | [info.screen.roleid.watcher](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L395) |
| R177 | 水鬼 · `starrailexpress:water_ghost` | 水中、露天降雨与有顶遮挡分别触发移动技能 | 比较位移、特效和结束姿势 | [info.screen.roleid.water_ghost](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L397) |
| R178 | 红尘客 · `starrailexpress:wayfarer` | 真凶存活和已经离场时分别接单，完整走完四阶段 | 核对钥匙、信件及阶段转换 | [info.screen.roleid.wayfarer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L399) |
| R179 | 风精灵 · `starrailexpress:wind_yaose` | 让30格内外玩家各自设置不同初始音量 | 记录各自衰减和恢复，播放请求不代替听感 | [info.screen.roleid.wind_yaose](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L401) |
| R180 | 巫师 · `starrailexpress:wizard` | 循环切换五种法术后返回首项 | 核对双形态、当前法术与第三人称手持 | [info.screen.roleid.wizard](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L403) |

### star-rail-express-19

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R181 | 冤魂 · `starrailexpress:wraith_assassin` | 让理智39/40/41的好人同时观察灵界和显形态 | 逐端核对模型、脚步、碰撞和能量 | [info.screen.roleid.wraith_assassin](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L405) |
| R182 | 作家 · `starrailexpress:writer` | 仅作家、作家与画家同场、其中一人出局分别测试 | 核对共鸣双方奖励及重复发放 | [info.screen.roleid.writer](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L407) |
| R183 | 幽露 · `starrailexpress:youlu` | 灵魂移动到48格边缘，分别主动返回和等待60秒 | 观察本体定身、灵魂相机及黑雾结束清理 | [info.screen.roleid.youlu](../../mods/star-rail-express/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L409) |

### habitrain-core-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R184 | 凶案替罪羊 · `habitrain_core:crime_scapegoat` | 4格内分别发生离线与真实死亡，在10秒内外触发觉醒条件 | 核对强制持物、转职排除池及100金币 | [info.screen.roleid.crime_scapegoat](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L93) |
| R185 | 玩偶裁缝 · `habitrain_core:doll_tailor` | 注视同一人分两段累计15秒，中途遮挡再换目标 | 核对图纸归属、7格边界和进度是否串人 | [info.screen.roleid.doll_tailor](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L908) |
| R186 | 无人机操控者 · `habitrain_core:drone_operator` | 测试48/72格信号边界及21%/20%电量，折叠后重放 | 对比FPV与外部悬停位置、挂载和相机恢复 | [info.screen.roleid.drone_operator](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L1225) |
| R187 | 卖花女 · `habitrain_core:flower_girl` | 目标静止4秒移动再站满5秒，另测已持花束者 | 核对50金币、落叶、仅本人60秒轮廓及转职回收 | [info.screen.roleid.flower_girl](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L97) |
| R188 | 傻子 · `habitrain_core:idiot` | 多名傻子同时投掷，分别逼近单人8和全场32上限 | 核对在途实体数、命中消失与0.5秒冷却 | [info.screen.roleid.idiot](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L929) |
| R189 | Mike · `habitrain_core:mike` | 399/400金币、6格内外分别改写，重复多轮 | 核对新职业属于启用池及旧技能卸载 | [info.screen.roleid.mike](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L125) |
| R190 | 默剧杀手 · `habitrain_core:mime_killer` | 8格内外分别触发默演，期间尝试移动和发言 | 核对10秒定身与语音恢复，旁人检查动作 | [info.screen.roleid.mime_killer](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L109) |
| R191 | 嫉妒·利维坦 · `habitrain_core:sin_envy` | 目标仅持排除物，再加入一件允许物放在副手 | 核对随机转移数量与两端物品守恒 | [info.screen.roleid.sin_envy](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L277) |
| R192 | 暴食·别西卜 · `habitrain_core:sin_gluttony` | 吃喝中断、完成及10秒内再次完成分别测试 | 核对左下角冷却、增益时长与重获效果 | [info.screen.roleid.sin_gluttony](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L299) |
| R193 | 贪婪·玛门 · `habitrain_core:sin_greed` | 记录不同阵营的正常收入，再让玛门退出对局和阵亡 | 核对20%税额及遗产分配，单列尾数 | [info.screen.roleid.sin_greed](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L288) |

### habitrain-core-02

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R194 | 色欲·阿斯蒙蒂斯 · `habitrain_core:sin_lust` | 同房和异房玩家同时打开背包，再让一名被魅惑者出局 | 对比各端词条、名单和透视隐私 | [info.screen.roleid.sin_lust](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L303) |
| R195 | 傲慢·路西法 · `habitrain_core:sin_pride` | 让半径8格内其他存活者从2增至3，再触发破防 | 核对发光接收者、免疫状态及破防结束 | [info.screen.roleid.sin_pride](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L272) |
| R196 | 懒惰·贝露菲格露 · `habitrain_core:sin_sloth` | 让5格内外玩家各带不同任务，完成睡觉前后尝试刷新 | 核对任务覆盖、锁定解除及30秒冷却 | [info.screen.roleid.sin_sloth](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L307) |
| R197 | 暴怒·撒旦 · `habitrain_core:sin_wrath` | 先后让不同阵营队友出局，累计到第4点 | 核对速度与急迫上限III和狂暴起止 | [info.screen.roleid.sin_wrath](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L281) |
| R198 | 异蛇 · `habitrain_core:snake_fruit` | 同时打开目标与旁人商店，触发10秒跳价并中途购买 | 逐秒记录展示价、成交价与恢复范围 | [info.screen.roleid.snake_fruit](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L114) |
| R199 | 捷风 · `habitrain_core:swift_wind` | 普通与潜行按键各一次，比较一次和连续两次成功事件 | 核对位移、烟雾边缘及逐风冷却变化 | [info.screen.roleid.swift_wind](../../mods/habitrain-core/src/main/resources/assets/habitrain_core/lang/zh_cn.json#L102) |

### habi-role-port-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R200 | 钓鱼佬 · `habi_role_port:angler` | 三档钓竿分别提前收线与浮漂下沉后收线 | 按档核对奖池、耐久和浮漂消失 | [info.screen.roleid.angler](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L57) |
| R201 | 蚁人 · `habi_role_port:ant_man` | 切换两种模式，对8格内外玩家和自己分别测量 | 验证1.35倍仅作用于范围内他人，缩小只作用本人 | [info.screen.roleid.ant_man](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L59) |
| R202 | 血仆 · `habi_role_port:blood_servant` | 转化前记录余额与背包，转化后检查装备再触发代偿 | 核对清包保钱、5秒发光及阵营识别 | [info.screen.roleid.blood_servant](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L61) |
| R203 | 黑警 · `habi_role_port:corrupt_cop` | 首次购买后切换附件状态，比较两名观察者的事件与画面 | 核对声音、视觉隐藏、常驻归属和商店限购 | [info.screen.roleid.corrupt_cop](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L63) |
| R204 | 梦者 · `habi_role_port:dreamer` | 首次购入随机护盾，测试仍有自身护盾和护盾耗尽两组 | 核对保护对象、传送位置与每次成为梦者限购 | [info.screen.roleid.dreamer](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L65) |
| R205 | 瞬杀师 · `habi_role_port:instant_killer` | 49/50金币分别选头像，跟踪三次机会和后续补充 | 核对身后落点、面向、视角可控及10秒隐身 | [info.screen.roleid.instant_killer](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L67) |
| R206 | 绑匪 · `habi_role_port:kidnapper` | 3格边界分别用左右键触发，期间切视角并中止 | 双端核对黑屏、跟随、操作限制及恢复 | [info.screen.roleid.kidnapper](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L69) |
| R207 | 静语者 · `habi_role_port:port_silencer` | 3格内标记后拉远，用按键与头像分别走第二段 | 核对蓝框、30秒起算点及目标提前失效重置 | [info.screen.roleid.port_silencer](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L71) |
| R208 | 暗卫 · `habi_role_port:shadow_guard` | 分别模拟白天、停电开始和结束 | 核对夜视、临时持物及回收，另查覆写20秒窗 | [info.screen.roleid.shadow_guard](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L73) |
| R209 | 饕餮 · `habi_role_port:taotie` | 同时吞入好人和中立，等待150/180秒并尝试切F5 | 对照强制视角、倒计时、阵营差异及语音分组 | [info.screen.roleid.taotie](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L75) |

### habi-role-port-02

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R210 | 德古拉 · `habi_role_port:vampire` | 14/15/16人局清点绑定关系，再尝试第三名眷属和范海辛 | 记录3秒定身、原物品清空、保留金币和转化例外 | [info.screen.roleid.vampire](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L77) |
| R211 | 范海辛 · `habi_role_port:werewolf` | 100格内外及隔墙标记，5秒后换人 | 棕色轮廓仅本人可见，同一时刻只有一个且30秒清理 | [info.screen.roleid.werewolf](../../mods/habi-role-port/src/main/resources/assets/habi_role_port/lang/zh_cn.json#L79) |

### train-double-kghua-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R212 | 西部牛仔 · `western_cowboy:cowboy` | 199/200金币、18格边缘分别发起，再在对决中触发会议 | 检查背对背站位、3秒倒计时、复原及费用冷却返还 | [info.screen.roleid.western_cowboy](../../mods/train-double-kghua/src/main/resources/assets/western_cowboy/lang/zh_cn.json#L26) |
| R213 | 对决者 · `western_cowboy:killer_duelist` | 从杀手阵营进入临时对决，再由特殊事件打断 | 实测临时ID，核对原身份、物品和相机恢复 | [info.screen.roleid.killer_duelist](../../mods/train-double-kghua/src/main/resources/assets/western_cowboy/lang/zh_cn.json#L53) |
| R214 | 对决者 · `western_cowboy:neutral_duelist` | 从中立阵营进入对决，等待35秒无胜者结束 | 与另一同名身份分列，核对原阵营和状态还原 | [info.screen.roleid.neutral_duelist](../../mods/train-double-kghua/src/main/resources/assets/western_cowboy/lang/zh_cn.json#L58) |
| R215 | 连环杀手 · `western_cowboy:vengeance_agent` | 购买委托前后尝试查看目标背包，比较非委托人 | 记录双目标紫框和背包读取权限 | [role.huarolemods.vengeance_agent.description](../../mods/train-double-kghua/src/main/resources/assets/huarolemods/lang/zh_cn.json#L3) |
| R216 | 监守者 · `western_cowboy:warden` | 在10和20格边界发声，另测尖啸体愤怒299/300 | 区分轮廓与波纹，低值仅本人升起，高值全场运镜 | [role.western_cowboy.warden.description](../../mods/train-double-kghua/src/main/resources/assets/western_cowboy/lang/zh_cn.json#L86) |

### vanilla-override-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R217 | 乘务员 · `vanilla_override:attendant` | 让受黑暗及失明影响的玩家位于5格内外再开灯 | 核对净化、30秒夜视及原开灯效果 | [rolebook.vanilla_override.attendant.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L54) |
| R218 | 红海军 · `vanilla_override:better_vigilante` | 让好人存活数跨过最后防线门槛，保持条件多秒 | 核查觉醒音乐触发次数和原版效果 | [rolebook.vanilla_override.better_vigilante.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L58) |
| R219 | 仇杀客 · `vanilla_override:blood_feudist` | 分别记录第2/3/4/5/6次有效事件，加入自杀对照 | 核对首次额外150、进度上限5及大厅无残留 | [rolebook.vanilla_override.blood_feudist.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L62) |
| R220 | 苦力怕 · `vanilla_override:creeper` | 对照主动与被动引燃，检查额外75金币分支 | 核对变色、3秒保护和最终效果范围 | [rolebook.vanilla_override.creeper.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L66) |
| R221 | 滞时鬼 · `vanilla_override:delayer` | 标记后触发15秒延迟结算，中途改绑、换职或掉线 | 核对原债务持续、HUD仅本人可见及85秒加时只触发一次 | [rolebook.vanilla_override.delayer.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L70) |
| R222 | 小镇做题家 · `vanilla_override:exampler` | 连续积到第3点失败能量，分别模拟购买失败和成功 | 核对能量归零和票券只在成功时消耗 | [rolebook.vanilla_override.exampler.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L74) |
| R223 | 刽子手 · `vanilla_override:executioner` | 4/5金币重新选目标，比较普通及疯魔状态下不同目标 | 核对奖励下限150及活动结束物品清理 | [rolebook.vanilla_override.executioner.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L78) |
| R224 | 赌徒 · `vanilla_override:gambler` | 399/400金币各试一次购买原500金币商品 | 对照实际扣款、展示新价与原回调 | [rolebook.vanilla_override.gambler.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L82) |
| R225 | 故障机器人 · `vanilla_override:glitch_robot` | 将眼镜交给非机器人佩戴后再脱下 | 对比两端头部模型和黑暗、失明净化归属 | [rolebook.vanilla_override.glitch_robot.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L86) |
| R226 | 雇佣兵 · `vanilla_override:mercenary` | 分别由本人、第三人完成委托及雇主提前出局 | 核对冷却、缓慢、契约物品回收及任务归属 | [rolebook.vanilla_override.mercenary.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L90) |

### vanilla-override-02

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R227 | 忍者 · `vanilla_override:ninja` | 两名忍者错时熄灯，对照同维度与其他维度 | 核对10秒持续、个人45秒冷却和单次扣除 | [rolebook.vanilla_override.ninja.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L94) |
| R228 | 老人 · `vanilla_override:oldman` | 轮椅购买成功和失败分别留样，满包时检查奖励落点 | 记录抽奖样本量、载具骑姿与回合清理 | [rolebook.vanilla_override.oldman.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L98) |
| R229 | 巡警 · `vanilla_override:patroller` | 余额274/275分别购买原325金币商品 | 核对显示价、交付及原版觉醒仍可用 | [rolebook.vanilla_override.patroller.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L102) |
| R230 | 暗卫 · `vanilla_override:shadow_guard` | 分别由黑暗、失明触发，中途提前恢复照明 | 逐秒检查20秒窗口与原版停电描述差异 | [rolebook.vanilla_override.shadow_guard.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L106) |
| R231 | 潜行者 · `vanilla_override:stalker` | 分阶段切换普通和疯魔状态，修改突进绑定再向上或向下使用 | 核对40/35 tick、主副手姿势及短暂隐身 | [rolebook.vanilla_override.stalker.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L110) |
| R232 | 亡灵之主 · `vanilla_override:undead_lord` | 场内只有他人亡灵、过期亡灵和本人有效亡灵分别召集 | 核对仅有效时扣10金币及半价最低1金币 | [rolebook.vanilla_override.undead_lord.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L114) |
| R233 | 风精灵 · `vanilla_override:wind_yaose` | 用249/250金币购买新增药水，记录45秒前后 | 外部核对隐身结束，不追加3分钟基底 | [rolebook.vanilla_override.wind_yaose.appendix](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/lang/zh_cn.json#L118) |

### cheese-role-pack-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R234 | 更好的悍匪 · `cheeserolepack:better_gangster` | 在同一测试场景分别切换杀手、杀手中立与平民观察端 | 只验证文案规定的游戏轮廓可见性、数量和返还账本 | [info.screen.roleid.better_gangster](../../mods/cheese-role-pack/src/main/resources/assets/cheeserolepack/lang/zh_cn.json#L38) |
| R235 | 格林 · `cheeserolepack:green` | SAN为69/70/71时尝试全场返回，再测29/30的被动 | 核对全员落点、理智扣减与每局限次 | [info.screen.roleid.green](../../mods/cheese-role-pack/src/main/resources/assets/cheeserolepack/lang/zh_cn.json#L4) |
| R236 | 肥宅 · `cheeserolepack:otaku` | 先完成2次锻炼，再比较吃喝任务第2/3次 | 核对巨化解除、滚动姿态、反弹和恢复 | [info.screen.roleid.otaku](../../mods/cheese-role-pack/src/main/resources/assets/cheeserolepack/lang/zh_cn.json#L87) |

### paths-role-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R237 | 赏金猎人 · `pathsrole:bounty_hunter` | 先确认接单，再分别以非目标和有效目标触发结算 | 核对目标身份、临时护盾清除与90秒冷却 | [role.pathsrole.bounty_hunter.detail](../../mods/paths-role/src/main/resources/assets/pathsrole/lang/zh_cn.json#L91) |
| R238 | 东方仗助 · `pathsrole:josuke` | 先证实存在吉良标记及静音，再按键清除；另测复活 | 双方确认标记消失、语音恢复及原职业 | [info.screen.roleid.pathsrole.josuke](../../mods/paths-role/src/main/resources/assets/pathsrole/lang/zh_cn.json#L277) |
| R239 | 吉良吉影 · `pathsrole:kira` | 分别达到3/7/12/15次门槛后标位置并真实触发回溯 | 核对血量、所有人房间落点、倒退30秒及独立5秒冷却 | [info.screen.roleid.kira](../../mods/paths-role/src/main/resources/assets/pathsrole/lang/zh_cn.json#L274) |
| R240 | 丰饶猪 · `pathsrole:pig` | 同一喂食者在30秒内外再喂，换人对照，再累计4次有效任务 | 核对每次5金币、猪皮层数与第五次破盾后的变形 | [info.screen.roleid.pathsrole.pig](../../mods/paths-role/src/main/resources/assets/pathsrole/lang/zh_cn.json#L353) |
| R241 | 均衡的巫女 · `pathsrole:reimu` | 分别让香火差1、阵营差1、巫女出局及三条件同时成立 | 核对死亡数动态目标和杀手视角品红色 | [info.screen.roleid.reimu](../../mods/paths-role/src/main/resources/assets/pathsrole/lang/zh_cn.json#L6) |
| R242 | 依神紫菀 · `pathsrole:shion` | 12/15人局分别在199/200和249/250负债结算 | 记录施舍、拒绝、超时与坐姿恢复 | [info.screen.roleid.shion](../../mods/paths-role/src/main/resources/assets/pathsrole/lang/zh_cn.json#L190) |

### qihai-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R243 | 安德森员工 · `qihai:anderson_employee` | 对警长注视不足3秒和满3秒，连续升级至第5级再尝试 | 核对三级开门资格和10秒扫描的1秒轮廓 | [info.screen.roleid.anderson_employee](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L2) |
| R244 | 安德森潜伏伪装机器人 · `qihai:anderson_lurking_disguise_robot` | 员工在场及离场时分别检查指挥权限，另测复制限制 | 核对接替顺序及不随猎鹰一同发光 | [info.screen.roleid.anderson_lurking_disguise_robot](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L5) |
| R245 | AR猎鹰“突击” · `qihai:ar_falcon_assault` | 启动猎鹰协议，让观察对象跨过25格边界 | 核对20秒透视、近距身份及120秒冷却 | [info.screen.roleid.ar_falcon_assault](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L8) |
| R246 | AR猎鹰“急袭” · `qihai:ar_falcon_blitz` | 激活后计时20秒再观察15秒 | 核对速度转缓慢、手持切换和入队发光次数 | [info.screen.roleid.ar_falcon_blitz](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L14) |
| R247 | AR猎鹰“死射” · `qihai:ar_falcon_deadshot` | 专注期间静止不足1秒、满1秒再移动 | 观察者分开核对身体隐身与手持物仍可见 | [info.screen.roleid.ar_falcon_deadshot](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L10) |
| R248 | AR猎鹰“侦查” · `qihai:ar_falcon_recon` | 侦查存活和出局分别观察，再开10秒高效骇入 | 区分猎鹰互见与全AR的25格透视 | [info.screen.roleid.ar_falcon_recon](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L16) |
| R249 | AR猎鹰“雷暴” · `qihai:ar_falcon_thunder` | 让机器人与普通单位同场，观察5秒蓄力前后 | 核对蓄力缓慢、范围定身豁免及解除 | [info.screen.roleid.ar_falcon_thunder](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L12) |
| R250 | 11商人 · `qihai:eleven_merchant` | 核查默认自然池，再从控制面板指派11商人 | 验证中立身份显示，机制待补充，禁止推定交易能力 | [info.screen.roleid.eleven_merchant](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L22) |
| R251 | 全球超自然联盟：特工 · `qihai:goc_agent` | 核查默认自然池，再尝试指派特工身份 | 验证中立身份及显示，机制待补充，先取运行证据 | [info.screen.roleid.goc_agent](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L19) |
| R252 | 最后的希望 · `qihai:last_hope` | 普通、水域与空中地图各复活一次，跨过150秒结束点 | 核对地图附加项、停电豁免、胜利延迟与恢复 | [info.screen.roleid.last_hope](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L25) |

### qihai-02

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R253 | 更老的设陷者 · `qihai:older_trapper` | 安全期前后放置，同格叠放，让两人一近一远进入 | 仅杀手看见黑圈叉，记录最近者5/10/15秒控制及跨局清理 | [info.screen.roleid.older_trapper](../../mods/qihai/src/main/resources/assets/role_modifier_intro/lang/zh_cn.json#L28) |

### bing-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R254 | 伊吹萃香 · `b_js:suika` | 切换大小形态，小体型饮酒后计时，再在大体型测试控制状态 | 核对2倍模型、2秒冲撞冷却和恢复，勿混用L1文案 | [info.screen.roleid.suika](../../mods/bing/src/main/resources/assets/b_js/lang/zh_cn.json#L4) |

### fengliang-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R255 | 更好的 Dream · `noellesroles:better_dream` | 对照未受伤与受伤目标，准星移开后脱战30秒 | 核对血条、恢复、喝酒后10秒隐身与限制 | [role.fengliang.better_dream.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L41) |
| R256 | 清洁工 · `noellesroles:corpse_cleaner` | 读条第3秒前分别松手、移动、受伤、切物，再完整清理 | 核对耐久只在完成时扣1和尸体白转灰 | [role.fengliang.cleaner.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L118) |
| R257 | 棉花管理员 · `noellesroles:cotton_admin` | 同目标10秒内重复，再换人及换栓绳 | 区分伤害和效果冷却，核对单根100金币上限 | [role.fengliang.cotton_admin.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L50) |
| R258 | 棉花搬运工 · `noellesroles:cotton_carrier` | 交替受伤和进食叠到第6次 | 检查速度V封顶和每次刷新10秒 | [role.fengliang.cotton_carrier.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L66) |
| R259 | 胆小鬼 · `noellesroles:coward` | 持械与空手邻居分开及同时靠近，再进入镇静期 | 核对本人FOV、理智变化和外部模型是否异常抖动 | [role.fengliang.coward.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L75) |
| R260 | 冰淇莉 · `noellesroles:ice_cream_li` | 购买时在4格内外站人，再分别吃完 | 核对发放对象、效果互斥和对应时长 | [role.fengliang.ice_cream_li.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L35) |
| R261 | King · `noellesroles:king` | 8格内连续产生两次死亡，另测范围外 | 核对3秒缓慢III转7秒I、刷新及8次心跳 | [role.fengliang.king.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L18) |
| R262 | 养菇人 · `noellesroles:mushroom_grower` | 在冒险模式种植，分别于第14/15/29/30秒检查 | 双端对照生长模型和成熟采收 | [role.fengliang.mushroom_grower.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L159) |
| R263 | 修女 · `noellesroles:nun` | 4格内选人祷告，随后由目标与修女先后完成任务 | 核对每秒2%恢复、自身双耗及50金币转移 | [role.fengliang.nun.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L8) |
| R264 | 表演者 · `noellesroles:performer` | 录制移动和开门，分别提前结束与到30秒，播放中换皮肤 | 将原轨迹与皮套同帧比较，本次播放皮肤保持不变 | [role.fengliang.performer.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L71) |

### fengliang-02

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R265 | 旱冰运动员 · `noellesroles:roller_skater` | 在不同地面加速，普通与轻灵状态分别碰撞 | 核对3.6格突进、双方2秒眩晕和轻灵豁免 | [role.fengliang.roller_skater.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L140) |
| R266 | 静默猎手 · `noellesroles:silent_hunter` | 分别穿过1人和2人，重复经过同一人作对照 | 核对8格轨迹和60秒冷却减半条件 | [role.fengliang.silent_hunter.description](../../mods/fengliang/src/main/resources/assets/fengliang/lang/zh_cn.json#L56) |

### xiaoyu-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R267 | 长虹仙 · `xiaoyu:changhong_xian` | 前两次与第3次转轮后尝试觉醒，光环期间移动越过5格 | 核对全场5秒高亮、全员钟声和昼夜恢复时刻 | [info.screen.roleid.changhong_xian](../../mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json#L74) |
| R268 | 高小弟 · `xiaoyu:gao_xiaodi` | 开启观测窗后分别无人死亡、他人死亡和自己死亡 | 核对30秒内全局回溯、相机还原和冷却分支 | [info.screen.roleid.gao_xiaodi](../../mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json#L76) |
| R269 | 荒 · `xiaoyu:huang` | 99/100金币、平民与警长尸体、第三次尝试分别测 | 保留原职业，核对阵营、全场通报、结算和回放 | [info.screen.roleid.huang](../../mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json#L78) |
| R270 | 倒戈者 · `xiaoyu:huang_thrall` | 正常由荒复活与旧存档直接载入分成两组 | 正常流程不生成旧身份，兼容路径独立验收 | [info.screen.roleid.huang_thrall](../../mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json#L80) |
| R271 | 酒狐 · `xiaoyu:jiuhu` | 未投喂者和投喂者分别认主，好感2/3/5级，主人离线与死亡分测 | 核对狐耳尾和头部、棋盘、墓碑、复活代价及主人联动 | [info.screen.roleid.jiuhu](../../mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json#L82) |
| R272 | 太渊上卿 · `xiaoyu:taiyuan_shangqing` | 2格边界连续标记4人，在两名宿主间切换后主动脱离 | F5与旁人同步录制，检查镜头不卡头及15秒里世界 | [info.screen.roleid.taiyuan_shangqing](../../mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json#L84) |
| R273 | 妖姬 · `xiaoyu:yaoji` | 第二名妖姬在变形第19秒重施，另测变形中死亡 | 模型重随机、20秒计时重置，恢复时无叠模和禁用残留 | [info.screen.roleid.yaoji](../../mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json#L86) |
| R274 | 游魂 · `xiaoyu:youhun` | 第25秒前后分别尝试附身活人或尸体，第29秒打断后再测完整30秒 | 核对夺舍倒计时、宿主模型、视角和物品重复 | [info.screen.roleid.youhun](../../mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json#L88) |

### tulpa-addon-01

| 编号 | 角色与目录 ID | 操作与对照组 | 检查重点 | 中文资源 |
|---|---|---|---|---|
| R275 | 小小恶魔 · `tulpaaddon:devil` | 总人数8/9分别让签约和未签约玩家死亡 | 核对向下取整门槛2/3及随胜方结算 | [info.screen.roleid.devil](../../mods/tulpa-addon/src/main/resources/assets/tulpaaddon/lang/zh_cn.json#L12) |
| R276 | 图帕 · `tulpaaddon:tulpa` | 绑定者用信前后及同局再次用信 | 观察隐身与碰撞同时恢复，职业只转换一次 | [info.screen.roleid.tulpa](../../mods/tulpa-addon/src/main/resources/assets/tulpaaddon/lang/zh_cn.json#L14) |

## 修饰符联动

详细说明与来源在工作簿“修饰符”页。先在无词条的同一角色上建立对照。

| 编号 | 词条 | 模组与键名 | 额外测试 |
|---|---|---|---|
| M01 | 恋人 | `starrailexpress` · `lovers` | 跨阵营绑定一对，死亡和只剩两人分别结算，观察连锁与名单 |
| M02 | 486 | `starrailexpress` · `re0_486` | 检查持有者界面是否隐藏，比较死亡前后时间轴与简述，记录实际回溯 |
| M03 | 难民 | `starrailexpress` · `refugee` | 第119/120秒检查是否转为亡命徒，再查跨局清理 |
| M04 | 矮小 | `starrailexpress` · `tiny` | 同皮肤平民并排，测头顶高度、视点与饰品锚点 |
| M05 | 高大 | `starrailexpress` · `tall` | 同皮肤平民并排，检查头顶、低门与相机裁切 |
| M06 | 轻灵 | `starrailexpress` · `feather` | 与旱冰运动员组合，比较穿过玩家时有无双人眩晕 |
| M07 | 富豪 | `starrailexpress` · `magnate` | 连续两个60秒窗口将额外25与普通工资分账 |
| M08 | 任务大师 | `starrailexpress` · `taskmaster` | 三阵营各完成相同任务，比较有无词条的净收益 |
| M09 | Jeb_ | `starrailexpress` · `jeb_` | 第三方每5秒取帧，检查名牌隐藏和皮肤更换，退出重进再看 |
| M10 | 过敏患者 | `starrailexpress` · `allergist` | 分开统计吃喝各分支，免疫出现后连续触发两次相关状态 |
| M11 | 诅咒 | `starrailexpress` · `cursed` | 记录30秒效果后让持有者死亡，核对转移对象及计时器 |
| M12 | 隐秘 | `starrailexpress` · `secretive` | 验尸角色和普通角色各观察同一具尸体，检查信息泄露 |
| M13 | 侠客 | `starrailexpress` · `knight` | 明暗交替多轮，对比传送落点与客户端位置 |
| M14 | 黑白 | `starrailexpress` · `black_white` | 获得词条前后比对职业ID，并转入黑白三阶段用例 |
| M15 | 烫手的山芋 | `starrailexpress` · `tnt_tagged` | 在专属模式移交持有权，检查旧标记消除和新标记唯一 |
| M16 | 双重人格 | `starrailexpress` · `split_personality` | 第59秒主动换人，对照自然切换，核对控制权、皮肤和收音者 |
| M17 | 远征队 | `starrailexpress` · `expedition` | 存活好人从3减至2，比较平民与非平民是否转为红海军 |
| M18 | 矫健 | `starrailexpress` · `vigorous` | 同路线耗尽体力，比较上限和非冲刺恢复曲线 |
| M19 | 不屈 | `starrailexpress` · `unyielding` | 先检查词条隐藏，再分阵营验证首次和再次保护 |
| M20 | 偏执 | `starrailexpress` · `paranoid` | 本人和旁人对齐声音事件时间，检查是否误播给旁人 |
| M21 | 内向 | `starrailexpress` · `introverted` | 5格内0/1/2/3人分别计量同一时长的理智变化 |
| M22 | 纳税 | `starrailexpress` · `taxed` | 对照击杀、被动收入与其他收入，分别计算实际扣减 |
| M23 | 饥渴 | `starrailexpress` · `hungry` | 从食物盘和饮料盘各取第1/2/3份，再换盘比较计数 |
| M24 | 沙哑 | `starrailexpress` · `hoarse` | 两真实语音端对比同一语句，无法听音则保留待核 |
| M25 | 回光返照 | `starrailexpress` · `last_gasp` | 在3秒窗口内逐一尝试移动和操作，再测两项排除事件 |
| M26 | 起义军 | `starrailexpress` · `rebel` | 平民同阵营触发转职，比较恋人状态和叛徒文案 |
| M27 | 绝境信徒 | `starrailexpress` · `desperate_faith` | 存活杀手由2降至1，重复观察奖励与持续效果是否重复发放 |
| M28 | 鬼祟 | `starrailexpress` · `sneaky` | 8格内有人和无人时让敌对方开本能，对比轮廓 |
| M29 | 黄油手 | `starrailexpress` · `butter_fingers` | 多轮记录实际冷却偏移与分支，基准角色使用同一配置 |
| M30 | 强壮 | `starrailexpress` · `strong` | 同源同方向击退，比较属性值与实际位移，排除地形差异 |
| M31 | 夜猫子 | `starrailexpress` · `night_owl` | 分别施加黑暗、失明和同时施加，录本人视野与效果列表 |
| M32 | 慷慨 | `starrailexpress` · `generous` | 第89秒交换最近者位置，核对90秒实际收款人 |
| M33 | 勇敢 | `starrailexpress` · `brave` | 低理智与接近上限分别停电，记录回复量及上限 |
| M34 | 工作狂 | `starrailexpress` · `workaholic` | 与无词条对照同任务的完成至刷新间隔，区分速率和耗时 |
| M35 | 大胃王 | `starrailexpress` · `big_eater` | 等待90秒再分阵营进食，分开记录苹果、理智和金币 |
| M36 | 狂躁症 | `starrailexpress` · `manic` | 11格内同人重复与4名不同玩家完成任务，对比乱码和累计 |
| M37 | 晕血症 | `starrailexpress` · `hemophobia` | 视线内与被墙遮挡两组，核对2秒状态和复原 |
| M38 | 素食主义者 | `starrailexpress` · `vegetarian` | 肉食和非肉食各一次，比较2秒内状态与图标 |
| M39 | 侏儒 | `starrailexpress` · `dwarf` | 测量缩小后外观和视点，实走一格高通道确认通行限制 |
| M40 | 敛财 | `starrailexpress` · `money_grubber` | 固定初始余额，分离常规赏金和40%扣款，记录取整 |
| M41 | 吝啬 | `starrailexpress` · `stingy` | 原价和非整除价格分别交易，另试失败购买，观察返还 |
| M42 | 腐化 | `starrailexpress` · `corrupted` | 死亡帧及重入渲染范围各看一次，确保仅一个骷髅模型 |
| M43 | 柔韧 | `starrailexpress` · `flexible` | 同路程潜行比较耗时，再站立移动排除基础速度变化 |
| M44 | 反牛顿 | `starrailexpress` · `anti_newton` | 同高度起跳逐帧比较落地时间与重力属性 |
| M45 | 谦卑 | `habitrain_core` · `virtue_humility` | 近处、远处玩家同时录制任务完成提示，排除全服播报 |
| M46 | 宽容 | `habitrain_core` · `virtue_mercy` | 己方首次和再次触发，核对免死消耗与职业池限制 |
| M47 | 耐心 | `habitrain_core` · `virtue_patience` | 交互、纯等待、自动完成分测，检查与勤勉互斥 |
| M48 | 勤勉 | `habitrain_core` · `virtue_diligence` | 与无词条按同任务对时，确认只缩短有效交互，排除与耐心共存 |
| M49 | 节制 | `habitrain_core` · `virtue_temperance` | 两人交叉复购同商品直至半价，再换商品、换局核对重置 |
| M50 | 贞洁 | `habitrain_core` · `virtue_chastity` | 对照登记中毒和明确例外，分别核对状态与结算 |
| M51 | 魅惑 | `habitrain_core` · `lust_charmed` | 切换被选玩家，核对馈赠上限150和不同端的轮廓 |
| M52 | 脑震荡 | `habi_role_port` · `concussion` | 在60秒倒地与120秒静语节点各录一帧，检查假尸、职业和清包 |
| M53 | 起义军 | `habi_role_port` · `insurgent` | 平民和警长分别触发，3秒后核对房间、身份及原物品 |
| M54 | 替罪 | `western_cowboy` · `scapegoat` | 多轮记下原目标与实际出局者，标明样本量，未触发不能判失败 |
| M55 | 储能 | `western_cowboy` · `energy_storage` | 检查余额显示、购物、偷取及寄信四条路径 |
| M56 | 招灾 | `western_cowboy` · `disaster` | 死亡前后同一时刻对比两端天气 |
| M57 | 强运 | `western_cowboy` · `fortune` | 同一收入源有无词条对比，含不能整除的金额 |
| M58 | 忘忧 | `western_cowboy` · `oblivion` | 让理智逐步下降，分别检查视野黑暗与角色物品错乱 |
| M59 | 因果 | `western_cowboy` · `karma` | 先后产生不同死因，持有者死亡后复查历史死因 |
| M60 | 巨化 | `western_cowboy` · `gigantism` | 换局重复取样，比较双端放大部位和饰品附着 |
| M61 | 灵闻 | `western_cowboy` · `spirit_sense` | 本人、他人成功释放与冷却拒绝分别计数提示 |
| M62 | 缄默 | `western_cowboy` · `silence` | 双向测试8格内外语音，另开对讲机作对照 |
| M63 | 爆闪 | `western_cowboy` · `flash_death` | 两端同步录制死亡前后数帧，确认闪光接收方和消失时刻 |
| M64 | 均衡巫女的诅咒 | `pathsrole` · `reimu_curse` | 触发诅咒后核对移速和画面，跨局检查还原 |
| M65 | 贫穷神的诅咒 | `pathsrole` · `shion_curse` | 记录诅咒获得者、可见提示与下一局清除，不推定未写数值 |
| M66 | 最后的希望？ | `qihai` · `last_hope_question` | 检查独占隐藏、死亡90秒及其他胜利条件抢先满足时的结果 |
| M67 | 酗酒 | `noellesroles` · `alcoholism` | 连续完成1/2/3次喝酒任务，核对加成和缓慢持续3/6/9秒 |
| M68 | 健忘症 | `noellesroles` · `amnesia` | 第89/90/91秒核对任务替换，期间尝试提交旧任务 |
| M69 | 雨爱 | `noellesroles` · `yuai` | 只剩本人时记录胜负与提示，文案是疑问句，先核实规则 |
| M70 | 剥壳 | `tulpaaddon` · `peeler` | 同一动作比较目标有盾和无盾时的冷却变化 |

## 外观联动

| 编号 | 模组 | 操作与对照组 | 检查重点 |
|---|---|---|---|
| C01 | `habitrain-lottery` | 使用测试账号已解锁外观，在角色技能前后切换装备、重连并换局 | 比对装扮选择、本人F5和观察端实际显示，确认技能恢复后不丢失或串用他人外观。 |
| C02 | `habitrain-skins` | 酒狐、蚁人分别穿戴弹簧帽和路障锥，转头、奔跑、缩放和复原 | 绿苹果随弹簧运动，路障锥随头转动。特殊形态是否隐藏先核实设计，再查漂浮、双帽和残留。 |
| C03 | `pifu-mod` | 戴橡果帽或外星触角，测试妖姬变形、图帕隐身转实体及表演者回放 | 对照无帽组，重点检查外观泄露隐身位置、穿模、模型恢复及同屏串皮肤。 |
