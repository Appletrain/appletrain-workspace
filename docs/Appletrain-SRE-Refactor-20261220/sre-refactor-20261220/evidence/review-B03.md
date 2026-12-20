# B03　FR04 断线并发修复独立技术复核

2026-12-20，复核人 Audit。此次只读审查工作区源码、断言和诊断点，未执行构建、联网或启动客户端。20 项仍限独立试验，正式范围待审。本文补充[早期会话与任务复核](review-AB.md)，不签批阶段或发布。

## 初审结论

L1 断线死亡、可见性和商店三个入口已转到服务端线程。Core 的 9 个业务监听器均使用统一调度，死亡事件与扫描同时认领时只允许一个成功。**初审仍发现其他 L1 角色监听器直接修改状态，以及两层对迟到回调的处理范围不一致。** 这些是源码层可到达的风险，未据此认定现场已经发生错局、重复死亡或账目损失。

为便于并行修改后区分版本，初审使用以下 SHA-256 前 12 位。

| 文件 | 版本 |
| --- | --- |
| `GameLifecycleManager.java`、`GameSession.java` | `7c513b2180e2`、`9d31bc4f28a4` |
| `PlayerConnectionHooks.java`、`SREEventRegister.java`、`SREPlayerShopComponent.java` | `5d03f13e53f2`、`0d2b20a10b12`、`5800759f657c` |
| `RefactorGameTest.java`、`S3GameplayAndNetworkGameTest.java` | `01ab33d93eae`、`3ba780799620` |
| `ServerDisconnect.java`、`LustRestrictionService.java`、`LustRestrictionStateTest.java` | `88d661451ea2`、`f3bcde8638ed`、`97dd0abccb84` |
| `verification/sre-refactor/challenge/java/test/challenge/ChallengeServer.java` | `902bea6e015d` |

## 风险及处理建议

1. **高风险，仍有服务端线程之外的写入路径。** L1 的 `src/main/java` 有 42 处直接注册，41 处短名和 1 处全限定名。3 处调用 `executeDisconnect`。其余 39 处不全是有害写入，以下三处足以影响玩法或状态同步。若断线事件由网络线程发出，直接回调可在较早注册的排队回调之前执行。建议服务端写入统一经受保护的注册入口，并用结构检查阻止新增绕行。
   - `MafiaManager:117–122,215–249` 在教父退出时修改两个 HashMap、变更其他玩家角色、写回放、清物品。
   - `BuilderPlayerComponent:43,51–55,186–218` 在退服时清空 `builtWalls` 并同步移除墙体，服务端 tick 同时遍历同一个 LinkedHashMap。
   - `SyncedPlayerEffectService:182–188,222–251` 直接调用 `TRACKER.removePlayer`，`SyncedEffectTracker:115,241–250` 的 HashMap 同时由 tick 对账、遍历和清除。另有 `NRGameStateEvents:393` 仍重复调用包会话清理，不能仅凭 `SREEventRegister` 已调度判断所有调用都在主线程。
2. **连接级与局内清理的期限不同。** L1 的 `executeDisconnect:60–71` 在当前会话改变后跳过整个闭包。因此旧局结束或大厅开局可能同时跳过 `SREEventRegister:163–167` 的监控和场景任务清理。两处状态均以 UUID 为键，需核实迟到回调仍能释放旧连接资源，同时不能删除替代连接的资源。当前 L1 接口只收到玩家对象，同一实体换 handler 的情形也未单独核验。建议将连接身份与回调所属局分别校验。
3. **Core 的模式离开与回放使用回调执行时的当前局。** `ServerDisconnect:9–18` 防止旧玩家实例污染当前在线替代实例，并允许玩家表已摘除时完成清理。若排队后切局且玩家表为空，`LifecycleEventsRegistrar:456` 经 `ActiveModeForPlayer:54–80` 可能选中新的同维模式，或回退到唯一活跃模式。`MatchReplayRecorder:151,285–288` 也读取执行时的 `current`。`MatchVoiceRecorder:932–949` 在核对发言成员之前可能给缺失的 UUID 建离线片段。建议对模式和录制回调携带只读的原局标识，保留休息区回原局的语义。传输、限流和握手等连接清理应独立处理。

