# 第 1 批角色 QA 报告 · `xiaoyu`（8）与 `tulpaaddon`（2）

> [进度核查](README.md) · 下文的「全项通过」和「100%」仅指本批已执行的剧本和画面检查点。文案中的生成条件、次数边界、结算等仍需逐项核对。

- **测试范围**：`mods/xiaoyu`（`xiaoyu`，8 角色 + `jiuhu_full` 完整链路）与 `mods/tulpa-addon`（`tulpaaddon`，2 角色）
- **实机运行基线**：`agent-qa` 单机集成服务端 `AuditWorld`（`integrated_server=true`, `mock=false`, `simulated_packages=false`），运行时包为 `star_rail_express-5.0.0.jar`、`habitrain_core-2.1.2.jar`、`xiaoyu-1.1.0.jar`、`TulpaAddon-1.0.0.jar`、`fabric-api-0.116.13+1.21.1.jar`、`fabric-carpet-1.21-1.4.147+v240613.jar`
- **逐批实机批次**：`batch01_live_v2`、`batch01_live_v3`、`batch01_live_v4`、`batch01_live_v5`、`batch01_live_v6`、`batch01_jiuhu_full_v2`

## 总览表

| 角色 ID | 中文名 | 实机批次 | 自动化结论 | 视觉/人工复核 | 重置清理 (`clean`) | 核心结论与主要问题 |
| --- | --- | --- | :---: | :---: | :---: | --- |
| `xiaoyu:changhong_xian` | 长虹仙 | `batch01_live_v5` | `fail` | `fail` | `true` | **P1 真 Bug**：觉醒切白昼即刻被切回黑夜（`s062`）；时钟 HUD 与停电横幅重叠 |
| `xiaoyu:gao_xiaodi` | 高小弟 | `batch01_live_v6` | `pass` | `fail` | `true` | **视觉 Bug**：三真剑冷却百分比与手持名/体力条重叠；核心回溯、万法符、三真剑均通过 |
| `xiaoyu:huang` | 荒 | `batch01_live_v3` | `pass` | `pass` | `true` | **全项通过**：缺金币拦截、100 金币拉人转杀手侧、通告横幅、保留医生商店均正常 |
| `xiaoyu:huang_thrall` | 倒戈者 | `batch01_live_v2` | `pass` | `pass` | `true` | **全项通过**：继承之力施放与 `LEFT_ALT` 杀手直觉高亮均正常 |
| `xiaoyu:jiuhu` | 酒狐 | `batch01_live_v2` + `batch01_jiuhu_full_v2` | `pass` / `pass` | `pass` / `fail` | `true` | **基础通过 / 完整剧本暴露 UI 与文案不符**：好感度与苹果提示文字重叠、左侧档案卡裁切、主人死后不跟随死亡、复活扣 SAN 为 `8/9` 非“九成” |
| `xiaoyu:taiyuan_shangqing` | 太渊上卿 | `batch01_live_v6` | `pass` | `fail` | `true` | **多项 HUD/视觉/文案 Bug**：里世界与游魂行动栏与倒计时重叠、脱离附身后镜头卡宿主头模、日志错写 `15 秒`、实际标记距离 `3.0` 格非 `2` 格 |
| `xiaoyu:yaoji` | 妖姬 | `batch01_live_v2` | `pass` | `pass` | `true` | **全项通过**：动物变形/禁用道具、黑雾免疫近身刀杀、妖姬领域（150 金币）均正常 |
| `xiaoyu:youhun` | 游魂 | `batch01_live_v2` | `fail` | `fail` | `true` | **P1 真 Bug**：夺舍给 **2 把刀** + 残余 **100 金币**（`s028`/`s030`）；附身 30 秒 HUD 提前约 5 秒消失 |
| `tulpaaddon:devil` | 小小恶魔 | `batch01_live_v5` | `pass` | `pass` | `true` | **全项通过**：自签拦截、简易长矛击杀得金币、恶魔契约界面与灵魂计数 HUD 均正常 |
| `tulpaaddon:tulpa` | 图帕 | `batch01_live_v4` | `needs_review` | `pass` | `true` | 人工复核通过，自动化请求了图帕不提供的 `owner` 字段 |

