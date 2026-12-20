# 审查依据与已有工作

2026-12-20 工作区快照。根仓 `22be31f`，L1 `346966e`，L2 `b7de8f2`。工作树存在未提交内容，提交仅作定位。实施前以 A01 新快照为准。下列路径相对工作区，行号是当时的检索起点。内容变更后按类名、方法与契约重新定位。

- S = `mods/star-rail-express/src/main/java/io/wifi/starrailexpress/`
- N = `mods/star-rail-express/src/main/java/org/agmas/noellesroles/`
- K = `mods/habitrain-core/src/main/java/com/habitrain/core/`

| 索引 | 依据 | 观察和限制 |
|---|---|---|
| S1 | workspace.manifest.json、workspace.presets.json、scripts/build_order.py、scripts/release.py 53～56、scripts/release_plan.py 93～100、scripts/verify_workspace.py 123 | 清单启用 1+1+3+15 共 20 项。新增 timegap。直接调用 release.inputs 对实时清单、require_full 对 20 项模拟完整报告，两者都要求 19。A02 必须同时覆盖两个入口。旧指南中的规模是历史值 |
| S2 | S/api/registry/RoleDiscovery.java 35～95、RolePacks.java 178～284、mods/habitrain-core/docs/role-registry-v3.md 与 src/roleExample/java/example/MinimalRole.java | 已有发现、原生/宿主路径、双侧资源和绑定示例。现有 v3 接口不代表建议的每个试验细节已支持 |
| S3 | mods/star-rail-express/build.gradle、gradle/role-api.gradle、src/main/java/io/wifi/StarRailExpressID.java 9、Core 的 CoreApi.java 78～81、verification/role-v3/production-boundary.gradle | L1 5.1.0，网络标识 5.0.0，Role View v2。Core 2.2.0，公开 API 2.5，角色 API 3.0。分别核验，禁止只根据模组版本推断线格式 |
| S4 | S/game/GameUtils.java 308～334、394～402、451～529，GameSession.java 19～57，GameLifecycleManager.java 70～159 | 直启第二次确认被拒可能在清理范围前返回。队列路径另有处理。必须分别复现，不能一概清除当前会话 |
| S5 | K/game/sre/match/MatchLifecycleHooks.java 31～37、89～120 与 SingleMatchGate.java 52～66，S/cca/SREGameWorldComponent.java 266～299、579～665、968～989 | 启动请求、Core 门闩、游戏状态与表现计时有多处参与。应保留淡入淡出等可见语义 |
| S6 | S/game/modes/SREMurderGameMode.java 560～585，N/game/roles/neutral/cuckoo/CuckooPlayerComponent.java 126～141，N/utils/RoleUtils.java 61～68，S/game/GameUtils.java 543～567，S/cca/SREGameRoundEndComponent.java 60～68 | 角色检查和模式外层都有停局意图，外层还有结果写入。需覆盖首次否决、重入和消息顺序。尚无重复发奖的运行结论 |
| S7 | S/game/GameUtils.java 968～1056、1119～1160，L1 的 src/test/java/io/wifi/starrailexpress/game/RoundLifecycleContractTest.java 64～82 与 src/gametest/java/io/wifi/starrailexpress/game/LifecycleGameTest.java 683～728 | 结算顺序、直接调用和自定义赢家短路径为兼容重点。停止次数测试需补结果发布及否决断言 |
| S8 | S/api/registry/RoleComponents.java 82～98、RoleShops.java 14～50，S/game/ShopContent.java 65～77，S/cca/SREPlayerShopComponent.java 151～162、191～232，N/init/RoleShopHandler.java 338～354 | 歌手五个报价同物品，原价 100、100、100、100、500。按当前匹配算法模拟，删首档后 500 价可能匹配到第 4 个行为。需实测购买。另测营养师和幽灵音乐家 |
| S9 | S/api/RoleVisibilityService.java 155、213～252、271～309，S/cca/SRERoleWorldComponent.java 238～278、SRERoleDataPlayerComponent.java 173、231，S/client/SREClient.java 422～460、753～760 | 存在周期性玩家对处理及单人共享状态风险。需要授权数据真值表和实测分位数，无法单凭循环推断卡顿 |
| S10 | scripts/check_l1_l2.py、scripts/audit_api_consumers.py、scripts/check_mixin_ratchet.py、verification/role-v3、docs/l1-l2-architecture.md、docs/l1-l2-delivery-record.md | 已有跨层校验和早期交付记录。本轮重新跑源码检查通过，未验证本轮二进制和实际玩法。复用原有检查并补缺 |
| S11 | .trellis/spec/guides/release-candidates.md、mods/habitrain-core/verification/lifecycle/README.md、verification/closeout、verification/performance/README.md、docs/performance-pack-20261220 | 历史性能结果须区分客户端与服务端。保留 T33 真人与 T34 回退要求。当前玩法问题清单若已修复，转成回归基线 |

## 怎样解读规模

本次源码检查统计 L1 主源码 2,098 个 Java 文件、api 49 个、149 项 Mixin 声明、177 项基础角色资源。审查快照中 177 对资源含 101 个 state_slot、54 个非空 skills、2 个非空 win_predicate。资源数量不等于实际启用数，缺少某个 JSON 字段也不能断言角色没有 Java 逻辑。

此前按显式 import 统计，SRE 引用 NoellesRoles 的文件有 145 个，反向 641 个，SRE 的 game、api、cca 范围内涉及 39 个。计量单位是文件，未涵盖全部限定名、字符串与运行绑定，不能作为违法依赖条数或清零目标。E02 应以当前类文件逐边核实。