## 已核对的保护与测试边界

- L1 的 `current`、服务代次、`GameSession.phase` 与任务组可跨线程读取。服务端执行时复验线程、服务代次、当前会话、实体所在世界、世界实例和同 UUID 在线对象。`PlayerConnectionHooks` 的强制死亡和角色数据清除、`SREEventRegister` 的可见性与退出事件、商店的会话快照均在回调内完成。商店还检查阶段，`ShopRound.active` 要求本世界且 ACTIVE，重连快照一次取出，并校验角色。
- Core 的 9 个接入点为 `LifecycleEventsRegistrar`、`DollTailorService`、`DroneOperatorService`、`IdiotService`、`LustRestrictionService`、`EliminatedRestAreaService`、`MatchReplayRecorder`、`ReplayArchiveService` 和 `ReplayBoardService`。辅助类在服务端检查 handler 与旧玩家的双向引用和在线对象。休息区清除占用但保留本局淘汰记录，重连任务解绑保留活动任务。
- `LustRestrictionService:89–134,224–247` 先记录死亡再发布原局索引，空键短路。事件与逐 tick 扫描在同一同步方法中认领，只有扫描成功认领才计入恢复次数。`LustRestrictionStateTest:79–108,139–156` 有异维重复、双线程屏障、空键、复活和重复清除断言。它未覆盖复活、清局与写入任意并发，后两类操作仍需依赖服务端串行契约。
- `RefactorGameTest:79–122` 用后台线程入队并等待服务端队列经过标记，检查普通回调在主线程执行一次、切局后丢弃、当前主线程直接调用。此测试没有让两个同 UUID 的连接与排队回调真正交错。建议补旧实体已从列表移除、同 UUID 新连接已上线、服务端代次改变和同维世界更换四组对照，并观察实际角色、余额、回放及清理次数。
- `S3GameplayAndNetworkGameTest:135–138,306–473` 分开了百格范围计数与跨 tick 网络用例，检查效果增删、静态期无重复发包、迟到旁观者开始追踪后的同步。该用例未制造网络线程与效果表清理并发。其 `registerSkipPredicate` 限于 `s302_` 测试玩家，但每次执行会向静态列表追加谓词，同一 JVM 重跑时宜仅注册一次。
- `ChallengeServer:130–135,167–174` 记录断线死亡线程并在离线屏障核对累计次数。F 和混装期待一次，G 的持有者与反向目标先后离线时期待一次、两次。客户端等 `offline-` 标记后才重连，能验证普通重连，无法覆盖清理前抢先重连。建议同时绑定受害实体和当前步骤，在结束时再次核对计数，防止其他对象的事件或迟到重复抵消漏记。

## 复查方法

以下结构查询可在工作区根目录只读执行。第一条按接收者筛选服务端事件，注意包含全限定名的注册。第二条核对 Core 的业务接入点。代码变化后以实际查询和对应工作树摘要为准。

```bash
ast-grep run -p '$EVENT.DISCONNECT.register($$$ARGS)' -l java mods/star-rail-express/src/main/java mods/habitrain-core/src/main/java --json=stream | python3 -B -c 'import json,sys; print(*[(r["file"], r["range"]["start"]["line"]+1) for r in map(json.loads,sys.stdin) if r["text"].split(".DISCONNECT")[0].endswith("ServerPlayConnectionEvents")],sep="\n")'
ast-grep run -p 'com.habitrain.core.internal.ServerDisconnect.register($$$ARGS)' -l java mods/habitrain-core/src/main/java
```

本次未独立执行 FR04 的 GameTest、JUnit、挑战客户端或两次集成服换世界。运行结论须以对应版本实测材料为准，不能从断言文本推定。

