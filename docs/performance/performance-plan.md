# Appletrain 启动与内存优化方案

适用范围为 Minecraft 1.21.1、Java 21、Fabric 和 [清单](../../workspace.manifest.json) 中的 19 个模组。覆盖客户端启动、进服、局内、结算、重连和专服启动。数值目标供首轮评审，实测基线建立后再定发布标准。

> [2026-12-19 首轮实施与测量记录](./20261219/README.md) · [复测命令](../../verification/performance/README.md)。已实现背包指纹优化、战绩索引按内容跳过写盘、图集会话隔离和可选监听器计时。Core 重启 P99 有回退风险，暂缓发布。场景配额沿用默认值。DataSync 主线程探测仍待兼容修复。下方的历史基线和建议目标保留供对照。

## 1. 先做什么

首轮优先解决两个可以单独验证的问题。**启动时，测清 DataSync 联网探测阻塞了多久。对局时，消除皮肤同步逐槽读取背包产生的临时对象。** 同时在低内存客户端试验现有场景配额，观察重载和卡顿代价。保留默认画质、玩法时序、存档格式和四层依赖关系。

| 顺序 | 责任范围 | 动作 | 判断是否值得继续 |
| --- | --- | --- | --- |
| 00 | 工作区、Core | 建立可重复的启动、进服、内存和对局基线 | 区分等待、CPU 时间、分配量与常驻占用 |
| 01 | L1 SRE、L2 Core、整合包 | 将 DataSync 的可选联网探测移出初始化关键路径 | 弱网下菜单更早可用，正常网络与登录功能不退化 |
| 02 | L3 Lottery | 等价替换库存指纹的逐槽查找 | 结果逐刻一致，分配量下降 |
| 03 | L2 Core、L4 原版覆盖 | 单变量试验场景预算和长音乐流式播放 | 对应内存下降，首次使用与切图无明显代价 |
| 04 | L2 Core、L3 牛仔、L4 皮肤 | 按监听器耗时处理资源重载、重复预热和大贴图 | 启动与首次入服都改善，画面和音频正常 |
| 05 | Core、Lottery、SRE | 按大存档与多人测量结果优化开服、保存、HUD | 同规模下尖峰减少，恢复与回放正确 |
| 06 | 集成与发布 | 两档预设、十局耐久、整组回退演练 | 有同场景前后数据和功能证据才发布 |

**排期建议**　单人且已有测试环境时，00 约 1–2 人日，01 验证与原型约 1–2 人日，02 约 1 人日，03 约 1–2 人日。首轮合计约 4–7 人日，不含第三方发布等待与真人联测。00 完成后，01、02、03 可分人并行，分别交付、分别对照。04 和 05 按实测排序，避免先花时间重写尚未定位的模块。

## 2. 判断依据

### 当前工作区和最近一次集成记录

顶层版本 `dbbd44f`，SRE `1533462`、Core `edf9407`、Lottery `7ea729a`、牛仔 `f732dcd`、Pifu `856258e`、原版覆盖 `d2efeec`。本次执行 `python3 -B scripts/verify-dist.py --strict-drift` 通过。逐包比对 SHA-256，当前 `dist/` 的 19 个发行包均与本机 RC3 工作区的同名发行包一致。下列图形记录来自 RC3 开发验收客户端，发行包一致也不能把开发环境的耗时当成玩家实测。

| 观察 | 可以支持的判断 | 不能推出的结论 |
| --- | --- | --- |
| Fabric 首条加载日志 10:19:29，离开标题流程 10:20:00，约 31 秒。其中 `GAME_BOOT` 记录 9.95 秒 | 需要从 JVM 启动开始计时，前段有大量未被 UI 计时覆盖的工作 | 31 秒等于从点击启动到可操作，或 9.95 秒等于整段启动 |
| DataSync 报错前相邻日志相隔约 6 秒。客户端与 PRODUCTION_V5 服务端测试都出现过 | 结合下面的历史调用栈，优先在慢网下复测 | 这 6 秒全部由同一请求造成 |
| 启动帧间隔 P99 为 133.1 ms，最长 889.0 ms，该帧 UI 自身 3.4 ms。另有 849.9 ms 的匿名重载任务 | 应辨认执行最慢的资源监听器及其等待关系 | 已锁定某张贴图、某个模组或同一个 889 ms 事件 |
| 同一日志含 11 次进世界报告、12 次五轨音频解码完成和 12 次 Station 00 烘焙 | 高频重进时存在重复工作，需测同步等待与资源释放 | 所有资源都泄漏，或应该一直留在内存 |