---

## 一、`mods/xiaoyu`（8 角色）

### 1. `xiaoyu:changhong_xian`（长虹仙）

- **实机证据**：`batch01_live_v5`（`requests=102`, `frames=38`, `audio_events=246`, `clean=true`）
- **中文核心文案**（`mods/xiaoyu/src/main/resources/assets/xiaoyu/lang/zh_cn.json` `info.screen.roleid.changhong_xian`）：
  - 常驻跳跃提升 I（【被动·鱼跃龙门】）
  - G 键，冷却 80 秒：唤钟声、10 秒转轮光环点亮 5 格内玩家 5 秒（全场可见）、凝唤 1 根仙弓灵矢；累计 3 次解锁【长虹贯日】；转轮后 20 秒内若黑灯阵亡，全体清失明/黑暗并夜视 5 秒（【技能·日月转轮】）
  - 潜行 + G 键：20 格内全员绿色描边透视 10 秒（仅自身可见）+ 3 秒速度 III + 自身清失明/黑暗与夜视 5 秒 + 天色切白昼并于 10 秒后回黑夜（【觉醒·长虹贯日】）
  - 仙弓灵矢：长虹弓射出，命中/落地炸开 3×3×3 玄光致死，5×5×5 活体向外击飞 2 格
  - 商店：毒箭（75 金币，误杀平民反噬）、加强版长虹弓（600 金币，力量 III / 多重射击 / 冲击 II）
- **功能核对与实机结果**：
  1. `日月转轮`（`s032`）：顶部太极时钟、全员钟声事件、5 格内玩家点亮与仙弓灵矢凝唤（1->3 发）均正常。
  2. `长虹贯日`（`s060`/`s062`/`s068`）：**失败**。释放觉醒时速度 III、自身夜视、玩家绿描边正常，但天色未能保持 10 秒白昼。
  3. 仙弓灵矢与黑灯死亡被动（`s075`/`s092`）：命中击杀 `QaPeer2` 正常（灵矢 `3 -> 2`），黑灯下阵亡后正确写入 `BlackoutDeathHandled=1` 并触发全体夜视/破暗。
- **已确认 Bug / 视觉问题**：
  - **[P1 功能 Bug] 觉醒【长虹贯日】白昼 1 tick 闪回黑夜**：`mods/xiaoyu/src/main/java/net/xiaoyu/addon/role/action/AddonSkills.java` L368-L378 使用 `level.getServer().tell(new TickTask(tickCount + 200, ...))` 调度 200 tick 后切回黑夜，但 `MinecraftServer` 在同一主循环中只要 `haveTime()` 为真就会立即出队执行 `TickTask`（`TickTask` 的 tick 参数仅用于排序门槛过滤外层队列前的常规任务比较，并不阻塞 `tell` 任务到点等待），导致白昼几乎当帧退回日落/黑夜。**实机证明**：`s060` 刚释放时 `frames/awaken_and_bow/000003.png`（`t581`）出现白昼并显示 `长虹将至` 标题，随即 `000006-000008.png` 与 `shots/s068_awaken_day.png`（`t615`）退为暮色黑夜，`s062`（`t589`）探针直接测得 `day_time=13000`（`time_of_day="NIGHT"`）。
  - **[UI 重叠 Bug] 时钟 HUD 与停电横幅重叠**：`frames/moon_sun/000007.png`（`s038`, `t507`）中，顶部居中的【日月转轮】太极时钟与原版停电警示横幅（`车厢配电中断`）发生位置碰撞。

---

### 2. `xiaoyu:gao_xiaodi`（高小弟）