## FR05 预检复核

2026-12-20，Audit。FR04 所列直接写入、迟到回调跨局、断线死亡错认三项在 FR05 均已见对应保护。复查时另发现维修锁、统计和挑战原件三处缺口，已反馈并核对后续修正。**同一局内新连接先于旧连接清理的商店交接仍需专门验证。** 这次仅执行静态检查和内存构造的证据检查，未运行 Gradle、客户端或测试服。20 项仍限隔离试验，正式范围与阶段签批待审。

### 调度、分类和边界

沿用上文第一条结构查询，两个模块 `src/main/java` 中仅余各自的 `ServerDisconnect` 直接注册服务端断线事件。进一步按方法名分别查询 `ServerDisconnect.round($$$ARGS)` 等调用，Core 的查询需使用全限定名 `com.habitrain.core.internal.ServerDisconnect`。下表计数单位为调用点，含商店补丁前后的变化。

| 模块 | handler | connection | round | assignment |
| --- | ---: | ---: | ---: | ---: |
| L1 补丁前 | 1 | 9 | 32 | 1 |
| L1 补丁后 | 1 | 9 | 32 | 已删除 |
| Core | 0 | 3 | 7 | 0 |

- L1 在服务端执行闭包前检查服务代次。仅 `RoleCatalogSync.SENT` 按 handler 删除自身键。其余闭包还核对玩家与 handler 的双向引用、在线同 UUID 的对象身份。大厅和跨局仍需处理的连接清理包括监控、场景任务、角色权重及同步效果。死亡、回放离开、角色可见性、黑暗计时、黑手党交接和建筑墙体均限定会话及世界实例。商店原先再核对阶段，后续改动见下文。
- Core 的 9 个业务类有 10 处注册。`LifecycleEventsRegistrar` 将连接资源与局内模式、投票分开，两个回放传输服务独立清连接，录制离开和休息区等使用局内回调。`SingleMatchGate` 的服务标识、局号和维度区分同维新局，允许同一轮投票到运行的阶段变化。大厅经历整局后即使回到大厅，也不复用旧快照。
- 实跑 `python3 -B scripts/check_l1_l2.py` 通过源码检查，`python3 -B scripts/test_check_l1_l2.py BoundaryTests.test_network_thread_disconnect_requires_scoped_cleanup -v` 通过 1 项。检查器忽略注释及字符串，拒绝非指定类直接引用服务端断线字段。单测另用合成常量池核对字段引用，未扫描本轮产物。通配静态导入后只写短字段名的情形仍依赖产物检查。选错调度方法也需业务测试判定。
- `RefactorGameTest:79–170` 覆盖后台排队、主线程直接调用、切局后连接清理、handler 失配、服务代次变化、玩家表摘除与替代登录。`ServerDisconnectTest` 验证 Core 快照归属。两者尚不能证明真实监听器的执行顺序和业务交接。建议另测同维世界实例替换、同局阶段改变时商店快照失效、Core 同 UUID 替换及旧玩家已摘除两条实际入队路径。

### 业务交错和补丁复查

