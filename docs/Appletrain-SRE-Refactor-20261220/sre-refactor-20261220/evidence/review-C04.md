# C04-1 独立复核

2026-12-20，独立子代理 Audit 复核。范围限于开发映射下的 L1、Core、Lottery 专服 GameTest。主执行者调度 Gradle，我编写独立用例并核对落盘记录。没有操作客户端、正式账本或发布目录。本文不代替 C04-2 故障恢复、真人验收或正式签批。

## 原有 FR01 证据

以下本机路径从 `build/sre-20261220/` 起算。`logs/fr01-lottery.xml` 有 107 项通过，含 `winresolutiongametest.recursivestopsandthrowinggate`。对应的 `full/mods/star-rail-express/build/lifecycle-lottery-world` 仅做只读检查，明细与摘要在 `audit/c04/fr01.json`。

- `recursive_end` 只在一个 Lottery 实体中出现，局号为 `5406e68d-e087-4984-a641-a1515888a99c`，索引、实体和保存确认各一次。`logs/fr01-lottery.log` 第 1837、1842、1844、1851、1854 行依次记录开局、TIME 公布、停止、玩家显示为死亡、异步记录保存。
- 同局实体的 `alive=true`、`won=true`，唯一事件为 GAME_START。测试切换玩家到旁观，未调用击杀路径。默认每日任务只有 daily_login 启用。该玩家绿苹果为零，已发业务键、奖励收据与待处理收据均为空。
- 原用例验证了递归停局、异常后的恢复和 TIME 优先级。要证明实际击杀及应发奖励，仍需关联玩家死亡事件、Core 结算键、Lottery 局号和持久化收据。

## 独立补充用例

验证文件在工作区根目录的 `verification/sre-refactor/settlement/`，通过 `-I` 仅加载到 GameTest。两名玩家使用已有 `LifecycleGameTest.TestPlayer` 及内存连接。测试模式固定分配平民和杀手，用常规 `GameUtils.killPlayer` 刀杀平民，在击杀可能加时之后、同一服务器 tick 内将倒计时置零并调用原有模式判定，随后重复请求停局与收尾。

只在新的测试世界启用 `play_matches`。沿用源代码中三局领取 60 绿苹果的配置，通过公开 API 预置平民两局进度，杀手从零开始。该用例实际只跑一局。击杀金币、对局参与进度及手动领取的每日奖励是三个独立观测值。每日奖励按玩家、任务和结算日核对，局号用于匹配战绩与回放。

首次运行 `c04-01` 保留默认开局保护，普通刀击被挡。回放包含 `replay.event.game.failed_kill`，GameTest 以 `No confirmed elimination` 失败。后续仅在测试模式中覆盖 `hasSafeTime()`，继续使用正常击杀流程。保留首轮失败世界与日志。

## c04-02 结果

**C04-1 的同局击杀、超时和唯一发放技术用例通过。** 新世界为 `full/mods/star-rail-express/build/c04-02/`，其 `reports/settlement.xml` 中唯一用例通过。`logs/c04-02.log` 以 BUILD SUCCESSFUL 结束。SRE 从开发类目录运行，Core 与 Lottery 使用同一 full 副本的开发包，两个包的 SHA-256 前缀为 `94d9b44e4cea060f`、`fe5858fb8a2792d3`。

| 关联项 | 观测值 |
| --- | --- |
| 同一服务器 tick | `40`，标准刀击后时钟归零，实际判定 TIME |
| 开局请求 | `e2d2e1c4-23c9-4485-8624-3bb36fc3dc26` |
| Core 结算键 | `minecraft:overworld\|40\|1797749198310` |
| Lottery 局号 | `6d6a9682-77e0-4f86-a912-1874bfff7976` |
| 平民 | `296f1ac2-ee7d-4e65-abdc-d4d064d9b625`，死亡，获胜，胜场增加 1 |
| 杀手 | `769d3c20-09cd-452e-9d89-2a80d5880fc4`，存活，落败，败场增加 1 |
| 每日领奖业务键 | `habitrain_lottery:daily_task:play_matches:20807`，只出现在平民账户，发放键与收据各一次 |

