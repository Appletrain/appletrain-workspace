# Appletrain 全量角色功能与视觉 QA 总览

## 2026-12-15 进度核查

**第 2 批已跑完 7 个角色的主剧本或扩展剧本，停在失败排查和画面复核。** 最后一份批次汇总是 16:48（北京时间）的 `agent-qa/reports/batch02_final_c/verdict.json`。本次核查使用已有实机记录，没有重跑游戏。下表按角色去重，重测取最新结果，排除模拟运行和仅有阻塞记录的角色。

| 范围 | 注册角色数 | 已有证据 | 待处理 |
| --- | ---: | --- | --- |
| [第 1 批](batch-01-xiaoyu-tulpa.md) | 10 | 11 份剧本结果，含酒狐扩展，50/50 个画面检查点已填写 | 5 个角色有问题记录，另须补查文案分支 |
| [第 2 批](batch-02-bing-pathsrole.md) | 7 | 1 通过、4 失败、2 待核查，画面检查点已填写 0/32 | 排查剧本前提、补测、看图并定稿 |
| 仅有早期专项测试 | 5 | 蚁人、黑警、无人机操控者、King、更老的设陷者均有实机和看图记录 | 仍需按各自文案逐项测试 |
| 未找到有效实机结果 | 225 | 注册表中存在，未找到非阻塞的角色主测记录 | 编写剧本并分批执行 |

正式批次触及 **17/247（6.9%）**，算上早期专项共 **22/247（8.9%）**。分母来自 `bridge.health`，只统计主测角色，不计陪测假人。**目前无法计算文案功能完成率**。例如荒的剧本验证了余额不足、一次复活和保留原职业，尚缺第三次使用被拒、与高小弟绑定生成、结算及回放等证据。蚁人的早期记录也明确注明未覆盖巨大化和完整冷却。

核查依据为 `agent-qa/reports/<运行目录>/<剧本 ID>/verdict.json`、`responses.jsonl`、`state_timeline.jsonl` 和 `frames.jsonl`。早期专项取 `stage4_live`，黑警取 `stage4_fix_check`。早期 5 份和酒狐基础、扩展两份的剧本哈希与当前文件不同，沿用历史结果时要保留运行版本。第 1、2 批各有 10、7 个角色。现有资料无法证明每次子代理分派的人数，后续 11 人以上的模组需再拆成每组最多 10 人。

本目录记录基于 `agent-qa`（单机集成服务端 `AuditWorld` + 真人客户端真实渲染、音频、键鼠与 GUI 测试框架）对 `Appletrain` 全量角色的**分批文案对照 + 实机测试 + 截图视觉复核**结果。

> 测试原则：严禁将 `--mock-harness` 模拟结果充当实机结论；严禁在测试剧本或报告中掩盖真实 Mod Bug（即使自动化探针断言全绿，只要逐帧视觉复核、HUD 排版、日志文案或中文描述存在真实冲突，一律判定为 `fail` 并附带精确文件与行号）。

## 1. 全量清点基线（278 条目 / 247 实机注册角色）

按 `agent-qa/catalog/coverage_summary.md` 与实机 `bridge.health` 清点：

- 活跃扫描模组数：`15`（含仅外观/抽奖/预启动模组 `habitrain_lottery`、`habitrain_skins`、`pifu`）
- 角色目录总条目：`278`（其中描述条目 `260`、覆盖条目 `17`、仅公告条目 `1`）
- 实机运行时 `bridge.health`：已加载 `94` 个 Mod / 插件模块，注册角色 `247` 个
- 将目录里的 `registry_candidate` 与实机 ID 对照，262 条命中，合并 15 条重复映射后得到 247 个角色。另有 16 条未匹配，包括下表缺包的 10 条和主模组的 `dirt_id`、`duck`、`goose`、`hide_and_seek_seeker`、`illusionist`、`missionary`。这 6 条需核对别名、模式和注册条件。共用 ID 的覆盖文案仍需单独核验。

第 3 批起的静态分析和分组进度沿用原总览，尚未找到对应的正式批次报告。早期专项结果单独列在上方。