1. **维修退出需跨局完成。** 初见 `LifecycleEventsRegistrar` 在局内闭包调用 `RepairModeManager.onPlayerDisconnect`。大厅断线后若投票先开始，闭包过期，快速重连还会令每 20 tick 的离线检查失去触发条件。复查时维修退出和角色动作序列窗口已移到连接闭包，`RepairModeManager:94–101` 的 JOIN 先收尾同 UUID 遗留维修记录，再处理待恢复。应验证旧锁释放、创造权限撤销及背包仅在安全大厅恢复一次。
2. **快速重连复用脏统计。** 初见 `PlayerStatsManager.onPlayerJoin` 重用旧 Entry 并重新从磁盘覆盖。若替代登录先完成，旧回调正确拒绝触碰替代玩家，但最新统计也未获一次断线保存。复查时 `loadLocal` 已跳过已加载的 Entry。新增 `PlayerStatsManagerSnapshotTest.reconnectBeforeQueuedDisconnectRetainsDirtyStats` 先存 1 局，再累计到 2 局，校验重用后仍脏、保存后重新加载仍为 2。此处仅核对断言。
3. **商店快照存在未覆盖的顺序。** `SREPlayerShopComponent:601–634,731–734` 仅在旧断线回调内写同局余额、支出及购买冷却快照，常规 NBT 不保存。若同 UUID 替代玩家已 JOIN，旧回调在 `ServerDisconnect` 身份检查处丢弃，JOIN 又可能已读到空快照。`ShopRound.Account` 的限购和待核对集合独立留存。`OfferGameTest:257–280` 验证的是先关闭旧连接再新建实体。建议反向安排旧回调排队、新实体 JOIN、旧回调执行，然后复活，核对余额 1500、支出 500、冷却按经过的 tick 递减、旧报价失效和原档仍限购。若没有顺序保证，可由局内账户在 JOIN 完成同角色的一次性交接。此项为条件性源码推断，尚未在真实连接上复现。

### 挑战断线归因和离线反例

`ChallengeServer:130–149,172–180,209–225` 在发步骤信号时保存首位玩家对象，断线事件同时核对主线程、对象、序号和当前步骤。离线屏障与结束位置再核对累计次数。F 及混装期待 `leave` 一次，G 依次期待 `g_owner_leave` 和 `g_reverse_target_leave`。客户端等待离线屏障后重连，不能据此推定抢先登录顺序也通过。

对 `verification/sre-refactor/launcher/evidence.py` 使用内存中的 `challengeserver.challenge` XML、三端摘要和观测文本，分别测 `f`、`both_ab`、`g`。旧版 `0a0d0fe4087b` 每个变体 6 组。正常 3 组通过，死亡对象错误、线程错误、保留观测但缺死亡共 9 组受阻。**删除服务端观测并缺死亡、删除首客户端重连标记两类共 6 组曾误收。**

更新版按 XML 用例确定挑战，核对三端原件、步骤、死亡序列和三端重连计数。复验保留实际 `pair.summary` 和 `evidence.pair`，仅以内存替代文件系统、XML 读取和输入包核对。每个变体增加第二客户端原件与摘要不一致的反例。共 21 组，3 组正常通过，18 组反例全拒。此结果仅描述证据检查器行为，不代表三端已运行。

### 复核版本

以下为工作区文件 SHA-256 前 12 位，供并行改动后区分本次结论。

| 文件 | 版本 |
| --- | --- |
| L1、Core 的 `ServerDisconnect.java` | `205d583e90f5`、`375b413f14c9` |
| `RefactorGameTest.java`、`ServerDisconnectTest.java`、`scripts/check_l1_l2.py` | `e83215edee56`、`0f29c8af48ad`、`69af0bb290ee` |
| `LifecycleEventsRegistrar.java`、`RepairModeManager.java` | `3af08dc1a6cc`、`e42689757bc9` |
| `PlayerStatsManager.java`、`PlayerStatsManagerSnapshotTest.java` | `83d9eaf484ae`、`cd38286c6f8a` |
| `SREPlayerShopComponent.java`、`ShopRound.java`、`OfferGameTest.java` | `6b42c119cebf`、`4579f4708b24`、`2802c6347437` |
| `ChallengeServer.java`、`launcher/evidence.py`、`launcher/pair.py` | `d1b00ffd6b65`、`7fa88fb126df`、`3d719f641f8f` |

### 商店补丁复查

`SREPlayerShopComponent.java` 更新至 `527e5d69b984`，在 `ServerEntityEvents.ENTITY_UNLOAD` 判断 `UNLOADED_WITH_PLAYER` 和玩家表仍指向旧实体时，立即按当前世界、活动局和角色保存快照。L1 `ServerDisconnect.java` 更新至 `dcade762968c`，删除商店使用的 `assignment`。因此快照不再依赖排队的断线回调，补丁后重新运行源码边界检查通过。

