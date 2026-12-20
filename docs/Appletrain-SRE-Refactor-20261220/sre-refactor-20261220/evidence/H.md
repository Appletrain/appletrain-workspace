# H 发布前技术演练

2026-12-20。执行 Codex。仅使用含 timegap 的 20 项隔离组合 [FR07-896a634b3a64](upstream-fr07.json)。真实仓库、正式发布范围、维护人和签批状态以 [任务台账](../TASKS.csv) 为准。试验不生成发布许可。

## H01 构建与回归

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| H01-1 | 20 个启用仓，20 个主包，构建顺序符合 `build_order.py` 从清单解析出的依赖拓扑。15 份共享输入与旧组相同。无重复 ID、试验包、残留包或未解释的跳过 | [验证结果](verification-fr07.json) 中的 order、shared、artifacts 和 reports，另见 [独立复核](G04-migration.md) |
| H01-2 | L1 单装 110、Core 137、Lottery 110。逐份读取 XML，名称唯一，零失败、零错误、零跳过。额外同刻结算 1 项也通过 | [B](B.md)、[C](C.md)、[独立结算复核](review-C04.md) |
| V1、V5、V7 | 构建 XML 中 3,682 个用例全过。另计牛仔 18 项 JavaExec，Core 的 2 项真实场景重复验证单列。封存的 L1 与 Core 主包与本次 dist 相同 | [冻结与反例](E.md)、[场景复核](review-scene.md)、[ABI 复核](review-ABI.md) |

按 [GATES](../GATES.md) 使用独立离线缓存、各仓 wrapper 和 `--no-daemon`，在 `build/sre-20261220/full7` 运行 `./build-all.sh --offline --max-workers=1` 并复核 V7。构建清单 `build/verification/SHA256SUMS` 的 SHA-256 为 `51234ce0aac00a62e353a4b9fa1f8e2b9958c39a79c3e6af1929c1619fcd1905`。182 个 Mixin 与 63 个编译任务已检查。公开面变更涉及 8 个类，17 个直接消费者，建议重编 19 项，未知消费者为零。与旧组相比，除两个上游外仅命途的清单元数据发生变化。原因与两次单独复建的结果见 [迁移复核](G04-migration.md)。没有将另外解析 Loader 的对照产物混入本轮组合。

## H02 双预设

先在同一隔离副本中执行 `python3 -B verification/closeout/run.py --headless`。保留 `logs/h01-07.log` 的首次失败。夹具直接在 LOADING 触发开局，导致枪械掉落断言未进入目标状态。修复 [RoundProbe](../../../../verification/closeout/server/java/RoundProbe.java) 的启动流程，接入与真实路径相同的预留交接，并断言 STARTING 和 ACTIVE。没有放宽枪械断言或改变业务包。之后单独复测通过，整套重跑为 `logs/h01-07b.log`。L1 加 Core、再加奶酪且移除牛仔、20 项开发组合分别运行两档，六份独立 XML 均只有一个成功的目标 GameTest。此处使用开发映射和下游 dev 包。主包摘要在执行前后核对，实际重映射主包的装载另由测试服检查。

| 预设 | 登记并逐一赋予、移除的角色 | 禁技期间拒绝且余额不变 | NPC 握手 | 其他检查 |
| --- | ---: | ---: | ---: | --- |
| CLASSIC | 260 | 274 | 2 | T13～T23、T25～T29 |
| PRODUCTION_V5 | 262 | 276 | 2 | T13～T23、T25～T29 |

本地 `full7/build/closeout/acceptance.json` 为 `headless-only`，SHA-256 为 `a4d73fb39e96ecd0bb93209e483f40c311db03fb6bc0ecad185f96813284a482`。每档的 2、4、8、12、20、40 人短窗口仅供回归检查。单机和双端图形验证均使用测试服的客户端副本。另见 [真人登记表](SESSION.csv)，T33 仍须两名真人核对两档各连续两局及语音。

