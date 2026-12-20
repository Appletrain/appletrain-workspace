# B 开局和会话技术验证

隔离组合 `FR07-896a634b3a64`，执行 Codex。前置清单待审。独立复核人 Audit 的原始反例和复测见 [review-AB](review-AB.md)。保留[首轮记录](verification-fr01.json)，用 [FR07 三套 GameTest](verification-fr07.json) 重新核对旧用例集和新增回归。连接与登录复核见 [B03 缺口](GAP-B03.md) 和 [两种事件顺序](review-B03.md)。

## 启动、拒绝和释放

L1 的 GameSession 持有本次请求标识。开始、排队、确认和失败需要匹配所属请求。GameLifecycleEvents 的 RESERVE_START 与 START_RESOLVED 分别传递预留和结果，旧版 ALLOW_START 及确认通知仍可用。Core 的 MatchLifecycleHooks 和 SingleMatchGate 在同一服务线程确认维度、请求和预约。原生命令与投票走相同入口。Core 看到 ACTIVE 的下一个服务端 tick 才可通过 MatchAssignment 发起要求 RUNNING 的操作。

| 时点 | 允许的转换和清理 | 回归 |
| --- | --- | --- |
| 直启确认拒绝 | 释放本次准备状态和计时，失败通知一次，可立即重试 | directConfirmationVeto、repeatedNativeStartsAfterFailure |
| 同 tick 投票与直接启动 | 只允许一个所有者，拒绝方不得撤销已持有的预约 | voteAndCommandRace、staleFailureAfterReplacement |
| 加载或初始化失败 | 失败回滚只影响所拥有的名单、投票和队列。即使清理回调异常仍完成释放 | voteMaps、voteLateInitializationFailure、rollbackWithThrowingDisposer |
| 准备超时 | 准备累计超过 6000 游戏 tick 时检查请求归属后退出。这个上限按五分钟设计，慢服实际墙钟时间可能更长 | lateTimeoutDoesNotTakeNewRequest、cancelEachStartTask |
| 原玩家跨局或换世界 | 旧请求的任务与回调不再可用。大厅任务独立保留 | previousRoundPlayerCallback、e7a-vote、e7a-world |

两组连续十局分别走原生开始函数、投票与直接开始竞态，未模拟十次键盘输入。换世界使用测试服务器客户端副本，投票探针在两个世界分别拒绝、重试并进入活动局，结算一次后检查大厅。L1 独立探针检查切换时的清理和座位。两份本轮结果文件均为 PASS，见 [E 的服内复核](E.md#fr07-测试服务器复验)。官方环境的人数、地图加载耗时与异常上限仍需现场复核。

## 兼容和恢复

新 Core 的 Fabric 清单要求 L1 提供 `starrailexpress_lifecycle_v2`。两个部署方向的脚本检查及旧版限制见 [A](A.md) 与 [独立复核](review-H.md)。若有永久占用，保留请求 ID、维度、预约阶段、队列和模式记录，暂停新开局。按 [RELEASE](../RELEASE.md) 还原双端成套输入。不能凭同版本号混用新旧桥接。
