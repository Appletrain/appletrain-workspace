# 当前工作区性能审查

[实测与优先级](README.md) · [逐仓版本与源码清单](inventory.csv) · [复现说明](../../../verification/performance/README.md)

## 如何解读证据

按工作区的 20 个 active 模组扫描了 5,499 个 Java 源文件和 2,426 个 PNG，并人工追踪了下列入口、前置条件、循环及同步时机。扫描覆盖 main、client、api、roleRules、prelaunch 和 prelaunchLate 源集。CSV 用正则定位直接注册的 Tick、HUD 和世界渲染回调、实体查询、发包、文件、排序及玩家列表访问。间接注册、Mixin 注入和外部模组可能遗漏，同一个入口也可能覆盖多个业务。**命中次数不代表耗时或实际包量。** 本页列出代码风险和验证方案，只有实测页给出的场景有运行证据。

## 优先复查的路径

### 1. 渲染与内存

- **高亮判断重复解码。** [SREClient.getCachedInstinctHighlight](../../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/client/SREClient.java#L1199) 会重新应用扩展事件。[PortRoleView.instinct](../../../mods/habi-role-port/src/main/java/com/habi/roleport/client/PortRoleView.java#L118) 对通过筛选的目标读取 [MoonDuelWorldComponent.get](../../../mods/habi-role-port/src/main/java/com/habi/roleport/role/component/moon_duel/MoonDuelWorldComponent.java#L55)。这一状态按对局和维度同步。即使没有触发决斗，也可能有初始化后的快照。Core 的 [RoleStateClientCache](../../../mods/habitrain-core/src/main/java/com/habitrain/core/client/role/RoleStateClientCache.java#L35) 保存编码载荷，[RoleStateClientService.read](../../../mods/habitrain-core/src/main/java/com/habitrain/core/client/role/RoleStateClientService.java#L44) 每次读取都复制载荷、构造 UTF-8 字符串、解析 JSON 并通过 Codec 生成 NBT，随后又构造组件。

  优先在角色扩展内提供只读的决斗摘要，包含是否激活和参与者 ID。短期可在一次目标遍历内共享同一状态读取。长期可按连接代次、完整槽位、维度、协议版本和已提交的 revision 更新不可变摘要。只在完整快照提交后生效，增量更新、删除、present-null、解码失败、换局、重连、切世界与资源或注册表变化均须失效。保留每个目标的隐藏、旁观、角色、标记优先级与授权判断。不要把通用的可变 CompoundTag 直接共享。验证同一有效版本只解码一次，并检查未触发、触发、结束、乱序撤回、旧快照和不同世界。
- **注册表查询。** [RoleExtensionRegistry.derivedCache](../../../mods/habitrain-core/src/main/java/com/habitrain/core/role/extension/RoleExtensionRegistry.java#L628) 每次判断命中前都会遍历角色、补丁、替换和别名。40 人客户端有 16 个执行样本落在 `declarationFingerprint`，经由规范化 ID 查询。先枚举所有写入口，包括注册、冻结、配置重载及角色包切换。能覆盖全部变更后，再以变更代次做常数时间检查，测试旧缓存不会混用新别名及禁用角色。

- **快捷栏。** [TrainHudChrome.renderTrainHotbar](../../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/client/gui/TrainHudChrome.java#L2322) 每帧绘制底板、铆钉和九格槽位。仅循环内的槽底、内阴影、四边和缝线就有 9 × 7 + 8 = 71 次填充调用。这是 Java 调用数。L1 录制中能追到 `fill → flushIfUnmanaged → flush → endBatch → drawWithShader → ShaderInstance.setDefaultUniforms` 的字符串分配，说明部分填充实际触发了即时提交。优先尝试只对静态底板和槽位复用几何或纹理，把选中态、断电变色、滚动数字等留在动态层。尺寸、GUI 缩放、主题、资源重载变化时失效。检查九个位置、非整数缩放、复电特效和物品冷却遮挡的逐帧截图，再比较每帧分配与 P99。
- **文字批次。** [OptimizedTextRenderer](../../../mods/star-rail-express/src/main/java/io/wifi/utils/client/betterrender/OptimizedTextRenderer.java#L165) 已分批绘制，入队时复制姿态矩阵。先对相同样式和内容复用排版结果，统计每帧 action 数、矩阵复制和字体缓存失效。避免共享可变矩阵、跨透明层重排或复用上一局身份文本。分开测静止、连点技能和 40 人打开乘员舱单。
- **资源。** 源码 PNG 按宽 × 高 × 4 估算，若全部各展开一次为 RGBA8，共约 562 MiB。其中 train-double-kghua、pifu-mod、habitrain-skins 分别约 305、154、51 MiB。这一估算不反映实际同时驻留、图集留白、mipmap、驱动或显存。先追踪 `website_scene_5.png`、四张 2048² 刀皮肤和两张 2048² 枪皮肤的首次解码与上传。每张 2048² 的一个 RGBA8 平面是 16 MiB。将列表缩略图与预览原图拆开试验，记录切页首次卡顿、回访命中、重载后堆和设备显存。保留模型 UV 和第三方资源包覆盖语义。

### 2. 启动与进服

- [HabiLoadingPerfMonitor](../../../mods/habitrain-core/src/main/java/com/habitrain/core/client/title/HabiLoadingPerfMonitor.java#L526) 已分开记录加载画面帧间隔与其自身绘制时间。用已有的 `HabiReloadTimings` 把资源监听器的准备、应用和上传分段，记录首次进入世界时处理的包类型、大小、排队时间与具体回调耗时。只记录聚合信息，避免写入包内容。先定位单次长任务，避免直接把启动峰值归给加载画面。只将与游戏对象无关的解码移到工作线程，主线程分批应用，保留同步屏障、连接代次检查、断线丢弃与首次可操作条件。
- 旧版 [Windows 测试服对照](../pack-20261220/README.md) 提示按需加载会把部分成本移到首次预览。可单独做小范围试验，覆盖菜单、首次开箱、切皮肤、装饰密集区和资源重载。开发环境中在线探测失败得很快，正式环境应单测失联超时。旧包节省的时间和内存不能直接计入当前版本。

### 3. 每刻计算与同步

- **训练场隔离的空栈。** [TrainingGroundIsolation](../../../mods/qihai/src/main/java/io/qihai/content/item/TrainingGroundIsolation.java#L28) 使用 `ThreadLocal.withInitial(ArrayDeque::new)`。读取空栈会移除 ThreadLocal，下一次读取又新建。40 人服务端有 6 个分配样本经过 `ServerLevel.players → WorldInteractionRules.filterPlayers → shouldFilterTargets → currentActor`。先改为仅首次压入施法者时创建队列，读取空值直接返回，最后一次出栈移除引用。验证嵌套技能、异常退出、不同服务线程、无施法者、跨训练场伤害与停服清理。抽样很少，建议先用分配计数器单测空读。

- **身份可见性。** [RoleVisibilityService.tick](../../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/RoleVisibilityService.java#L311) 遇到脏标记或每四个世界 Tick 检查，在符合条件的观察者上构建两个集合和一个颜色表，再在 [computeInstinctVisibility](../../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/RoleVisibilityService.java#L253) 遍历目标和已注册 provider。全部符合条件时，一次全扫从 20 人的 380 对增至 40 人的 1,560 对。此数不含额外快照调用。先尝试同次检查内复用存活状态、角色查找和只读候选列表，结果为空时推迟创建容器。不要跨 Tick 缓存授权。用 `views.py` 检查授权、过期、撤回、换角、死亡、断线和无权端，任何身份泄露都应回滚。
- **刻末开销。** [ModTickHandler](../../../mods/habitrain-core/src/main/java/com/habitrain/core/ModTickHandler.java#L17) 的多个子系统和各插件的检查会叠加。将 `endCallbacks` 与 `mspt` 逐刻对照。语音 [ServerVoicePermissions.publish](../../../mods/habitrain-core/src/main/java/com/habitrain/core/role/capability/ServerVoicePermissions.java#L61) 已有空策略快路和参与者复用，策略或录音活跃时仍可能逐刻建立临时 Map。先统计原快照复用率和分配，再决定是否延迟构造新表。必须保证距离、换组、切世界和禁言当刻生效，UDP 线程始终只读不可变数据。
- **网络。** 优先核实下面的暗室提示、角色标记和外观同步。按类型分别统计负载字节、发送次数和接收人数。新连接、重新进入追踪、权限撤销必须补发或清空。只在客户端演示不会受影响的情况下合并中间状态。`views.py` 的 CCA 字节只覆盖组件载荷，无法推算整条连接的实际带宽。

### 4. 峰值、持久化和长局

- **开局过渡。** [GameMode.tickServerSafeTimeChecker](../../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/GameMode.java#L123) 在安全期结束且启用事件日志时同步生成名单，[ListRoleInRoundCommand](../../../mods/star-rail-express/src/main/java/io/wifi/starrailexpress/content/command/ListRoleInRoundCommand.java#L25) 排序时反复取存活状态、角色类型并调用 Collator。这是一次性成本。单独计安全期结束和结算，可预先计算排序键或用更轻的日志格式，须保持权限、排序和审计内容。稳态窗口应避开这一事件，或在每轮相同阶段都覆盖它。
- **存档。** [PlayerLotteryStore.flush](../../../mods/habitrain-lottery/src/main/java/com/habitrain/lottery/storage/PlayerLotteryStore.java#L762) 已跳过干净玩家，仍在调用方执行 JSON 序列化与原子写。分别测 40 人同时结算、断线、损坏备份恢复与慢盘下的主线程阻塞。先合并同事务非关键进度更新。余额、奖励、幂等键保留持久化确认、备份及失败重试。异步写入须保证不可变快照、同玩家顺序和停服排空。
- **回放与地图。** `MatchVisualRecorder` 已在容量耗尽时关闭贡献者，`ReplayVisualClient` 已比较前帧，`MapFileMonitor` 已把目录扫描放到后台，`SkinStateCoordinator` 也已有标准背包快路。不要把旧报告里的这些改动再次计作收益。实图复测冷启动、同图重开、取消切图、结算和连续十局。分阶段查看地图扫描和主线程应用、GC 后堆、直接缓冲、回放字节、积压队列及断线后残留。单次堆前后差无法证明泄漏。

### 5. 尚需在真实地图验证的场景

[旧版阶段记录](../l1-l2-delivery-record.md) 的 Tab 帧时间和移动场景渲染仍需实机复验。下列场景可直接复用本次的 `/trainperf`，每次只改变一个因素。保持同一存档副本、角色、玩家数、光影、视距、视角和帧率上限。每次截取全体参与端的同一批次，至少交替复测三轮。

| 场景 | 对照与动作 | 观察与停止条件 |
|---|---|---|
| 40 人舱单 | 静止关闭、速览、交互滚动，各 60 秒。中途定时切换可见身份 | 帧 P99、每帧分配、列表重建次数。任何撤权后残留都停止 |
| 外景与镜面 | 固定路线通过三个背景，再回访首个。分别开启和关闭镜面 | 上传峰值、排序与网格队列、慢帧、显存。检查错序、闪烁和纹理缺失 |
| 角色与网络 | 同一角色组合，空闲对照集体发动技能，切换语音组、标记、外观和暗室 | 服务端 work、每类包的字节和人数、客户端回调、语音线程。不可越权或遗留状态 |
| 结算与重开 | 正常对局、集中结算、多人离线、存档后重进，连续十局 | 另录 JFR 检查文件写入、GC 后堆、直接内存、残留实体。核对账本、回放、重连和备份 |

## 逐模组复测索引

表内使用仓库内可唯一搜索的类名或方法名。优先在相应场景采样，再决定是否改动。

| 模组 | 入口及触发条件 | 建议与功能约束 |
|---|---|---|
| star-rail-express | 快捷栏、身份可见性、开局名单 | 按上文三条路径分开对照，保留身份权限反例 |
| habitrain-core | 语音策略、SceneRuntimeCoordinator、ApplePassengerManifestView | 分别测激活、切场和打开舱单，检查列表重排与复用边界 |
| habitrain-lottery | SkinStateCoordinator 每刻计算背包指纹、PlayerLotteryStore 脏写 | 比较静止与频繁换装，统计实际重算率，保留伪装、非标准背包及坏档保护 |
| habi-role-port | PortRoleView 高亮、TaotieHandler 吞噬范围查询 | 先消除重复决斗解码。再统计饕餮胜负判定和目标筛选调用次数 |
| train-double-kghua | 大图、WardenAnimNet 广播、CerebellumService 导出排序 | 区分管理员导出与常驻负载，按动画实际接收范围核对追踪补发 |
| habitrain-skins | SpringHatPhysics.tick 扫描客户端可渲染实体 | 比较零顶和多顶弹簧帽，优先筛出佩戴者，卸下、暂停和实体 ID 复用时清理 |
| pifu-mod | PlacementServer 入服全量、后续 Delta、皮肤资源 | 核对连续换装同值 Delta 与重连快照，先试缩略图分级 |
| vanilla-override | VanillaRoleService.tickBloodPickupCheck 先筛角色后检查时钟 | 尝试复用同刻角色遍历的存在标记，保留激活时点和 60 秒周期 |
| cheese-role-pack | BetterGangsterRoleData.reconcile 每 20 Tick 兜底调用两类地雷计数 | 两个 countOwned 分别遍历全维度实体。优先合并单次按所有者计数，保留区块卸载、爆炸和跨维度校正 |
| paths-role | ReimuStabilizationHud 绘制时查找玩家和进度 | 角色候选按 Tick 刷新，逐帧保留插值，死亡或可见性失效立即清空 |
| qihai | DarkRoomTracker.register 有成员时逐刻遍历在线玩家并发动作栏提示 | 试验进入时立即发、其后低频续显。用成员 UUID 查在线对象，检查提示仍连续且不遮挡其它技能 |
| bing | BingDruidRole 在缺少拾取阻止效果时查询周边掉落物 | 当前组合先确认是否命中兜底分支，避免优化正常配置下未执行的逻辑 |
| fengliang | YuaiModifier 每 10 Tick 统计阵营再检查持有者 | 同一轮收集持有者候选，保留阵营历史标记和一次性触发顺序 |
| xiaoyu | FalseRealmManager 快照和回溯时的轨迹、背包及统计 | 独立采样发动、持续记录和恢复三个窗口，验证物品 NBT、死亡时间和断线恢复 |
| tulpa-addon | TulpaEvents 在刻末排空待清冷却队列 | 已有空队列快路。统计峰值长度，只有确认同玩家同物品操作幂等后才合并 |
| wofen | WofenAimHud.render 瞄准时每 20 帧重复找人、投影到未使用的 cl0 | 先清理无输出的调试分支。复用当帧相机矩阵，保持射程和插值一致 |
| projektred | ProjektRedMarksSync 每五刻筛范围并比较快照 | 已有相同快照跳发。测空标记下候选表分配，保持离开角色时的清空包 |
| legion | TraumaHandler 周期生成伤员 UUID 列表 | 已有相等跳发。核对仅顺序变化的重复包和定向更新后的全局校正 |
| morpheus | CarltonMarkHud 每帧查询 64 格范围，圆舞曲选中时又查一次 | 先复用同帧查询，再试维护己方实体索引，验证切世界、归属变化和选中高亮 |
| timegap | AnchorReflectHandler 每刻逐人检查，重选时再枚举目标 | 先测无相关角色时的空转，检查能否按活跃持有者分派，保留安全期暂停和换角清理 |