`OfferGameTest.java` 更新至 `7ee5c93db10f`。新增 `vanillaRemovalBeforeDisconnectKeepsLiveBalance` 通过后台关通道、主线程先摘除旧实体并放入替代实体、最后排空队列，核对余额、支出、冷却和无第二份残留快照。该测试已覆盖上文提出的反向顺序。仍需实跑确认玩家实体卸载时的移除原因、UUID 索引顺序及普通重连均符合预期。

## FR06 后续复核 · 维修退出与新连接交接

2026-12-20，独立复核人 Edges。沿用前文的断线审查范围，核对工作区源码、集成方保存的日志与原始 XML。这里的结果属于修复过程中的隔离验证，不给 FR06 原件回填通过，也不代替新冻结验收。复核人未启动 Gradle、客户端或远程任务。

### 顺序与失败对照

原 `logs/fr06-core.log` 第 3503～3546 行显示，维修模式已退出、背包恢复已记录，紧接着新连接的 7 个绿宝石断言失败。FR05 同一断言曾通过。当时两层都使用 Fabric 默认 JOIN 阶段。L1 的 `PlayerConnectionHooks` 会清理普通对局服登录库存，`PlayerJoinUtils` 在非对局定位时又清一次，约 100 毫秒后的定位重试还会重复清包。旧 Core 若先交付，紧随其后的默认清理会覆盖它。若 Core 后交付，又可能在局中覆盖先设好的旁观模式。

实际 Loader 0.18.4 的 `FabricLoaderImpl` 在开发模式打乱模组顺序，`ModResolver` 默认按 ID 排序。常规启动时 `habitrain_core` 排在 `starrailexpress` 之前。两次对照均关闭随机顺序，以 `fabric.debug.loadLate` 指定末加载模组，并以日志中首次 `[SHOP] Register Role Shops` 和 `Registered MatchEvents bridge` 的位置交叉核对。表中路径相对 `build/sre-20261220/logs/`，摘要均为 SHA-256 的前 12 位。计数逐条读取 `testcase`，未计入留存的 `previous-xml`。

| XML | 实际先加载 | 通过 / 总数 | 失败点 | 摘要 |
| --- | --- | ---: | --- | --- |
| `phase-red-habitrain_core.xml` | L1 | 128 / 130 | 旁观被覆盖、延时定位丢包 | `0a48533b5ece` |
| `phase-red-starrailexpress.xml` | Core | 128 / 130 | 初始化阶段提前归还、登录后 7 个绿宝石不符 | `8f6b6d087acb` |
| `phase-green-habitrain_core.xml` | L1 | 130 / 130 | 无 | `a42e07230017` |
| `phase-green-starrailexpress.xml` | Core | 130 / 130 | 无 | `53a5530517c5` |
| `depart-red-habitrain_core.xml` | L1 | 130 / 133 | 断线和停服时旧实体提前领取、刷新中取消仍能飞行 | `4c1ef604bd7f` |
| `depart-green-habitrain_core.xml` | L1 | 133 / 133 | 无 | `a1fa2f7c5f5d` |
| `depart-green-starrailexpress.xml` | Core | 133 / 133 | 无 | `b15bf882dff9` |

### 修复与覆盖边界