1. 实际顺序为 `death → bounty → allow → before → finalize → end → core → stats → settled → settled → store → complete`。Core 在 AFTER_WIN_STATS 阶段中先于测试监听器发布一次结算，两个 settled 分别对应两名玩家。重复调用停局及收尾后仅一轮结束，角色表清空，会话释放。
2. `logs/c04-02.log` 第 295 行为刀击，第 298 和 325 行分别为环境未就绪与就绪的 TIME 通知，两人均在发送范围内。第 300 行仅一次停止，第 306 行只确认保存一次，第 326 行打印同一组标识与顺序。未把分阶段通知当作重复结算，也没有推断客户端显示效果。
3. 索引与局实体各一份。回放中的 `starrailexpress:knife_stab` 来源和目标与两人 UUID 一致。实体包括一次 GAME_START、一次 PLAYER_KILL、一笔击杀奖励明细及一条 ECON_SUMMARY。杀手收到 100 金币，与 L1 余额提交和 Lottery 汇总一致。
4. 服务器结束 tick 消费进度后，平民从 2 到 3，杀手从 0 到 1。平民达标前拒领，达标后领取一次并拒绝重复领取。杀手仍被拒领。落盘绿苹果分别为 60、0。两人均无未决收据或待领取标记，待发目录无遗留意图。此结果覆盖显式启用的测试任务，未改正式默认值。
5. 停服后两次只读核验输出完全相同，保存在 `audit/c04/c04-02.json`。另在临时副本逐个改变一处输入，20 项全部被拒绝，涵盖错误 XML、Core 阶段或时钟不符、顺序颠倒、重复确认或索引、错误赢家、重复击杀或金币明细或汇总、回放错人、资产及配置不符、重复收据或发放键、缺领取标记、未决领取或收据、未达标却获奖、遗留待发记录。结果见 `audit/c04/check-changes.log`，原证据摘要未变。

| 关键输入或证据 | SHA-256 |
| --- | --- |
| `SettlementGameTest.java` | `5238542306782fb4600733004de2b68d27e2186ca5a831f5edb79b1f089946f1` |
| `settlement.init.gradle` | `d4d2eb3e7ccc637df16d0ac148891f14d37a21dd0829e729584c27c5e50b8d49` |
| `daily_tasks.json` | `b98a3c6099fb5f380a5a226f794d56354ab4efb978f6071aef9d02418103d5f6` |
| `verify.py` | `f6dbed210953766dbbc0767b8d3e4ef78482b9b587a2e2ab90c5eb4dfbe4066d` |
| `logs/c04-02.log` | `5d823472de47ad700132b4cd620fb1d0b6a1e9850605d9af8b809d9d7b71a9f1` |
| `reports/settlement.xml` | `313b0f355a8c2af0e05364011099e0eafbfade93b3509b5cad2887107383f1df` |
| `game_replay.json` | `ac822a63f7c045fbc6cf00c0d5760735d85b2c21eed2381aeafa2c60f636f9f8` |
| Lottery 局实体 | `5582bf33f546c1b1945c92478575c936073f6093ad7a03c5c82e52b415701ad6` |

## 复现

以下 Linux 或 macOS 示例使用本轮已编译的隔离副本、独立 Gradle 目录与 Maven 仓。需有同一组合产出的两个开发包及 Core 的玩家动画库。选择未用过的运行名，不要在其他构建使用相同缓存时并发运行。

```bash
root="$PWD"
base="$root/build/sre-20261220"
suite="$root/verification/sre-refactor/settlement"
run=c04-replay
cd "$base/full/mods/star-rail-express"
GRADLE_USER_HOME="$base/gradle" ./gradlew runServer --no-daemon --offline --max-workers=1 \
  -Dmaven.repo.local="$base/maven-full" -PlifecycleGameTest \
  -I src/gametest/lottery.init.gradle -I "$suite/settlement.init.gradle" \
  -PsettlementRoot="$suite" -PsettlementRun="$run"
python3 -B "$suite/verify.py" "build/$run"
```

校验脚本只读 XML、日志、原始回放、索引、局实体、测试配置和两个账户，输出业务键及文件 SHA-256。它只适用于此单局、空白世界的夹具。