- **实机证据**：`batch01_live_v6`（`requests=135`, `frames=96`, `audio_events=473`, `clean=true`）
- **中文核心文案**（`zh_cn.json` `info.screen.roleid.gao_xiaodi`）：
  - 与荒同场生成（警长阵营死对头），开局自带【三真剑】左键秒杀、误杀平民自殒
  - 【假世真界】：G 开启 30 秒观测窗；无人死进 60 秒冷却，有人死回溯至开启瞬间并进 450 秒冷却，无特效
  - 【万法符】：商店 150 金币/张、背包最多同时 3 张；右键非警长平民 60% 复制（失败不扣符进 30 秒冷却），复制符不堆叠、写明目标与职业、释放后所有已写符共享原职业冷却（多为 90 秒）、用完销毁；可复制列表共 19 职业
- **功能核对与实机结果**：
  1. `假世真界` 未触发（`s026` + `frames/false_realm_untriggered/000000-000059.png`）：持续 30 秒（`t495-t1083`），超时后归零进冷却。
  2. `假世真界` 触发回溯（`s038`-`s041`）：`QaKiller` 击杀 `QaPeer` 后，白色双边框回溯画面生效，`QaPeer` 复活回归、`self` 坐标还原至 `[0,-60,0]`，`FalseRealmCooldownUntil` 正常写入 450 秒长冷却。
  3. `万法符`（`s046`-`s109`, `game.log` L947-951）：商店第 4 次购买被拦截并提示最多带 3 张（`s053`）；`s058` 复制 `QaPeer`（`noellesroles:accountant`）进槽位 2、`s072` 复制 `QaPeer2`（`th_redhouse:maid_sakuya`）进槽位 3，重复复制均正确拦截；`s087` 释放会计符（+100 金币、`294 -> 394`）并触发 90 秒冷却（导致 `s091` 连续点女仆符被冷却拦下，`slot 3` 未消耗）。
  4. `三真剑`（`s103`）：左键秒杀 `QaKiller` 正常进入 20 秒武器冷却。
- **已确认视觉问题**：
  - **[UI 重叠 Bug] 三真剑冷却百分比遮挡物品名与体力条**：`shots/s107_sanzhen_kill.png`（`t1476`）、`shots/s115_after.png`（`t1507`）与 `frames/sanzhen_sword/000002-000003.png`（`t1472-t1480`）显示，红框冷却百分比数字（`97%`/`96%`/`89%`）直接叠压在快捷栏上方手持物品提示文字 `三真剑` 与金色冲刺能量条上缘上，`20`/`18` 秒数压在槽位 1 上方，导致 `manual_verdict: "fail"`。

---

### 3. `xiaoyu:huang`（荒）

- **实机证据**：`batch01_live_v3`（`requests=58`, `frames=8`, `audio_events=145`, `clean=true`）
- **中文核心文案**（`zh_cn.json` `info.screen.roleid.huang`）：
  - 与高小弟绑定敌对（杀手阵营）；一局两次【万业真血】，每次先查 100 金币（不足不扣钱不生效），5 格内右键平民阵营（非警长）尸体复活；清空背包金币、给一把刀+收纳袋+原职业商店商品各一；加入杀手侧（不改原职业/商店）并全场弹窗通报姓名与职业；结算显示为中立「倒戈者」
- **功能核对与实机结果**：
  - 全流程实机与视觉 **100% `pass`**：`s028`（50 金币 < 100）被正确拦截；`s033` 花费 100 金币（`300 -> 200`）拉起 `QaPeer`（`noellesroles:doctor`），顶部居中横幅 `万业真血 —— qapeer（医生）已被荒拉起，加入杀手一侧` 显示清晰，无缺失 i18n 键，无 HUD 重叠（`shots/s037_traitor_revived.png`）；`qapeer` 复活后保留原职业并发放医生商店物品与刀、`traitor=true`；杀手商店打开正常（`shots/s050_after.png`）。

---

### 4. `xiaoyu:huang_thrall`（倒戈者）