定位记录使用本机 `build/plan-20261218-05/rc3/workspace/build/closeout/logs/client.log` 第 25、482–484、999–1009、1178–1185 行，以及同目录 `PRODUCTION_V5.log` 第 204–206 行。日志属于未跟踪构建产物，测试结果应另存脱敏摘要。

### 历史运行样本

复核了 [2026-12-13 的两份 JFR 摘要及校验值](./l1-l2-measurements.json) 和本机原始录制。两次均为旧版 91 模组、集成服与客户端同 JVM，且关闭实际音频输出。用于选择复测项。新版本的实际收益仍要用同包对照确认。

| 指标 | current-full · 1,642 秒 | current-supplement · 1,085 秒 |
| --- | ---: | ---: |
| DataSync 初始化时主线程单次等待 | 3.692 秒 | 3.471 秒 |
| 皮肤指纹读取背包产生的迭代器分配估算 | 1,058.1 MiB | 1,095.1 MiB |
| 进程 RSS 采样最大值 | 3,958.2 MiB | 3,192.8 MiB |
| 各次 GC 后堆占用的最大观测值 | 761.9 MiB | 662.9 MiB |

复算方法见文末。**累计分配约 1 GiB 不等于能减少 1 GiB 常驻内存。** 两组录制时长和负载不同，不能据此比较快慢。RSS 覆盖整个进程，GC 后堆仅是一个时间点的堆使用量，两个最大值也未必同时出现。不能相减推算泄漏或显存。

上一轮 [L1/L2 交付记录](./l1-l2-delivery-record.md) 已验收 14/16 项。40 人长窗口服务端平均与 P95 改善，20 人未见稳定提速。Tab 帧时间与移动场景渲染仍待验证。沿用既有地图分时重置、任务索引、回放限额与归档队列。

### 当前资源规模

对 19 个顶层 JAR 直接读取 ZIP 目录和 PNG 尺寸，合计 88.62 MiB。1,718 张 PNG 文件数据共 29.83 MiB。按每张原始宽 × 高 × 4 字节估算，全部展开一份为 549.79 MiB。统计未递归嵌套 JAR，不包含图集留白、额外贴图层、驱动开销和运行时生成纹理。

| 资源范围 | 原始像素折算 RGBA8 | 应在哪个场景验证 |
| --- | ---: | --- |
| 牛仔全部 PNG | 304.06 MiB | 其中 K 卡 184 张占 273.50 MiB，测浏览、佩戴、展示柜及退服 |
| Pifu 全部 PNG | 142.90 MiB | 其中独立 pifu3d 目录 84.31 MiB，测武器首显与衣柜切换 |
| Habitrain Skins 全部 PNG | 50.07 MiB | 测高清枪皮、背饰的第一和第三人称 |
| 其余 16 个包 | 52.75 MiB | 按实际上传和存活统计排序 |

