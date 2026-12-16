# 第 2 批实机记录初审 · Bing 与 Paths-Role

2026-12-15 · [返回总览](README.md)

**7 个角色已有实机结果，1 个自动化通过、4 个失败、2 个待核查。** 4 个失败中，吉良吉影的冷却偏差有实测和源码两方面证据。其余 3 个角色的测试前提存在问题，需复测才能判定。7 份记录均未填写人工结论，32 个截图检查点待复核。本页仅核查已有证据。

## 按角色取最后一次有效执行

路径从测试客户端的 `agent-qa/reports/` 起算。赏金猎人和均衡的巫女取 C 轮重测，吉良吉影取扩展剧本。每行目录下的 `verdict.json` 给出自动化结论，`responses.jsonl` 和 `state_timeline.jsonl` 可按步骤编号核对，`storyboard.txt` 指向原图。

| 角色 | 自动化 | 未复核截图 | 运行目录与剧本 ID | 关键证据 |
| --- | --- | ---: | --- | --- |
| 伊吹萃香 | 待核查 | 4 | `batch02_final_a/b_js_suika` | 变大、击退、缩小和饮酒状态有记录。s014、s063 缺少 owner |
| 赏金猎人 | 失败 | 4 | `batch02_final_c/pathsrole_bounty_hunter` | s064 交互未被接受，s066 目标仍存活，冷却为 0，金币保持 92 |
| 东方仗助 | 通过 | 5 | `batch02_final_a/pathsrole_josuke` | s023 初始护盾、s039 连击、s044 复活、s052 超时拒绝的断言通过 |
| 丰饶猪 | 失败 | 4 | `batch02_final_a/pathsrole_pig` | s041 和 s046 的 FeedCompleteCount 均为 1，第二次交互未被接受 |
| 均衡的巫女 | 失败 | 7 | `batch02_final_c/pathsrole_reimu` | s045 箱子计数为 0，s067 缺少发放记录，s074 没打开商店 |
| 依神紫菀 | 待核查 | 4 | `batch02_final_b/pathsrole_shion` | 坐下、起身、乞讨界面和首次施舍金额有记录。s016、s063 缺少 owner |
| 吉良吉影 | 失败 | 4 | `batch02_kira_final/pathsrole_kira_full` | s052 引爆冷却剩余 192 tick，超过文案对应的 100 tick |

这 7 份记录均为 `mock=false`、`simulated_packages=false`、`clean=true`，请求与响应 ID 逐条对应，剧本 SHA-256 与当前 JSON 一致。帧索引合计 214 条，所引用图片均存在。文件存在只说明已采集，画面是否正确仍需逐图判断。

## 失败原因与复测顺序

1. **吉良吉影的引爆冷却与文案冲突。** [中文说明](../../mods/paths-role/src/main/resources/assets/pathsrole/lang/zh_cn.json#L274)写 5 秒。[组件常量](../../mods/paths-role/src/main/java/org/agmas/pathsrole/game/roles/paths/elation/kira/KiraPlayerComponent.java#L31)为 100 tick，但网络处理在[第 266 行](../../mods/paths-role/src/main/java/org/agmas/pathsrole/network/PacketHandler.java#L266)和[第 376 行](../../mods/paths-role/src/main/java/org/agmas/pathsrole/network/PacketHandler.java#L376)都设置了 200 tick，符合本轮读数。另一个基础剧本 `batch02_live/pathsrole_kira` 在 s020 因缺少 `rewind_ready` 阻塞。扩展剧本未覆盖「败者食尘」的死亡回溯、全员传送和时间回退。
2. **丰饶猪要先排除投喂冷却。** 同一名 QaPeer 在 tick 5146 投喂苹果成功，tick 5158 再喂蜂蜜被拒。间隔仅 12 tick。[投喂逻辑](../../mods/paths-role/src/main/java/org/agmas/pathsrole/game/roles/paths/abundance/pig/PigEvents.java#L247)先检查冷却，[同一投喂者的冷却](../../mods/paths-role/src/main/java/org/agmas/pathsrole/game/roles/paths/abundance/pig/PigPlayerComponent.java#L300)为 600 tick。保留这次作为冷却内拒绝样本，再换人或等冷却结束后单测饮水任务。
3. **均衡的巫女要分开验证放置、发放和商店。** s043 放置交互未被接受。s070 请求发放 `shrine_donation_box` 并选中槽位 3，s074 主手仍为普通 `donation_box`。复测前先读取实际背包并确认主手物品，再判断商店能否打开。
4. **赏金猎人的结算前提未成立。** C 轮 s050 已识别目标，s058 临时护盾生效。s064 返回 `item_use_accepted=false`，未观察到目标死亡。需先确认任务完成事件发生，再检查冷却和金币变化。当前三个失败断言不能分别算作三个缺陷。

## 还缺哪些证据

- **探针适用范围**　伊吹萃香、依神紫菀的待核查项均来自 `owner`。吉良吉影、均衡的巫女也有相同提示。`agent-qa/qa-harness/src/main/java/local/audit/World.java` 第 983–1021 行只为特定角色提供此字段。复测时按角色核对字段适用性，保留其余有效断言。
- **文案覆盖**　东方仗助剧本按了技能键并截图，但没有先验证身上存在吉良吉影的标记，再断言标记被清除。伊吹萃香还需核对控制状态下的冲撞与免疫条件，依神紫菀还需核对拒绝、超时和负债达标后的胜利结算。这些是抽查发现的缺口，逐条文案清单仍待建立。
- **视觉复核**　原始记录的 `manual_verdict` 和 32 个 `visual_checks[].verdict` 均为空。复测后需按最终采用的运行目录审图，分别记录 HUD、界面、模型和提示异常。
