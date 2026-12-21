# Appletrain｜L1 与 L2 性能分析及推进计划

**评审日期** 2026-12-13　·　**当前阶段** 已修复审核发现的 7 个问题并复跑 91 模组长窗口对照。**14 / 16 项已验收**，S5-01 的 Tab 帧时间和 S5-03 的移动场景渲染仍待验证。详见[交付记录](./l1-l2-delivery-record.md)。

| 分层 | 仓库 | 评审版本 | 重点 |
|---|---|---|---|
| L1 | [star-rail-express](../../mods/star-rail-express/) | 5.0.0 · `4c43eef` | 地图重置、交互方块、玩家状态、网络、客户端实体 |
| L2 | [habitrain-core](../../mods/habitrain-core/) | 2.1.2 · `a372598` | 任务索引、回放、角色回调、乘员舱单、移动场景 |

**推进时使用 [Excel 进度表](./l1-l2-progress.xlsx)**。本文保留评审时的证据、建议和初始状态。后续在表内维护负责人、日期、状态、验证记录和阻塞原因，阶段进度按已验收任务数自动计算。源码链接适用于已同步两个子仓库的工作区，行号对应上表版本。

## 1. 优先解决什么

**第一批先测多人基线，再处理重复扫描、统计快照、重复同步和录像写满后的无效上传。** 这几项都有可计数的行为，适合逐项验证。随后用基线决定把更多时间投入地图重置、局内实体搜索，还是回放录制。

| 玩家感受到的症状 | 先检查 | 最能说明问题的指标 |
|---|---|---|
| 首次开局、切图时全服卡住 | 01 任务扫描、02 模板生成与重置 | 整图扫描次数、最长 Tick、确认开局到可操作的时间 |
| 开局顺畅，进入特定车厢后掉 TPS | 03 交互方块、11 角色回调 | 每 Tick 范围查询数、候选玩家数、回调累计耗时 |
| 经典模式越到后期越卡，录像提前中断 | 04 回放、12 对象分配 | 各类录像写入量、首次触顶时间、分配速率、回收后堆占用 |
| 周期性小卡顿、玩家越多网络越忙 | 05 玩家统计、06 效果同步 | 同版本序列化次数、每类包的次数与字节数 |
| 结算瞬间停顿 | 07 结算存储 | 主线程序列化及写盘耗时、结算最长 Tick |
| 按 Tab、靠近镜子或开启移动场景时掉帧 | 08 舱单、09 实体与镜面、10 场景 | 客户端 P99 帧时间、列表重建次数、实际绘制批次 |

### 当前证据与限制

- 已对 L1 的 2,125 个、L2 的 1,243 个主源码 Java 文件建立结构索引，并追踪重点调用链。共 3,368 个文件，未逐行审查全部实现。
- 现有生命周期日志能确认空任务点扫描重复出现。独立编码测试能确认指定负载下的录像写入量和触顶条件。两组证据见第 2 节和第 3 节。
- 尚未采集正式多人环境的 JFR、服务端 Tick 分布、实际带宽与客户端帧时间。下列优先级综合影响范围、频率和证据强度，实际收益以同场景对照为准。
- 本轮没有修改模组代码。已完成的三项调研工作不计入后续 16 项执行任务，进度比例也不代表工时占比。

## 2. 开局和局内的重点问题

### 01　P0 · L1 + L2　任务点重复扫描与缓存失效