- 本轮首个离线交接版本中，`RepairModeManager.java`、`SREGameModeBase.java`、`PlayerJoinUtils.java`、`CoreRestAreaGameTest.java`、`RepairModeManagerTest.java` 的摘要前缀依次为 `83a60fda0d60`、`34126dcda91f`、`dbeb357b2076`、`92f8978a2768`、`c501cf1a68e7`。上述五份工作区文件与 `build/sre-20261220/dev` 中对应副本逐字节一致。
- JOIN 在默认阶段前收回创造并清除维修所得，默认阶段后才考虑归还。任一维度处于 `STARTING`、`INITIATING`、`ACTIVE` 或 `STOPPING` 均阻止归还，旁观、休息和淘汰也会阻止。来源维度不可用时，离线记录携带原维度与参与标记，只在来源可用时重试。延时定位使用当前在线玩家、原玩家对象和原世界实例判等，并排除休息中的玩家。重试已不清库存。
- `disconnectBeforeRemovalWaitsForNewConnection`、`stopBeforeRemovalWaitsForNewConnection` 在旧实体仍可见时调用断线和停服清理入口，额外推进一次刷新，再移除旧实体并以相同身份登录。待撤权记录只允许新 JOIN 解锁，旧实体不能提前领取。在线刷新到冒险的中间一步取消维修时，原先为飞行保留的两个能力位都要撤销。
- 延时回归直接调用定位方法，局中回归主动切换游戏状态和模式，停服回归直接调用 `resetAll`。这些测试覆盖对应的交接顺序，未实测完整 100 毫秒排队、跨维度重试、网络断线与真实关服重启。休息区胜负用例也未模拟带维修快照的休息玩家。
- `departbuild-habitrain-core.log` 成功。检查同次 `dev/mods/habitrain-core/build/test-results/test/TEST-com.habitrain.core.game.sre.mode.RepairModeManagerTest.xml`（`c6d0d0a85269`），7 项全部通过。新增三例核对坏文件保留与切世界隔离、写入受阻后重试并重读原参与状态、同一 UUID 重复记录不可覆盖。写失败用例显式再次调用保存方法，未推进 100 tick 自动重试计时。

### 掉电和坏文件的边界

复核 `83a60fda0d60` 时发现一条异常路径。`CommandRegistrar:198–218` 允许管理员指定其他在线玩家进入维修。仅通过独立恢复文件追踪维修身份时，离线分支把快照留给新连接，旧实体仍可保持创造。Minecraft 1.21.1 字节码中，`PlayerList.remove` 先保存玩家，`MinecraftServer.stopServer` 也会保存所有玩家，`ServerPlayer.storeGameTypes` 会写当前模式。隔离世界的 `force-gamemode=false`。如果独立文件损坏或连续写入失败直至停服，重启后可能无该 UUID 记录，旧版 JOIN 不收权，L1 的大厅定位也会保留创造。此项为源码和字节码判断。

后续 `RepairModeManager.java` 的 `d000084f0645` 在改变参与状态、清包或切换创造前，先加入可随玩家 NBT 保存的 `habitrain_core:repair_active` 标记并保存原快照。添加标记或保存失败即拒绝进入。新 JOIN 遇到有标记但无独立记录的玩家，仍收回该次授权并清理维修所得，失败时断开。无标记且无待恢复记录的普通管理员不受这条补救路径影响。该保护只对带有记录或新标记的玩家有效，无法从已丢失的独立文件中凭空复原物品。

交付前先确认待恢复记录可从磁盘移除，写失败放回内存，脏状态每 100 tick 尝试保存。这样可以阻止写失败后立即发放，再由旧记录重复发放。独立文件移除与玩家存档刷盘之间仍有掉电窗口，现有证据不足以断言跨任意崩溃都能无损交付。

### 归还前再次断线

`d000084f0645` 中首次局内重连收回创造后，待恢复记录的 `needsCreativeRevoke` 已清除，活动维修表也已移除该 UUID。若在归还前再断线，`onPlayerDisconnect` 调用的 `exit` 会因没有活动维修记录提前返回。停服处理也仅遍历活动维修表。旧实体尚未从 UUID 表移除时，若恰在回到安全大厅后触发待恢复检查，快照仍可能交给旧实体。可在首次局中重连后保持玩家表不动，先断线或停服，再转入非旁观的大厅并推进刷新。预期旧实体收到 0 个，重连后新实体收到 7 个，取走 1 个再刷新应余 6 个。