K 卡占全包原始像素约一半。[KcardTextures](../../mods/train-double-kghua/src/main/java/com/cowboymod/kcard/client/KcardTextures.java#L25) 按需查找纹理，未证明启动时全部驻留。Pifu 当前[注册入口](../../mods/pifu-mod/src/main/java/com/pifu/client/ClientSetup.java#L23)走 Bedrock 加载器，[同一轮按几何和动画复用骨架](../../mods/pifu-mod/src/main/java/com/pifu/knife/client/McsKnifeAssets.java#L212)，日志为 17 个条目共 8 个骨架。旧 `tacz/knife` 目录的重复 JSON 只列为包体清理候选，需确认外部资源包兼容性。

## 3. 实施步骤

### 00　建立可比较的基线

1. 锁定整组发行包及第三方包摘要、Java 与 Loader、地图副本、机器、驱动、堆参数、分辨率、视距、光影、音量、录制和网络条件。首轮保持相同堆上限与 GC 参数。开发客户端用于定位，正式结论由目标发行环境复现。A 组使用当前发行版，B 组只改变一项。
2. 分开记录 JVM 进程启动、Fabric 初始化、资源重载开始与结束、首次可点击菜单、发起连接、世界首帧、可移动、开局 ACTIVE、结算完成。专服单记进程启动到首个可成功加入。AutoModpack 选择等待、检查、下载、重启分别列出。区分未安装、无变化和实际更新。
3. 扩充 [HabiLoadingPerfMonitor](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/title/HabiLoadingPerfMonitor.java#L166) 和 [重载进度采集](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/mixin/SimpleReloadInstanceMixin.java#L41)。按重载代次、监听器、准备、排队、应用、上传记录时间。现有图集统计会跨会话累加，改用代次或基线差值，并单列会话开始前的预热。并发任务耗时不能直接相加。
4. 记录 RSS、GC 后堆、每秒分配量、GC 暂停、直接缓冲和可获得的显存数据。无法读取显存时填“未知”，另列纹理与网格估算。每秒采样并在菜单、入服、结算、退服后 60 秒取点。长局记录队列积压和内存是否回落。
5. 每组先重复当前发行版测波动，再交错运行 A、B 两版。首次安装、已有缓存重启、网络正常及超时分组。启动每组至少 5 对，报中位数、范围和每次原值。对局按 20/40 人各 3 轮，每轮预热 600 Tick 后采 6,000 Tick。真人、假人、专服、单机分别标注。

### 01　优先移除启动主线程的联网等待

- **确认路径。** [SRE](../../mods/star-rail-express/build.gradle#L128) 与 [Core](../../mods/habitrain-core/build.gradle#L111) 引入 DataSync，Core 还[声明运行依赖](../../mods/habitrain-core/src/main/resources/fabric.mod.json#L62)。本地 0.10.2 的 `DataSyncMod.java` 第 29、74–88 行在类初始化时同步执行 `checkInternetAccess()`。此请求没有使用 `datasync.request.timeout`。现有 [CCAHttpBlocker](../../mods/star-rail-express/src/main/java/io/wifi/mixins/cca/CCAHttpBlocker.java#L12) 针对的是另一条 HttpUtil 路径。
- **实施。** 先用当前实际装载的版本对比正常、慢响应和不可达网络。优先评估已有兼容修复。若需维护补丁，将可选探测延至首次需要远端数据时，在后台合并并发请求，设置连接和请求时限，失败走原有不可用分支。保留本地读写、数据同步协议、登录校验和现有网络限制。不要把等待转到首次登录或渲染线程。
- **验证与回退。** 复测客户端、集成服与专服。检查加载器实际选择的依赖版本和嵌套包，确认在线、离线、重连、本地档案和扩展字段一致。目标为主线程上该探测的同步等待为零，记录总启动和首次连接差值。若依赖无法兼容则保留当前版本，单独报告外部等待，不删依赖或伪造联网状态。

### 02　减少服务端每刻临时分配

1. 在 [SkinStateCoordinator](../../mods/habitrain-lottery/src/main/java/com/habitrain/lottery/bridge/SkinStateCoordinator.java#L29) 记录有效玩家数、扫描槽数、重算次数、实际变更数和耗时。现有逻辑每刻先计算完整指纹，相同才跳过应用。40 人、20 TPS、每人 41 槽的基础扫描约 32,800 次槽读取/秒，变更重算另计。
2. 原版 1.21.1 的 `Inventory.getItem(i)` 每次通过分区迭代器定位槽。对已验证的标准背包，依次按索引读取 `items`、`armor`、`offhand`，沿用连续槽号、空槽、数量、物品、皮肤、声音、伪装与狂暴字段。自定义背包、额外槽位或不确定的访问语义保留原路径。首版保持每刻检查。
3. 仅在测试版并行算新旧指纹，逐刻断言相同。覆盖换位、堆叠、护甲、副手、原地修改组件、伪装进出、换角、重连、档案读取失败与邮件回滚。正式测量时关闭双算。若结果不同，切回原遍历。若仍有压力，再评估变更通知配合定期核对。
4. 建议目标为相同人数与 Tick 数下该栈迭代器分配下降至少 80%，同时报告整个服务端分配速率、P99 MSPT 和 GC。全局收益小就停止扩展，不为降低扫描数改变玩法时序。

### 03　压低客户端内存峰值和常驻占用

**场景缓存先做配置试验。** [现有配额](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/config/SceneClientPerformanceRules.java#L119) 分管已解码资产和网格缓冲。测试副本中修改 `config/habitrain_core-client.json` 的 `scenePerformance` 节点，每次只变一项，保留其他设置。

| 试验 | memoryCacheQuotaMiB | meshCacheQuotaMiB | 重点观测 |
| --- | ---: | ---: | --- |
| A　现有默认 | 256 | 512 | 峰值、活跃保护量、命中率 |
| B　减小解码缓存 | 128 | 512 | GC 后堆、重复解码、切图时间 |
| C　减小网格缓存 | 256 | 256 | 估算网格用量、重复上传和帧尖峰 |
| D　组合复测 | 128 | 256 | 仅在 B、C 分别有效后验证低内存档 |

配额按需使用，不能将两个差值相加作为节省量。轮换六图、连续进退服并开启多背景，观察 [CPU 保护集合](../../mods/habitrain-core/src/main/java/com/habitrain/core/scene/client/SceneAssetCache.java#L1194) 和 [网格淘汰](../../mods/habitrain-core/src/main/java/com/habitrain/core/scene/client/SceneRenderRuntime.java#L682)。若常态用量未达新配额，停止下调。若全是在用资源，限制新预取，保留在用、构建中及待验证资源。首轮不改全员默认。

**单独验证长音乐流式播放。** [红海军音乐](../../mods/vanilla-override/src/main/resources/assets/vanilla_override/sounds.json#L2) 使用字符串音源，约 153.7 秒、44.1 kHz 双声道，按 PCM16 完整展开约 25.86 MiB。单独试用 `stream: true`，对照首次播放、循环、[服务端停止指令](../../mods/vanilla-override/src/main/java/com/habitrain/vanillaoverride/client/RedNavyClientMusic.java#L50)、断线、资源重载和十局后的原生内存。出现断音或无可重复收益即退回原声明。

### 04　改善资源重载和首次进服

1. 先在重载报告里找出耗时最长的监听器及其线程栈。只有确认是本方模型解析、图集上传或着色器等待，才分别处理。CPU 准备放在可控的后台任务中，纹理上传、GL 状态和资源关闭保留在渲染线程。在途任务按代次丢弃过期结果。
2. [启动入口](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/HabiTrainCoreClient.java#L64) 已并行预热。[Station 00](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/title/HabiKineticAtlas.java#L435) 首次使用可能等待后台完成。先测等待，再将非首屏资源分批上传。保持真实 READY、三幕切换、取消回退和[结束释放](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/title/HabiWorldEntrySession.java#L627)。当前[两个 UI 判断固定为 true](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/title/HabiKineticUiController.java#L46)，不能依赖旧文档中的总开关做对照。
3. [启动音频](../../mods/habitrain-core/src/main/java/com/habitrain/core/client/title/HabiBootAudioEngine.java#L274) 一次解码五轨，合计 38 秒，PCM16 约 6.96 MiB。测试静音时延迟解码、首次需要声音时恢复，以及复用确实不变的短音效。同步检查首帧、临时解码缓冲和音画锁相。避免为了少量重连提速永久保留全套资源。
4. K 卡与皮肤按“从未打开、快速翻页、高清预览、离开、重连”记录独立纹理数和字节数。若增长可复现，列表优先试缩略图，大图限量预取。保留展示柜、佩戴和当前预览资源，只释放自有且无人引用的纹理。资源包重载时失效。对 Pifu 的[同步全量兜底](../../mods/pifu-mod/src/main/java/com/pifu/knife/client/McsKnifeAssets.java#L132)先计触发次数，确有阻塞才改为等候已在执行的异步加载并临时显示安全占位。

### 05　按测量结果处理专服启动和局内尖峰

| 对象 | 先查什么 | 有证据后如何改 |
| --- | --- | --- |
| [Core 启动](../../mods/habitrain-core/src/main/java/com/habitrain/core/LifecycleEventsRegistrar.java#L99) | 分开计时地图发现、配置保存、场景索引和[指纹迁移](../../mods/habitrain-core/src/main/java/com/habitrain/core/scene/server/SceneAssetStore.java#L655)，区分正常启动与版本升级 | 只对失配资产处理，多个地图共享同一旧资产时复用本轮校验和转码结果。仍逐地图原子提交、失效旧差量，缺方块时拒绝升级 |
| [Lottery 启动](../../mods/habitrain-lottery/src/main/java/com/habitrain/lottery/HabiLotteryMod.java#L96) | 对空档、200 条战绩、异常断电档，测[逐文件修复](../../mods/habitrain-lottery/src/main/java/com/habitrain/lottery/record/LocalMatchRecordStore.java#L305)和[奖励扫描](../../mods/habitrain-lottery/src/main/java/com/habitrain/lottery/mail/RewardDelivery.java#L153) | 优先消除不变索引重写。若解析占主导，再做可验证的摘要复用。损坏、缺失或不一致走全量修复。卡券、退款、邮件认领和交易恢复仍在原顺序完成 |
| 保存与结算 | 单独标记自动保存、结算、回放编码、归档排队和写盘，跟踪最慢 Tick 及积压字节 | 复用[有预算的回放队列](../../mods/habitrain-core/src/main/java/com/habitrain/core/game/sre/replay/ReplayArchiveService.java#L46)，按命中栈减少重复快照与复制。保留背压、顺序、停服排空和幂等恢复 |
| 快捷栏、Tab、移动场景 | 40 人下分别测关闭、速览、交互，复测多背景、透明层、光影和无光影 | 若[快捷栏静态底板](../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/client/gui/TrainHudChrome.java#L2257)占比高，合批静态图元，动态效果独立。用已有场景遥测决定是否细分上传。身份权限变化立即失效 |

不要仅按包含某方法的整个调用栈归因。[WatheBlocker](../../mods/star-rail-express/src/main/java/io/wifi/WatheBlocker.java#L71) 代理了底层类转换，[ReplayExportClient.drawWorld](../../mods/habitrain-core/src/main/java/com/habitrain/core/scene/client/replay/ReplayExportClient.java#L352) 在未导出时也转交原渲染。先看实际分配点和线程，保留既有兼容保护。

### 06　验收与回退

**建议的首轮判定线**　正式比较前先测同版本重复波动。若指标的改善小于自然波动，标为待复测。以下是试验目标，不承诺收益。

| 工况 | 主指标 | 必须同时检查 |
| --- | --- | --- |
| 弱网启动 | 若复现多秒等待，菜单可用时间中位数缩短至少 1 秒 | 正常网络、首次进服、登录与数据同步 |
| 已有缓存启动与重载 | 以菜单可用时间或重载 P99 帧间隔降低 10% 为试验目标 | 进服、首次打开衣柜、第一局可操作时间 |
| 客户端低内存档 | 对照耗用较大的场景，目标为 RSS 峰值或对应缓存实测峰值降低 10%，两者分开报告 | 重复解码、网格重建、P99 帧间隔与显存 |
| 服务端与十局连续运行 | 每刻分配量、P95/P99 MSPT、超过 50 ms 的 Tick 次数与最大值，分开看结算与自动保存 | GC 后堆、断开后残留、待写队列回落，检查第 2、5、10 局同一阶段 |

若首次可操作耗时、P99 帧间隔或 P99 MSPT 可重复恶化超过 5% 且超出噪声，先撤回该项。出现丢档、重复发放、身份泄露、错皮肤、音画异常、重连污染或回放损坏立即停止发布。收益限于特定设备时保留为可选档。

1. 各改动单独构建。跨层按 L1 → L2 → L3 → L4 重新发布受影响上游。Linux/macOS 使用 `./gradlew build publishToMavenLocal --no-daemon`，Windows 使用 `.\gradlew.bat build publishToMavenLocal --no-daemon`，叶子模块省略发布任务。整合可用 `./build-all.sh` 或 `.\build-all.ps1`。完成后核实本轮 Java/Gradle 进程退出。
2. 复用 `HabiBootUiLogicTest`、`HabiLoadingPerfStage1Test`、`HabiLoadingStage2Test`、`HabiWorldEntryTest`、`SceneMemoryBudgetTest`、`SceneRenderOptimizationTest`、`ReplayArchiveQueueTest`、`LocalMatchRecordIndexTest` 与 `RewardDeliveryTest`。补充库存指纹新旧等价、探测超时和重载取消测试。
3. 顶层执行 `python3 -B scripts/verify-dist.py --strict-drift`，L1 或跨模组 Mixin 变更加跑 `python3 -B scripts/check-upgrade-hotspots.py`。隔离候选中运行 `python3 -B verification/closeout/run.py --headless`，留档后再运行图形版 `python3 -B verification/closeout/run.py`。Windows 用 `python`。功能验收与计时分开运行。
4. 按 [发布与回退流程](../../.trellis/spec/guides/release-candidates.md) 分别验证 `CLASSIC` 与 `PRODUCTION_V5`，每档至少两名真实客户端连续两局，覆盖重启、换角、任务、技能、重连、唯一结算、邮件、语音、回放。另做十局耐久与回退演练，单机验证客户端清理不会重置同 JVM 的服务端状态。
5. 每批保留当前版与候选版的双端清单、配置、摘要、原始测量和结论。配置试验恢复原值。代码或依赖变更在局末按已校验的兼容组回退，保留最新交易和待发队列，按原业务键核对。禁止以旧世界覆盖新交易。

## 4. 复测记录模板

| 批次与场景 | 设备、预设、人数 | 指标与单位 | 当前版各轮 | 候选版各轮 | 中位数变化 | 功能回归 | 取舍与证据 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01 慢网 | 待填 | JVM 至菜单可操作，秒 | — | — | — | 待测 | — |
| 02 对局 | 待填 | 服务端分配，MiB/s | — | — | — | 待测 | — |
| 03 六图轮换 | 待填 | RSS 峰值，MiB | — | — | — | 待测 | — |

**采集方法**　可在隔离测试实例的 Java 21 启动参数加入 `-XX:StartFlightRecording=filename=perf.jfr,settings=profile,dumponexit=true`，每次运行用独立目录。用 `jfr summary perf.jfr` 核对事件。启用录制的两组保持一致，另做无录制确认。JFR 和日志保留在受控目录，仅共享脱敏汇总。

**历史复算**　对 `build/l1-l2-jfr/current-full.jfr` 与 `current-supplement.jfr` 分别统计。主线程取调用栈含 `DataSyncMod.checkInternetAccess` 的单个 `jdk.ThreadPark` 事件，避免同时计入类初始化帧。服务端取 `jdk.ObjectAllocationSample` 中线程为 `Server thread`、对象为 `com.google.common.collect.Iterators$ArrayItr` 且栈含 `SkinStateCoordinator.fingerprint` 第 65 行的样本，分别有 1,190 和 1,292 个，累加 `weight` 后除以 1,048,576。新版本按方法和调用点匹配，不能固定旧行号。RSS 取 `jdk.ResidentSetSize.size` 最大观测值，GC 后堆取 `jdk.GCHeapSummary` 中 `when=After GC` 的 `heapUsed` 最大值。