- **实机证据**：`batch01_live_v2`（`requests=41`, `frames=11`, `audio_events=74`, `clean=true`）
- **中文核心文案**（`zh_cn.json` `info.screen.roleid.huang_thrall`）：
  - 旧版兼容角色；持刀 + 原职业商店物品 + 可继承技能池 19 职业触发【继承之力】（G 释放原职业技能并按原冷却计时），与杀手同侧不与荒绑定生死
- **功能核对与实机结果**：
  - 全流程实机与视觉 **100% `pass`**：通过 `thrall_grant` 授予 `noellesroles:accountant` 后，G 键成功施放【继承之力】（+100 金币，底部右侧正确显示 `继承之力 冷却 88.8秒`，行动栏提示清晰，`shots/s028_thrall_instinct.png`）；左 Alt 切换杀手直觉描边正常显示玩家（绿）与掉落物（黄），无任何 i18n 缺失或视觉遮挡。

---

### 5. `xiaoyu:jiuhu`（酒狐）

- **实机证据**：基础剧本 `batch01_live_v2`（`pass`） + 完整剧本 `batch01_jiuhu_full_v2`（`requests=205`, `frames=47`, `audio_events=350`, `clean=true`）
- **中文核心文案**（`zh_cn.json` `info.screen.roleid.jiuhu`）：
  - 平民阵营小狐狸，自己不能吃喝，仅靠他人用食物/饮料投喂；按 E 选喂过自己的人认主（不可更换）
  - 好感升级：主人正确投喂 +1 级，喂错掉 1 级；仅头上冒「想吃 / 想喝」时可喂；Lv3 解锁五子棋（主人赢 +100 金币/+1 好感，酒狐赢解锁变声器）；Lv5 获蛋糕丢给别人吃可将其变为酒狐
  - 阵亡留墓碑，只有主人右键可复活（代价：**主人九成 SAN、全部物品与全部金币**），每局仅一次复活；**主人阵亡或退服，她也会跟着死**
- **功能核对与实机结果**：
  1. 自吃拦截、投喂、认主、错食降好感、五子棋 15×15 棋盘双胜负分支（酒狐胜解锁变声器 + `voice_helium`；主人胜 +100 金币 + 升好感/满级蛋糕）及低血量小狐狸模型（`shots/s098_tiny_fox.png`）、GeckoLib 人形狐耳巫女模型（`shots/s128_after.png`）全部通过。
  2. 墓碑与一次复活（`s098`-`s107`）：首死在 `[0,-60,0]` 生成 `xiaoyu:jiuhu_tombstone`；`QaPeer` 右键墓碑成功复活酒狐（血量 `20`、`JhRevived=1`、`QaPeer` 金币清零且 `san` 从 `0.9` 扣至 `0.1`，墓碑销毁）；二次死亡不再生成墓碑（`tombstones=[]`）。
- **已确认 Bug / 文案与代码不符（`batch01_jiuhu_full_v2` `manual_verdict: "fail"`）**：
  1. **[P1 文案/逻辑矛盾] 主人阵亡后存活酒狐并未跟随死亡**：`info.screen.roleid.jiuhu` 明文写“主人阵亡或退服，她也会跟着死”，但 `mods/xiaoyu/src/main/java/net/xiaoyu/addon/role/behavior/JiuhuMechanics.java` L491-L509 仅在酒狐**已死留有墓碑**（`hadTomb == true`）时清理墓碑与惩罚；当酒狐存活（`hadTomb == false`）时仅重置 `master=null`、`favorability=0` 并发送 `message.xiaoyu.jiuhu.master_gone_rebind`（“主人不在了，按 E 可以重新选一个”）。`s117` 实机验证在击杀 `QaPeer` 后 `self` 仍存活且进入可重选主人状态。
  2. **[数值微差] 复活扣除主人 SAN 为 8/9（约 88.9%），非文案“九成”（90%）**：`JiuhuMechanics.java` L774 执行 `mood.setMood(mood.getMood() / 9.0F)`，与实机测得 `0.9 -> 0.1` 完全一致，但文案多处写作“九成”。
  3. **[UI 重叠 Bug] 好感度 HUD 与物品栏提示重叠**：`frames/fox_full/000005-000008.png`（`t592-t611`）中，高度处于 `height - 59` 的 `♥ 好感度 0/5` 直接与原版手持物品名 `苹果` 上下碰撞为不可读的 `好苹感果度`。
  4. **[UI 裁剪 Bug] `LimitedInventoryScreen` 左侧职业卡被截断**：`frames/fox_full/000011.png`（`t636`）中左侧档案面板（`HT-8564 酒狐`）超出屏幕左边界被裁切；此外 `s025_fox_model.png` 因站位遮挡，已由 `s128_after.png` 清晰补证完整模型。