[独立复核](review-H01.md) 核对各 XML、日志和字段表。两档的有效快照均为 260 行。生产预设保留被替换的两个旧 ID，登记为 262 个。CLASSIC 无额外覆盖，PRODUCTION_V5 有 2 项替换和 17 项修改。牛仔 NPC 握手使用回环服务，只验证首次连接和重连。两档保留 Architectury 与 Carpet 对 `getClimateSettings` 的覆盖冲突警告。

### H02-2 和 G04-2 的图形与双端补充

测试服采用独立目录、回环专服和安装客户端副本。每个预设重新启动。用 [启动器](../../../../verification/sre-refactor/launcher/client.py) 的 `round` 模式运行图形用例，窗口设为 1920×1080。单人和回环客户端共用同一预设及主包，各自有独立的游戏目录。结果由 [验收脚本](../../../../verification/closeout/) 和 [服内复核](../../../../verification/sre-refactor/launcher/evidence.py) 核对。保留本机无图形报告与测试服图形记录两种原始形式，未拼成 `local-pass`。

| 档位 | 专服冷启 | 图形会话 | 独立双端 |
| --- | --- | --- | --- |
| CLASSIC | `h7-classic` 注册 260，零无效 | `h7-world-classic` 的 6 个实际预设均无额外覆盖，10 次切换，6 份不同回放，13 类账目 | `hp7e-classic` 的 12 个提供者共 590 条声明。两端经历初始、覆盖和还原三次目录状态，重连后继续两局 |
| PRODUCTION_V5 | `h7-prod` 注册 262，零无效 | `h7-world-prod` 的 6 个实际预设均有额外覆盖，10 次切换，6 份不同回放，13 类账目 | `hp7e-prod` 的 12 个提供者共 609 条声明。两端均确认三次目录状态和两局新回放 |

角色、覆盖、训练、牛仔、奖励和外观代表样本的具体范围见 [服务端复核](review-H01.md) 与 [World 客户端断言](../../../../verification/closeout/client/java/WorkspaceRound.java)。图形探针覆盖衣柜、动作、分页、跨世界和回放。尚无真人语音测试、外部网站生产回执或逐角色全技能覆盖。T33 继续受阻。

T33 已准备[现场步骤与空白记录](T33.md)。目前没有真人完成的对局，自动完成的图形场次单列。

## H03 性能

角色视图的独立测量见 [预登记与批次](H03.md) 和 [测量复核](review-H03.md)。第六、七批共 80 个窗口，按[隔离预算](budget-fr07.json)复算为待审。分配和发包量共 8 项通过，权限错误为零。20 人 p95 的配对中位数为 +5.152%，同版噪声为 11.528%。两种人数的 p95、p99 同版噪声均超 5%，H03-1 保持受阻。

## H04 评审与恢复

评审缺证反例见 [独立核对](review-H04.md)。13 份分别移除一项必要证据的副本均被拒绝。恢复使用测试服内封存的旧世界副本 `b03`，历史失败及修复见 [展板缺口](GAP-H04.md)，业务键与保留规则见 [T34 复核](review-T34.md)。不操作正式账号、交易、世界、推送或发布。以 [发布手册](../RELEASE.md) 的独立评审检查为准。

本轮重放、扣费、保留新增业务记录及耗时见 [T34 实测](T34.md)。[变更说明](CHANGES.md)、[兼容表](COMPAT.csv) 和 [H04 评审与签字草案](H04-review.md) 供人工复核。尚无批准的停机窗口或真实生产操作。

### 测试服核对

预先计算的 [H 预期输入](inputs-fr07-he.json) 摘要为 `ba08aeb749756ecbe6817b04affd935a3166ee757d72303c9abf48ce7b010741`。测试服内重读全部证据和实际安装输入，核对启动计划 **9 次、19 份**，包含 12 种文件集合。服内 `fr07-clients-he.json` 的 SHA-256 为 `7a14e0e437dc7da1ae25b14c3bb04c6d541f3338bf8f907b83eae28a341a77d2`。原件留在测试服务器，只登记计数、耗时及摘要。
