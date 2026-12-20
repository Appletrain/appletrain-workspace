# FR07 · H01 与 G04-2 独立技术复核

2026-12-20，Offers 复核 Codex 执行的 [FR07-896a634b3a64](upstream-fr07.json)。**H01 的 20 项隔离构建和三条生命周期回归有证据。G04-2 的双预设服务端代表样本通过，图形、真人及各仓专项仍需分别取证。** 本页只核已有文件，未运行 Gradle、JVM 或远程命令，未提取客户端原件。正式范围、[依赖差异](G04-migration.md)和签批仍由维护人确认。

## 为什么分开计数

- [H01-1](H.md) 的顺序与 [verification-fr07.json](verification-fr07.json) 的 `order`、`logs/full7-build.log` 一致，采用清单依赖拓扑。20 个主包摘要逐行匹配 `full7/build/verification/SHA256SUMS` 和 `full7/build/closeout/acceptance.json` 的 `artifacts`。两份文件的 SHA-256 均与 [H](H.md) 相符。3,682 项构建测试已含 45 项角色边界测试。牛仔 18 项 JavaExec 及 Core 2 项重复场景复测另列。
- H01-2 的 `logs/fr07-{alone,core,lottery,settlement}.xml` 各自摘要、测试名集合与验证报告相符。前三条依次 110、137、110 项，另有结算 1 项。各文件内名称唯一，均无失败、错误或跳过。相同基础用例在不同组合会重复。
- [无图形流程](../../../../verification/closeout/run.py) 另有一次 110 项单装回归。生产映射检查记录 60 个服务端目标、64 个原生钩子和 7 个处理器。下面六场 [GameTest](../../../../verification/closeout/all.init.gradle) 用 L1 开发环境和下游 dev 包，六份日志均显示 Minecraft 1.21.1、Loader 0.18.4、Mixin 0.16.5+mixin.0.8.7。主包摘要前后一致，主包实机装载另核。

## 双预设服务端复跑

以上路径相对 `build/sre-20261220/`。下表相对其 `full7/`，XML 位于 `mods/star-rail-express/build/closeout-<目录>/reports/closeout.xml`，日志位于 `build/closeout/logs/<日志>.log`。每格均按 CLASSIC、PRODUCTION_V5 排列，摘要为 SHA-256 前 16 位。每份 XML 恰有一条对应的成功用例，均未跳过。

| 组合与目录 | 日志 | 用例 | XML 摘要 | 日志摘要 |
| --- | --- | --- | --- | --- |
| L1 + Core · `core-<预设>` | `core-CLASSIC`、`core-PRODUCTION_V5` | `rolecommitgametest.rolewrites` | `dc7c0efc22453e2a`、`8c3c888f9f87d538` | `22cc648bf31138a0`、`011bebb3c7c7d5dd` |
| 再加奶酪，无牛仔 · `cheese-only-<预设>` | `cheese-classic`、`cheese-only` | `cheeseonlygametest.optionalcowboy` | `6b60f15cad3db141`、`cad2b5766ce33875` | `47170fceb61d442e`、`36d439a28ec99362` |
| 20 项 · `server-<预设>-loopback` | `CLASSIC`、`PRODUCTION_V5` | `workspacegametest.rosterandload` | `0c1ed11c63cf484a`、`d913e78b5ab602d8` | `438a7a957f884bdd`、`eb2457c4716e9033` |

保留 `server-PRODUCTION_V5-loopback-before-check07b` 的首次失败。非目标、非狂热、原判 FALSE 时仍得 FALSE。[RoundProbe](../../../../verification/closeout/server/java/RoundProbe.java) 先从 LOADING 交接到 STARTING，[WorkspaceGameTest](../../../../verification/closeout/server/java/WorkspaceGameTest.java) 核对 STARTING 和 ACTIVE 后再测。两档都保留 [GunDropProbe](../../../../verification/closeout/server/java/GunDropProbe.java) 的 12 种判定组合，正常枪和破损枪各实测掉落一把。

## G04-2 的证据边界

| 组别 | 两档均有证据的内容 | 本批无图形报告未覆盖的内容 |
| --- | --- | --- |
| 覆盖 | 两档都载入覆盖包。经典档零扩展修改或替换，生产档 2 条 REPLACE、17 条 MODIFY。后者含 16 项通用修改和独立的 `creeper_color`。实际测了处刑人枪械规则、坏条目隔离、恢复原目录 | 未逐项验证 17 条修改的全部行为或每种冲突次序 |
| 角色 | 奶酪在有无牛仔时均完成任务、翻滚和清理。萃香两种形态、禁技、冷却、同 UUID 断线与两局清理通过 | timegap 两角色仅见注册、赋予、禁技和移除等通用检查，技能成功路径和撤装需专项。其他角色按[迁移清单](MIGRATION.csv)逐仓核对 |
| 玩法与奖励 | 七海换角、管理员权限、镜头、退款及训练假人不落档。牛仔面板分权、撤权、重连，邮件丢回执后同键重试并只领一次。Lottery 库存与额度视图比对 | 每档的 2 次 NPC 握手来自[本地回环](../../../../verification/closeout/loopback.py)的首次连接和重连。对端只应答 hello，缺少 `game.endAck` 与 `mail.rewardAck`。真实网站回执、训练误伤、跨世界复活和命中取消仍需专测 |
| 外观与界面 | 两档均记录 habitrain_skins 和 pifu 注册。pifu 的奖池更新日志在两档各报告新增 1,230 个皮肤条目。服务端检查技能 HUD 标记 | `headless-only` 跳过 [WorkspaceRound](../../../../verification/closeout/client/java/WorkspaceRound.java) 的衣柜预览、动作回执、分页、切世界和画面断言。双端渲染、离线工作台、缺资源与同步需独立客户端记录 |

**登记数和有效快照有不同用途。** 两个联装目录的 `logs/sre-role-registry-report.json` 分别为 260 条 ACTIVE，以及 251 条 ACTIVE 加 11 条 OVERRIDDEN，均无 INVALID。按登记 ID 逐一赋予和移除。禁技检查每个可选槽尝试一次，无可选槽的角色也尝试一次，分别为 115 + 159 = 274 和 120 + 156 = 276。每次均拒绝且余额不变。

[角色快照](../../../../verification/closeout/server/java/RoleCatalogAudit.java) 输出的 `reports/role-fields.tsv` 两档均为 260 行。每档在加载测试数据包前及恢复后各比较一次，快照和运行对象的对应字段差异均为零。生产档在有效快照中用 `vanilla_override:creeper`、`vanilla_override:delayer` 替换 `bouns:creeper`、`noellesroles:delayer`，原 ID 仍在登记表。两档共有 ID 中另有 `noellesroles` 的 `blood_feudist`、`executioner`、`mercenary`、`undead_lord` 四行字段不同。

每档 T13～T23、T25～T29 共 16 个编号，T29 含两项检查。六个模拟人数各 100 个 tick 样本，仅支持短窗口回归判断。零失败指 XML 用例结果。日志保留故障注入、缺失可选提供者的诊断及第三方 Mixin 对 `getClimateSettings` 的覆盖冲突告警，不能据此判定所有警告已解决。