---

### 6. `xiaoyu:taiyuan_shangqing`（太渊上卿）

- **实机证据**：`batch01_live_v6`（`requests=100`, `frames=47`, `audio_events=259`, `clean=true`；此前 `v2` 因剧本未给 `QaPeer2/3/4` 分配平民职业导致仅标记 1/3，`v6` 修复剧本后达成 3/3 标记与 3 头像选人面板）
- **中文核心文案**（`zh_cn.json` `info.screen.roleid.taiyuan_shangqing`）：
  - G **2 格内**最多标记 3 人（深绿、无冷却）；E 点头像远程附身并可切换；G 脱离进 15 秒【里世界】（隐身、速度 III、禁杀/技能/道具；G/Y 提前退，结束进 15 秒附身冷却）
  - 附身期间被杀手杀→进里世界；被非杀手杀→替死变【游魂】（文案写作 **15 秒**，右键附身 30 秒，对视 10 秒/尸体蹲 10 秒可驱逐，宿主死双亡，30 秒后变普通杀手、一把刀、金币清零、继承皮肤、宿主不留尸）
  - 能量：附身好人每秒 +1，杀好人/中立 +50，满 300 `Shift+G` 疯魔（禁附身、不获能量、结束 10 秒冷却）
  - 商店：刀 105 / 左轮 285 / 烟雾弹 35 / 开锁器 50 / 停电 100
- **功能核对与实机结果**：
  - 商店（购买烟雾弹 35 与左轮 285 后剩 180 金币）、3/3 标记与 `TaiyuanPossessScreen`（`shots/s057_marked_3.png`, `shots/s066_possess_screen.png`）、附身状态（`TyState=POSSESSING`、`invisible=true`、`no_physics=true`、`scale≈0.45`）、进出里世界（`TyState=REALM`、`Speed III`、Y 退出）及直死 fallback 转游魂（`xiaoyu:youhun`, `coins=0`, `YhTicks=491`）探针均通过。
- **已确认 Bug / 视觉问题（`manual_verdict: "fail"`）**：
  1. **[UI 重叠 Bug] 里世界与游魂行动栏重叠倒计时栏**：`shots/s072_inner_realm.png`（`t965`）中行动栏 `你进入里世界（15 秒）：隐身、不可被攻击` 直接遮挡 `里世界 剩余 14 秒`；`shots/s081_taiyuan_to_youhun.png`（`t1179`）中行动栏 `你化为了游魂 —— 25 秒内附身活人或尸体，否则消散。` 直接遮挡紫色进度条 `游魂 · 剩余 24 秒`。
  2. **[视觉视角 Bug] 脱离附身后第一人称镜头卡入宿主头部模型内部**：由于附身时 `self` 传送至 `QaPeer` 坐标 `[0,-60,6.0]`，按 G 退至里世界及随后死后变游魂时仍停留在完全重合坐标，导致 `s072_inner_realm.png`、`frames/mark_possess_realm/000025-000035.png`、`s081_taiyuan_to_youhun.png`、`s093_after.png` 画面持续被 `qapeer` 脸部贴图占满直到 `case.reset`。
  3. **[日志/文案不一致 Bug] 游魂时长与标记距离**：
     - 转化游魂时 `YouhunMechanics.java` L137 打印日志 `[游魂] ... 转化为游魂（15 秒）`，且太渊上卿文案也写“游魂 15 秒”，但实际赋予 `YhTicks=491`（25 秒）与行动栏/HUD 显示（`25 秒`）不符；另 `s068`/`s074` 在 `game.log` L979/L981 对进入里世界与退出里世界均打印相同的 `客户端发送脱离请求`。
     - `TaiyuanSkills.java` L162 使用 `Math.max(TaiyuanRoleData.MARK_RANGE, player.entityInteractionRange())`，因原版实体交互距离为 `3.0`，实际可标记距离为 **3.0 格**（实测 2.5m 稳定命中），与文案“2 格内”不符。