补丁 `d9c832822e87` 在断线时把尚未交付的原记录重新标记为等待下次 JOIN，保留快照和来源。停服时也对全部待交付记录执行同一操作。普通刷新不再兼任 JOIN 收权。新增 `repeatedDisconnectCannotConsumeDeferredInventory` 对应的测试文件版本为 `b23a2be98a7d`。

### 玩家存档交叉检查

从两份 `depart-green` 日志按测试名定位玩家身份，只读解析 `dev/mods/star-rail-express/build/lifecycle-core-world/world/playerdata/` 中对应的压缩 NBT。两种顺序下的 `repair_leave`、`repair_stop`、`repair_rejoin`、`repair_active` 共 8 对文件，旧版 `.dat_old` 的 `playerGameType` 均为 1（创造），新版 `.dat` 均为 2（冒险）。前三个场景的绿宝石从 0 变为 7。局中场景的钻石从 8 变为 0，绿宝石在主动取走 1 个后余 6 个。由此确认旧实体确会把创造状态写入玩家存档，且两组实跑在记录完整时都完成了交接。

两份 `tag-green` 的旧存档和新存档均验证了玩家标记的独立性。`repair_orphan` 只带维修标记和对照标签，没有待恢复快照。重连后创造变冒险，维修标记移除，对照标签保留。`repair_admin` 无维修标记，前后均为创造且保留对照标签。`repair_capacity` 的 1,024 个标签槽位已满，拒绝进入维修后仍为冒险，背包有 7 个绿宝石。

### 新增样例与实跑结果

`tag-green` 使用 `d000084f0645` 和 `b23a2be98a7d`。两份报告均保留原 133 项并增加 3 项。**两份整体均失败**，仅二次断线失败。日志第 358 行和第 304 行均显示旧实体提前领取，两份 `repair_repeat` 末次存档也确实各有 7 个绿宝石。下表按 XML 实际结果计数。

| XML | 实际先加载 | 通过 / 总数 | 失败点 | 摘要 |
| --- | --- | ---: | --- | --- |
| `tag-green-habitrain_core.xml` | L1 | 135 / 136 | 二次断线 | `729fe1c05d92` |
| `tag-green-starrailexpress.xml` | Core | 135 / 136 | 二次断线 | `055194220df2` |
| `repeat-green-habitrain_core.xml` | L1 | 137 / 137 | 无 | `fd950d44e53e` |
| `repeat-green-starrailexpress.xml` | Core | 137 / 137 | 无 | `8c021a777afc` |

最终交接补丁核对了 `RepairModeManager.java`（`26dd0ebc01f0`）与 `CoreRestAreaGameTest.java`（`7631559cb9ed`）。工作区与本次运行副本一致。新版本保留二次断线的等待标记，普通刷新还要求当前连接能接收消息。`closedConnectionCannotConsumeWhileDisconnectQueued` 用后台线程关闭嵌入式通道，再向主线程放入一个可观测的排队任务。检查连接已经关闭而任务尚未执行后才转入大厅，先查旧实体无原库存，再以同一身份重连，排空回调后核对新实体的原库存、维修所得及后续刷新。

`repeatbuild-habitrain-core.log` 构建成功。同路径 `RepairModeManagerTest` 的 JUnit XML 每次重建会更新，本次摘要前缀为 `ab4e2606b282`，7 例通过、零跳过。两份 137 项报告均完整包含上一批 136 个测试名。新增排队用例和二次断线用例均通过。两种顺序下的 `repair_repeat`、`repair_closed` 玩家存档还显示，第二个离场实体背包内没有绿宝石，最后一个实体取走 1 个后余 6 个，均无维修时加入的钻石。

`repeat-green-starrailexpress.log` 中 DataSync 报 Mojang 会话服务器不可达并停用在线功能。上述结果限本地专服嵌入式连接，不覆盖在线认证。**本次核对的两个加载顺序、维修标记及重复断线场景均已通过，未发现仍能复现的高优先级缺陷。** 整机掉电与真实跨进程恢复仍按上文限制保留，正式签批另行处理。