**L1 的空结果会触发重扫。** [MapScannerManager](../../mods/star-rail-express/src/main/java/org/agmas/noellesroles/utils/MapScannerManager.java#L83) 将空任务点集合判作缓存加载失败。[开局监听器](../../mods/star-rail-express/src/main/java/org/agmas/noellesroles/utils/MapScanner.java#L40) 在加载或扫描结束后，如果集合为空还会再扫一次。完整重置结束时也会先调用[同一个扫描入口](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/game/ServerTaskInfoClasses.java#L97)。

| 已有测试日志 | 空结果记录 | 相邻记录对数 |
|---|---:|---:|
| `lifecycle-world` | 42 | 21 |
| `lifecycle-core-world` | 50 | 25 |
| `lifecycle-lottery-world` | 48 | 24 |

日志取自 L1 的 `build/<测试目录>/logs/latest.log`，按相邻两行含 `Scanned task points` 且三个计数均为零统计。日志会随本地测试覆盖。空图无法代表正式地图扫描耗时，记录对数也不能直接换算成节省的毫秒数。

**L2 的磁盘缓存可能长期被绕过。** [地图加载回调](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/mixin/MapManagerTaskIndexMixin.java#L13) 在成功加载时使目标维度索引失效。[维度槽位](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/task/CustomTaskBlockScanner.java#L163) 将 `allowDisk` 置为 `false`，存续期间未见恢复路径。[磁盘键](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/task/CustomTaskBlockScanner.java#L416) 使用固定的 `disk-v2`，不能单独证明同名地图内容没有改变。

**改法与验收**　区分未扫描、成功为空和失败。合并同一世界、维度、地图版本、范围和任务定义下的在途请求。先补可靠的地图内容版本或编辑失效信号，再允许复用磁盘缓存。保留 L2 每 Tick 2 ms、最多 8 个区段的分时扫描。分别验证空图、非空图、同名改图、换图失败和开局回滚。对每类索引，同一有效版本冷启动最多完整遍历一次，热命中不再遍历，索引内容与全量扫描一致。

### 02　P0 · L1　地图模板、区块加载和重置

[完整重置任务构造函数](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/game/ServerTaskInfoClasses.java#L52) 在模板未命中时同步调用 [bakeVolume](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/game/ChunkSectionPaletteResetEngine.java#L69)。后续恢复按数量分批，生成模板时仍可能在一个 Tick 内遍历整个区域。局部重置收尾在缺区块时还有成批的同步 `getChunk` 调用。

- **先减少重复查询。** 捕获与写回的内层方块循环会反复取区块。32 个完整非空气区段共 131,072 个方块位置，代表可能的查询次数，实际磁盘加载次数另计。按目标区块边界拆分并复用区段引用，覆盖偏移跨界的情况。
- **再控制尖峰。** 模板生成、恢复、状态方块复位分别试用 2～3、3～5、2 ms 的软预算，保留数量上限。共用主线程总预算，超时续做。区块未就绪时限量请求并等待，世界读写仍在主线程执行。
- **限制长期占用。** 模板缓存保留方块引用数组、方块实体 NBT 和复位点。按估算字节数淘汰闲置模板，保护正在使用的模板，地图编辑后失效。记录命中率与峰值。
- **验收。** 对比冷启动、再开同图和不同偏移地图的最长 Tick 与总等待时间。方块、方块实体、复位点和清理结果一致。[L2 投票进度](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/map/MapVoteLoadCoordinator.java#L322) 单调推进，取消后无迟到开局，重试可完成。

### 03　P0 · L1　交互方块的范围搜索

[EntityInteractionBlockEntity.tick](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/content/block_entity/EntityInteractionBlockEntity.java#L310) 在整体冷却判断后，先将方块包围盒向各方向扩大 100 格，再收集玩家。候选玩家的[条件判断](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/content/block_entity/EntityInteractionBlockEntity.java#L590) 可能再次统计全场人数或查询范围实体。

例如 50 个方块每 Tick 都参与检测，每个找到 30 名玩家，20 TPS 时每秒约有 1,000 次初始范围查询、30,000 次候选条件判断。此例用于估算工作量，地图实际密度待测。

**改法与验收**　先跳过无条件的无效搜索，保留必要的计时和红石维护。只在能证明语义等价时，按经过、距离、计时等条件缩小范围或调整检测时机。全局计数仅在世界状态未变时复用。对比优化前后的触发玩家、顺序、次数和冷却，覆盖 OR、NAND、NOR、随机、点击以及前一名玩家触发动作改变环境的情况。

## 3. 经典模式回放的容量与开销

### 04　P0 · L2　先停止无效上传，再减少持续分配

[MatchReplayRecorder](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/replay/MatchReplayRecorder.java#L109) 的完整录制针对 `MURDER` 模式。语音另受服务端配置和 VoiceChat 可用性影响。玩家轨迹通常每 2 Tick 采样，动作和角色变化可触发额外记录。客户端每 Tick 编码摄像机并与上次比较，变化时上传。

**独立容量测试。** 使用 L2 已编译的 [VisualFrames.Camera](../../mods/habitrain-core/src/main/java/com/habitrain/core/network/replay/VisualFrames.java#L15) 与 [VisualTape.Builder](../../mods/habitrain-core/src/main/java/com/habitrain/core/network/replay/VisualTape.java#L10)，按 20 TPS 模拟 24,000 Tick。每位玩家独立一个流，写入时持续改变偏航角，包含手部状态。每次摄像机编码 64 字节，事件头 7 字节。单流上限 16 MiB，整局视觉录像上限 64 MiB。

| 人数 | 每人每秒写入 | 第 10 分钟 | 第 20 分钟 | 首次触顶 |
|---:|---:|---:|---:|---|
| 20 | 20 次 | 16.25 MiB | 32.50 MiB | 未触顶 |
| 40 | 10 次 | 16.25 MiB | 32.50 MiB | 未触顶 |
| 40 | 20 次 | 32.50 MiB | 约 64 MiB | 第 23,629 Tick，约 19 分 41 秒 |

测试只写摄像机。静止去重会减少记录，HUD、粒子和世界事件会增加记录。表内为构建器逻辑写入量，网络流量、堆占用、压缩文件大小和正式对局时长需分别测量。

1. **第一阶段处理写满后的上传。** [服务端录制器](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/replay/MatchVisualRecorder.java#L200) 对不可写的流停止接收有效帧，[客户端](../../mods/habitrain-core/src/main/java/com/habitrain/core/scene/client/replay/ReplayVisualClient.java#L101) 仍可能继续编码并上传。复用现有停止会话消息，按局和玩家记录永久关闭状态，防止下一 Tick 重新加入。保留末帧和结束标记。验证单流写满不影响其他人，整局写满后不再上传，新局可以重新录制。
2. **第四阶段处理常态开销。** 记录摄像机、HUD、粒子和世界事件各自的字节数。复用未变的角色及手持物解析结果，减少临时集合和编码缓冲区分配。[语音位置历史](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/replay/MatchVoiceRecorder.java#L479) 已有距离与时间去重，先测长局留存量，再评估分段存储。地图捕获已按时间分片，可继续排查逐区段重复遍历方块实体。
3. **质量约束。** 首轮维持原有采样精度，检查快速转向、动作、复活、断线重连、画面结束和语音时间线。降低采样率或改变协议需单独比较质量与兼容性。

## 4. 网络、存储和客户端的后续优化

| 编号与优先级 | 当前行为与源码入口 | 建议改动与主要验收点 |
|---|---|---|
| 05 · P1 · L1 玩家统计 | [PlayerStatsManager](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/stats/PlayerStatsManager.java#L97) 在统计开启时约每 5 秒处理脏数据。存盘与发送可分别序列化，同一份 JSON 还会通过两个通道更新不同客户端缓存。 | 同一玩家同一版本只生成一次快照，复用给存盘和发送，错峰处理。保留两个接收器的兼容性，检查退出、重连和停服后数据。 |
| 06 · P1 · L1 状态同步 | [进入 ACTIVE](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/game/GameUtils.java#L573) 时紧接着调用同步，而 [状态设置器](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/cca/SREGameWorldComponent.java#L244) 已调用同步。[语音效果](../../mods/star-rail-express/src/main/java/org/agmas/noellesroles/voice/VoiceEffectSync.java#L31) 每 10 Tick 检查 14 种效果，存在时发给其他玩家。 | 先核对回调顺序并消除重复发送，再按效果变化与到期续期同步。40 人各有一种持续效果时该路径理论上为 3,120 次发送/秒。按真实覆盖率复测。保留新追踪补发、跨维度语音、旁观和[角色可见性](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/RoleVisibilityService.java#L94)。 |
| 07 · P1 · L1 + L2 结算 | [ReplayStorage](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/replay/ReplayStorage.java#L21) 在结算调用链同步写格式化 JSON。L2 同时整理轨迹与事件，部分压缩已在后台执行。 | 分开计时。优先将 L1 不可变快照送入有序后台队列，临时文件写完后原子替换。验证保存回调、快速连局、失败重试和停服落盘，旧局不得覆盖新局。 |
| 08 · P1 · L2 乘员舱单 | [交互界面](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/gui/ApplePassengerManifestScreen.java#L163) 和 Tab 速览渲染时[重建列表](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/gui/ApplePassengerManifestView.java#L729)，涉及角色、词条、排序和统计。 | 稳定数据按 Tick 或变更刷新，动画仍逐帧绘制。复活、附身、身份权限撤销时立即清除旧视图。比较 40 人开关 Tab 的 P99 帧时间及每秒重建次数。 |
| 09 · P1 · L1 实体和镜子 | [血迹检测](../../mods/star-rail-express/src/main/java/org/agmas/noellesroles/client/blood/BloodMain.java#L34) 开启时每客户端 Tick 遍历可渲染实体。[镜面](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/client/mirror/MirrorReflection.java#L94) 周期性遍历源区域，每 Tick 更新实体。 | 通过实体或区块进出维护索引，镜面按变化更新并错峰校验。验证视角切换、镜面移除、重连后没有残留副本或漏显示。 |
| 10 · P2 · L2 移动场景 | [SceneRenderRuntime](../../mods/habitrain-core/src/main/java/com/habitrain/core/scene/client/SceneRenderRuntime.java#L1017) 已有网格缓存、视锥裁剪、批绘制和显存配额。 | 先记录总批次、实际绘制批次、裁剪量、网格上传耗时和显存峰值。按瓶颈优化提交列表、透明排序或上传预算，复测多场景与光影兼容。 |
| 11 · P2 · L1 + L2 角色 Tick | [L1 世界循环](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/cca/SREGameWorldComponent.java#L527) 多次查询玩家状态。L2 已有[按维度和 Tick 的角色索引](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/behavior/RuntimeHookGates.java#L63)和[回调间隔](../../mods/habitrain-core/src/main/java/com/habitrain/core/role/behavior/RoleEventDispatcher.java#L528)。 | 结合 `/habitrain roleapi perf` 的调用次数和上次耗时，再采累计耗时及分位数。只对确认可降频的回调调整间隔。验证同 Tick 换角、死亡、复活和冷却精度。 |
| 12 · P2 · L1 + L2 分配与 GC | [玩家任务](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/cca/SREPlayerTaskComponent.java#L193) 每轮创建临时列表，[场景实例](../../mods/habitrain-core/src/main/java/com/habitrain/core/scene/server/SceneInstanceService.java#L200) 在有实例时重复创建维度映射。 | 用 JFR 分配采样排名，按需创建或在明确生命周期内复用。比较分配速率、GC 暂停和连续十局回收后堆占用。避免全局对象池引入跨局引用。 |

## 5. 六阶段推进计划

按一名开发者、测试环境和地图已就绪估算，共 **23～40 人日**。这是排期草案，未设定开工日、负责人或交付承诺。多人测试资源等待时间另计。第一阶段结束后，按实测热点调整后续顺序和投入。

| 阶段 | 任务编号 | 预计投入 | 阶段结束时应交付 |
|---|---|---:|---|
| S1 基线与首批修复 | S1-01 ～ S1-05 | 3～5 人日 | 基线记录、任务点索引验证、统计和同步去重、录像触顶停止上传 |
| S2 地图重置 | S2-01 | 4～7 人日 | 分时生成与恢复、区块复用、缓存上限、进度和回滚验证 |
| S3 对局与网络 | S3-01 ～ S3-03 | 4～7 人日 | 交互查询对照、效果包统计、角色回调耗时与时序回归 |
| S4 回放与结算 | S4-01 ～ S4-02 | 5～9 人日 | 录制分项预算、长局留存分析、结算存储和恢复测试 |
| S5 客户端 | S5-01 ～ S5-03 | 4～7 人日 | Tab、镜面与移动场景的帧时间对照和画面验证 |
| S6 回归与交付 | S6-01 ～ S6-02 | 3～5 人日 | 分配热点复测、多人和连续十局报告、版本与回退记录 |

### 项目拆分为六个部分（按依赖与模块边界）

除按时间先后划分为 S1～S6 外，从工程依赖、仓库边界和可并行度来看，全部 16 项任务可拆为 **1 个硬前置门禁 + 4 条可解耦主工作流 + 1 个统一收口**，共 6 个部分：

| 部分 | 定位 | 任务与对应方向 | 涉及分层 | 内部依赖链 | 独立成块的原因与核心风险 |
|---|---|---|---|---|---|
| 1. 基线与度量门禁 | 硬前置入口 | S1-01（基线） | L1 + L2 | 无（所有后续任务前置） | 先锁定版本、地图、人数与三轮原始基线，作为后续收益对照及投入权重调整依据。 |
| 2. 开局扫描与地图重置 | 工作流 A（开局/切图） | S1-02（01）、S2-01（02） | L1 + L2 强耦合 | S1-01 → S1-02 → S2-01 | 跨层耦合最深，涉及 L1 扫描/模板重置与 L2 任务索引、投票进度；须先建立版本/编辑失效机制，再做分时重置，防地图偏差或取消后迟到开局。 |
| 3. 局内服务端 Tick 与网络同步 | 工作流 B（TPS/带宽） | S1-03（05）、S1-04/S3-02（06）、S3-01（03）、S3-03（11） | L1 为主（S3-03 含 L2） | S1-04 → S3-02；其余依赖 S1-01 | 集中治理局内高频查询（交互方块、角色回调）与周期性广播（统计、状态、语音效果）；核心约束是玩法触发顺序与角色可见性权限不得回归。 |
| 4. 经典回放与结算落盘 | 工作流 C（长局/结算） | S1-05/S4-01（04）、S4-02（07） | L2 为主（S4-02 含 L1） | S1-05 → S4-01；S4-02 依赖 S1-01 | 解决 `MURDER` 长局录制触顶与结算同步写盘停顿；回放主体在 L2 闭环，结算须防跨局覆盖、停服丢档和回调乱序。 |
| 5. 客户端 UI 与渲染帧时间 | 工作流 D（客户端帧率） | S5-01（08）、S5-02（09）、S5-03（10） | L1 Client（S5-02）、L2 Client（S5-01/03） | 三项互不依赖，均依赖 S1-01 | 聚焦 FPS、1% Low 与 P99 帧时间，与服务端改动正交；重点防权限收回后视图残留、重连对象泄漏及光影兼容回归。 |
| 6. 分配/GC 治理与总验收 | 统一收口 | S6-01（12）、S6-02（总验收） | L1 + L2（含整合环境） | S2～S5 → S6-01 → S6-02 | S2～S5 会重写多条核心热路径，对象分配采样（S6-01）须在主体改动后统一收口；最终以连续十局和完整整合包验证完成交付。 |

**为什么 S1 提前抽取了多条工作流中的部分任务：** 方向 04（回放）拆成 `S1-05`（触顶即停上传）与 `S4-01`（常态编码与留存优化），方向 06（同步）拆成 `S1-04`（消除开局重复 ACTIVE 广播）与 `S3-02`（语音效果按变化/到期续期广播）。先在 S1 完成低风险、可精确计数的止血项并拿到 `S1-01` 基线后，再依据实测热点决定 S2～S5 的先后顺序或裁剪范围。

### 第一阶段按什么顺序做

1. **S1-01** 固定版本、地图、人数和配置，采集未改动版本的性能数据。先保留一次可复现的基线。
2. **S1-02** 增加空图、非空图、改图和回滚用例，消除 L1 重扫并验证 L2 缓存何时可重新使用。
3. **S1-03 / S1-04** 分开验证统计快照复用和开局状态同步去重，分别记录调用数与下行字节数。
4. **S1-05** 模拟单流及整局达到限制，确认客户端停止采集、其他玩家不受影响且下一局能正常开始。

每项独立保留修改前后数据、功能测试结果和可回退的版本。出现角色信息泄露、错误触发、回滚失败、存档丢失或回放损坏时，暂停该项发布并回退对应改动。

### 单人推进与多人并行分工

- **单人推进（23～40 人日）：** 按上表 **S1 → S2 → S3 → S4 → S5 → S6** 顺序执行；S1 结束后设立一次评审闸门，用实测数据复核 S2～S5 的排序与投入。
- **多人并行（2～4 人）：** 共同完成 `S1-01` 锁定基线后，按 4 条主工作流分仓并行，再在 S6 统一合流收口：
  - **跨层开局线（1 人/组包干）：** `S1-02 → S2-01`（L1 与 L2 强耦合，避免多人并发改动开局与重置链路）。
  - **L1 服务端线：** `S1-03`、`S1-04 → S3-02`、`S3-01`（纯 L1 改动），随后联调 `S3-03`。
  - **L2 回放与结算线：** `S1-05 → S4-01`（纯 L2 闭环），再协同 L1 完成 `S4-02`。
  - **客户端线：** `S5-01`、`S5-02`、`S5-03` 彼此独立，可按需穿插并行。
- **跨层协同约束：** L1（`mods/star-rail-express`）改动后须先发布到本地 Maven 再在 L2（`mods/habitrain-core`）联调验证；涉及跨层 Mixin 变更时执行 [check-upgrade-hotspots.py](../../scripts/check-upgrade-hotspots.py) 复核。

## 6. 如何验收和更新进度

### 测量方法

- **固定变量。** 记录两层提交、模组组合、硬件、JVM 参数、视距、光影、地图、模式、人数与录制开关。分别测 L1、L1 + L2，最后在完整整合环境复测。不同模组组合分别比较修改前后结果。
- **场景分组。** 冷启动和热启动分开，分别测大厅、同图再开、连续切图、交互密集车厢、经典模式录制、结算和十局连续运行。以 10、20、40、60 人为建议梯度，优先覆盖实际常用人数和高峰人数。
- **采样。** 建议同条件至少重复三轮，稳定局内每轮预热后采样 5 分钟，开局和结算单独记最大值及总时长。记录每轮原始结果并比较同场景中位数。独立长局测试覆盖录像触顶。人工模拟、自动客户端和真人对局分开标注。
- **服务端。** 20 TPS 对应每 Tick 50 ms。首轮建议目标为持续 20 TPS、平均 MSPT 低于 25 ms、P95 低于 35 ms、P99 低于 45 ms。根据硬件和基线校准，同时观察主线程最长停顿、分配速率和 GC 暂停。
- **客户端与网络。** 比较平均 FPS、1% Low、P99 帧时间、网格上传耗时、上下行字节数与分包次数。网络数据注明采集位置及是否压缩，录像逻辑写入量单列。
- **判定。** 主要指标改善应超过重复测量的自然波动。若性能差异无法复现，保留原始数据并标为待验证。即使耗时下降，功能或权限回归也不能验收。

### 构建与回归

改动 L1 后先在 `mods/star-rail-express` 构建并发布到本地 Maven，再在 `mods/habitrain-core` 构建验证。L2 供下游联调时也发布到本地 Maven。Linux / macOS 使用 `./gradlew build publishToMavenLocal --no-daemon`，Windows 使用 `.\gradlew.bat build publishToMavenLocal --no-daemon`。跨层 Mixin 改动执行工作区热点检查，交付前核对产物和本次启动的 Java 进程。

| 功能 | 可复用的现有测试 | 需要补做的运行验证 |
|---|---|---|
| 开局与扫描 | `GameStartRollbackTest`、`RoundLifecycleContractTest`、`CustomTaskBlockScannerTest`、`CustomTaskBlockDiskCacheTest`、`MapResetProgressPercentTest` | 开局取消、失败重试、同名改图、投票进度、不同维度 |
| 回放与录制 | `MatchReplayRecorderTest`、`ReplayPerformanceOptimizationsTest` | 达到限制、迟到包、断线重连、快速连局、时间线、保存失败 |
| 客户端与权限 | `ApplePassengerManifestLogicTest` | Tab 速览与交互切换、复活、旁观、附身、单机和独立服重连 |

### 审核后新增的正式回归

L1 原有服务端入口自动加载 `MapEditRegressionGameTest` 和扩展后的 `S3GameplayAndNetworkGameTest`。联合套件增加 `CoreRestAreaGameTest`，联合客户端在投票前执行跨维度第一人称会话测试。L2 的 `VisualUploadCapTest`、`ReplayVisualClientCapTest` 随常规测试运行。执行命令和覆盖范围见[交付记录第 3 节](./l1-l2-delivery-record.md#3-自动化回归与整合验证)。耗时基准单独启动，避免影响功能测试。

### 进度维护

在进度表的「执行清单」里更新状态、负责人、日期和证据。只有标为「已验收」的任务计入完成量。填写「对照测试」时每个指标独占一行，同一场景多轮结果使用相同任务编号。阶段结束后在「推进记录」追加本轮结果、未解决问题和下一步。若后续发现某项不值得实施，记录测量证据和取舍，单独调整计划范围。