---

### 7. `xiaoyu:yaoji`（妖姬）

- **实机证据**：`batch01_live_v2`（`requests=71`, `frames=18`, `audio_events=140`, `clean=true`）
- **中文核心文案**（`zh_cn.json` `info.screen.roleid.yaoji`）：
  - 冷却 75 秒：开背包点头像将目标变随机动物（鸡/猪/猫/狗）20 秒，期间禁开麦、禁技能与道具，可击杀
  - 黑雾冷却 100 秒：化作黑雾获速度 I 10 秒，周围 3 格内攻击无法杀死自身（纵火与巫毒除外）且可持刀反击
  - 商店：无狂暴与手雷，新增「妖姬领域」（150 金币：18 格内好人缓慢 II、自身速度 I，持续 20 秒）
- **功能核对与实机结果**：
  - 全流程实机与视觉 **100% `pass`**：商店排除狂暴/手雷并正常售卖 `item.xiaoyu.yaoji.domain`（150 金币）；打开头像面板将 `QaPeer` 变为狼/狗外观并正确提示与禁用技能（`shots/s039_yaoji_animal.png`）；左轮击杀动物形态目标正常；黑雾技能释放后黑雾粒子、速度/隐身图标、99.4 秒冷却与抵挡杀手刺杀（`victim_alive=true`）均在实机与截图（`shots/s055_yaoji_mist.png`, `shots/s065_after.png`）得到验证。

---

### 8. `xiaoyu:youhun`（游魂）

- **实机证据**：`batch01_live_v2`（`requests=56`, `frames=90`, `audio_events=428`, `clean=true`）
- **中文核心文案**（`zh_cn.json` `info.screen.roleid.youhun` / `star.story.role.youhun`）：
  - 死后残魂：25 秒内隐身并右键附身活人或尸体，附身满 30 秒无人打断（活人对视 10 秒 / 尸体 3 格内蹲守 10 秒）即可夺舍成普通杀手（仅一把刀、金币清零、继承皮肤与名字、活体不留尸）
- **功能核对与实机结果**：
  - 25 秒倒计时 HUD、活人附身 `YhState=HOLD` 与大标题破解提示、尸体附身下由 `QaPeer2` 蹲守 10 秒驱散为旁观者（`尸体上的游魂被驱散了`）均运行正常。
- **已确认 Bug（`status: "fail"` & `manual_verdict: "fail"`）**：
  1. **[P1 功能 Bug] 夺舍平民后给予 2 把刀并残余 100 金币（`s028` 实机 `fail`）**：`mods/xiaoyu/src/main/java/net/xiaoyu/addon/role/behavior/YouhunMechanics.java` L518-L547 先通过 `RoleChangeApi.instance().transform(..., TMMRoles.KILLER.identifier(), RoleChangeCause.CONVERSION)` 切换为普通杀手（系统初始化已发 1 把刀与 100 金币），随后 L544 又额外 `player.getInventory().add(new ItemStack(TMMItems.KNIFE))`，L546 的 `shop.balance = 0` 在实机时序中也未清零（同问题代码也存在于 `TaiyuanMechanics.java` L1049-L1052）。**实机与视觉证明**：`s028` 探针直接报错 `coins=100`（期望 `0`）与 `knife=2`（期望 `1`），`shots/s030_usurped_killer.png`（`t1003`）可见快捷栏 1、2 槽同时持有 **2 把刀**且右上角显示 `100` 金币。
  2. **[HUD 时序 Bug] 附身 30 秒提示条提前约 5 秒消失**：`frames/wraith_and_usurp/000051.png`（`t867`）与 `000059.png`（`t947`）显示，在 30 秒夺舍完成前约 5 秒起底部的 `附身中 · 剩余 ... 秒` 进度条已提前消失；另 `s026_hold_living.png` 居中标题 `天梁拱月 客魂夺躯` 与居中玩家名牌有轻微重叠。