| 批次 | 目标模组目录 (`mods/<id>`) | Mod ID | 条目数 | 当前进度 | 对应报告 |
| --- | --- | --- | ---: | --- | --- |
| Batch 1 | `mods/xiaoyu`、`mods/tulpa-addon` | `xiaoyu` (8) + `tulpaaddon` (2) | 10 | 现有剧本已复核，4 个双通过、图帕人工通过、5 个有问题记录 | [第 1 批报告](batch-01-xiaoyu-tulpa.md) |
| Batch 2 | `mods/bing`、`mods/paths-role` | `b_js` (1) + `pathsrole` (6) | 7 | 已实机执行，待排查及视觉复核 | [第 2 批初审](batch-02-bing-pathsrole.md) |
| Batch 3 | `mods/habi-role-port` | `habi_role_port` | 12 | 代码静态分析完成；待扩展 `qa-harness` 与实机测试 | `batch-03-habi-role-port.md` (待生成) |
| Batch 4 | `mods/qihai` | `qihai` | 11 | 代码静态分析完成；待扩展左键/枪械夹具与实机测试 | `batch-04-qihai.md` (待生成) |
| Batch 5 | `mods/fengliang` | `noellesroles` | 12 | 代码静态分析完成；待扩展 `qa-harness` 与实机测试 | `batch-05-fengliang.md` (待生成) |
| Batch 6 | `mods/habitrain-core` | `habitrain_core` | 16 | 代码静态分析完成；待扩展探针/重置清理与实机测试 | `batch-06-habitrain-core.md` (待生成) |
| Batch 7 | `mods/vanilla-override` | `vanilla_override` | 17 | 代码静态分析完成（含 `KP_0` / 相机 / C2S 等需求）；待实机测试 | `batch-07-vanilla-override.md` (待生成) |
| Batch 8+ | `mods/star-rail-express` | `starrailexpress` | 183 | 已生成 183 角色分组清单；待 `<=10` 分批源码核对与实机验证 | 待分批生成 |
| 未构建缺失 | `mods/train-double-kghua`、`mods/cheese-role-pack` | `western_cowboy` (7) + `cheeserolepack` (3) | 10 | `missing_dist`（未构建 JAR，客户端未装配） | 待建包后补测或单独说明 |

## 2. Batch 1 摘要（10 角色已执行剧本）

- **自动化与复核均通过（4 个）** 包括荒、倒戈者、妖姬和小小恶魔。图帕另计，自动化因缺少 `owner` 证据标为 `needs_review`，人工复核通过。
- **原报告记录问题的 5 个角色**
  1. `xiaoyu:changhong_xian`（长虹仙）：觉醒【长虹贯日】用 `TickTask` 安排 200 tick 后切回黑夜导致**下一 tick 立即切回黑夜（`s062` 实机 `fail`）**；另 `日月转轮` 顶部时钟 HUD 与停电横幅重叠。
  2. `xiaoyu:taiyuan_shangqing`（太渊上卿）：进入里世界 / 转化为游魂时的行动栏提示与底部 HUD 倒计时重叠；脱离附身后视角卡在宿主头部模型内；游魂转换日志误打印 `15 秒`（实际 `25 秒`）；标记判定实际 `3.0` 格而非文案的 `2 格`。
  3. `xiaoyu:youhun`（游魂）：夺舍平民后给予 **2 把刀**且残余 **100 金币**（`s028` 实机与 `s030` 截图双重确认）；`附身中 · 剩余 30 秒` HUD 在夺舍完成前约 5 秒提前消失；提示标题与居中玩家名牌轻微重叠。
  4. `xiaoyu:gao_xiaodi`（高小弟）：`三真剑` 击杀进入 20 秒冷却后，红色冷却百分比与手持物品提示名及体力条上缘重叠（`s107`/`s115` 视觉 `fail`）。
  5. `xiaoyu:jiuhu`（酒狐）：基础实机通过；完整剧本 `jiuhu_full` 中发现 **3 项 UI/文案与行为不符缺陷**——`♥ 好感度 0/5` 与手持物品栏提示字重叠（`好苹感果度`）、`LimitedInventoryScreen` 左侧职业档案卡被屏幕左边缘裁剪；主人阵亡时仅销毁墓碑而非击杀存活酒狐（可重选主人，与文案“主人阵亡或退服，她也会跟着死”矛盾）；复活扣 SAN 实际为 `8/9`（约 88.9%）而非文案所写“九成”（90%）。