---

## 二、`mods/tulpa-addon`（2 角色 + `peeler` 修饰符说明）

### 9. `tulpaaddon:devil`（小小恶魔）

- **实机证据**：`batch01_live_v5`（`requests=80`, `frames=18`, `audio_events=280`, `clean=true`）
- **中文核心文案**（`mods/tulpa-addon/src/main/resources/assets/tulpaaddon/lang/zh_cn.json` `info.screen.roleid.devil`）：
  - 中立角色；商店出售「简易长矛」与「恶魔契约」；契约由目标玩家右键使用弹出选择界面的报酬（+200 金币 / 当前阵营重抽 / 重置冷却）；签署玩家每死亡一人契约完成数 +1，达到 $\lfloor \text{总人数}/3 \rfloor$ 时跟随获胜方共赢；直觉可辨识契约状态、右下角显示 `契约数` / `回收灵魂数`
- **功能核对与实机结果**：
  - 全流程实机与视觉 **100% `pass`**：禁止自签（`你不能签自己的契约`）、长矛蓄力投掷击杀 `QaPeer`（`+100` 金币并消耗长矛，`shots/s047_spear_kill.png`）、`DevilContractScreen` 发放 `200` 金币、目标死亡触发 `ContractsDone: 0 -> 1` 与 HUD 更新 `契约数: 1 / 回收灵魂数: 1`（`shots/s053_devil_instinct_hud.png`, `frames/spear_and_contract/000013.png`）、重置无残留。
  - 注：`mods/tulpa-addon` 内同模组注册的 `peeler`（「剥壳」修饰符：击破护盾刷新武器冷却）通过 `TulpaEvents.java` L153-L172 注册 `OnShieldBroken` 并在 tick 末清理手持武器冷却，结构完整（独立于恶魔角色）。

### 10. `tulpaaddon:tulpa`（图帕）

- **实机证据**：`batch01_live_v4`（`requests=88`, `frames=31`, `audio_events=121`, `clean=true`）
- **中文核心文案**（`zh_cn.json` `info.screen.roleid.tulpa`）：
  - 1% 出现率；未转化前隐身且无碰撞体积；技能键绑定一名玩家并解除隐身/无碰撞、获得【不/存在的信件】商店购买权；对方使用信件弹出职业选择面板（含搜索与翻页），选择后图帕转化为该职业，一局只能转化一次
- **功能核对与实机结果**：
  - **核心功能与视觉 `manual_verdict: "pass"`**：初始隐身生效（`shots/s024_tulpa_invisible.png`）；G 绑定 `QaPeer` 后解除隐身恢复玩家模型（`shots/s039_tulpa_bound_visible.png`）；购买 `不/存在的信`（受节制影响 360 金币）；`TulpaRoleSelectScreen`（含筛选「杀手」、分页与出现率显示）清晰可读（`shots/s069_tulpa_role_select.png`）；点击完成转化为 `starrailexpress:killer`；重置干净。
  - **自动化待核查原因**　`s015` 与 `s076` 请求了 `owner`，图帕和普通平民的探针均未提供该字段。图帕自身的绑定状态由 `tulpa_comp.BoundPlayer` 记录，相关断言通过。缺少 `owner` 这一项不能证明角色存在缺陷。
