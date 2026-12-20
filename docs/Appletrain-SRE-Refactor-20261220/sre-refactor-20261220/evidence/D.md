# D01～D04 商店报价与兼容验证

## FR07 复验

[FR07-896a634b3a64](verification-fr07.json) 已重跑报价、折扣、限购与旧档回归。测试服隔离副本的 `e7a-shop` 使用两条独立客户端连接，另有 `e7a-legacy` 与 `e7a-reverse` 对调新旧端。三组均通过，见 [E 的服内复核](E.md#fr07-测试服务器复验)。同局重连的清理顺序及后续修正见 [B03](GAP-B03.md)。下文保留最初的商店试验与数据迁移边界。

## 初始试验

2026-12-20，技术执行 Offers，隔离组合 `D-SHOP-1220`。源于 [A-BASE20-1220](BASELINE.csv)，根仓 `22be31f08366`、L1 `346966e39e4c`、Core `b7de8f28ca39`，叠加 B、C 与本轮未提交改动。20 项仅用于隔离试验。此处记录技术结果，独立复核、真人对局和正式范围仍待签认。

## 行为表和兼容规则

清点两仓 `src/main/resources/data/*/sre_roles/**/*.json` 的非空 `starrailexpress:shop_catalog`。L1 有 131 份、625 行，Core 有 9 份、65 行。原表均未指定 `max_purchases`。三份资源中下表的 13 行与 `RoleShopHandler` 的 Java 回调同时命名。其余单项由完整物品标识确定名称，保留源文件原文。

| 角色 | 原顺序、价格和行为 |
| --- | --- |
| `noellesroles:singer` | `disc_1`～`disc_4` 各 100，`disc_5` 为 500。分别执行 `SingerPlayerComponent.buyDisc` 的第 1～5 首，保留原有技能冷却 |
| `noellesroles:nutritionist` | 同为喷溅药水。速度 `speed` 275、定身 `immobile` 275、穿行 `noclip` 175、耐力 `stamina` 200，保留各自药水组件 |
| `noellesroles:musician_phantom` | 同为音符盒。`knife` 50、`revolver` 75、`stalker` 100、`crowbar` 25，分别触发原声效与对应的个人冷却 |

- `OfferKey` 使用完整角色 ID 和角色内的 `offer_id`。报价名遵守资源路径字符规则，长度 1～192。单项默认 `item/<namespace>/<path>`。旧构造器、旧 Java 调用和单项物品冷却保留。多行为请在资源和 `ShopEntry(String, ItemStack, int, Type)` 使用同一名称，可选含币种和权重的六参数构造器。公开面见 L1 `src/roleApi/gameplay.api`。Core `RoleEconomyProfile` 复制和比较时保留名称。
- `RoleComponents`、`RoleFileDefinition`、`RolePacks`、`OfferBindings`、`RoleShops` 和 `ShopContent` 共同核对资源、原包和回调。未命名的多报价必须逐行符合原包的物品、顺序、价格、限额。原包自身未命名时还要逐行验证原始 Java 表，才可使用 `legacy/slot_<原位置>`。删除、换序或改价后的歧义旧表会被阻止。新加普通物品默认按原生背包发放。正式报价名重复、未知或物品不符会报告资源来源和具体行。已激活的角色变成 INVALID 时保留整个上一版目录，拒绝结果留在诊断，首次启动的无效角色单独隔离。
- `GameSession` 持有 `ShopRound`。限购键为本局、玩家 UUID、完整报价键。同局同世界同角色重连恢复余额、累计花费和剩余商店冷却，旁观时没有购买凭据。换角不能重置原角色限购。改表进入待发布状态，结算结束后启用。`SREPlayerShopComponent` 仅向所有者同步 600 tick 有效的一次性 `OfferTicket`，绑定账户、角色和目录版本。服务端重新算价，展示价只可用于拒绝不一致。客户端旧价格缓存不能覆盖已同步角色目录。
- 发放前验证资格、角色、余额、冷却、限购及原经济事件。零元商品正常走成功回调，既有负余额的经济入口保持原规则。发放返回 false 时撤回本地背包、技能与商店冷却、余额和累计值。抛异常时另记玩家和报价，封锁该玩家本局该档以待核对。回调已产生的任意外部世界副作用无法通用撤回，确认发放后的账本或通知异常需人工核对，禁止自动重发。
- 经典界面 `LimitedInventoryScreen` 和 Core `TicketShopRenderer`、`TicketShopItem` 提交渲染时缓存的报价。红苹果同时校验签名、帧和版本。节制衰减按角色和报价隔离，保留旧重载、折扣公式和按物品生效的动态价格规则。`GameReplayManager` 在原 STORE_BUY 的 `text_a`、`text_b` 保存角色和报价名，`ReplaySession` 时间线带 `offer_role`、`offer_id`。保留原物品、数量和实付字段。

## 隔离复核

本机证据目录 `build/sre-20261220/offers/`，独立 Maven 库 `build/sre-20261220/maven-offers/`，JDK 21、Minecraft 1.21.1、Loom 1.17.13。按 [GATES V1/V2](../GATES.md) 先在 L1、随后在 Core 跑各自 wrapper。均加 `--offline --no-daemon --max-workers=1 -Dorg.gradle.jvmargs="-Xmx1800m -XX:ActiveProcessorCount=3"`。更新 L1 后清理隔离副本中 Core 的 L1 重映射缓存。以下命令前两条分别在两仓执行，后两条都在 L1 执行。

```bash
./gradlew build verifyApiJar verifyRoleApi publishToMavenLocal --no-daemon --offline --max-workers=1
./gradlew build verifyApiJar verifyRoleExample publishToMavenLocal --no-daemon --offline --max-workers=1
./gradlew runServer -PlifecycleGameTest --no-daemon --offline --max-workers=1
./gradlew runServer -PlifecycleGameTest -Pcca_version=6.1.3 -I ../habitrain-core/verification/lifecycle/core.init.gradle --no-daemon --offline --max-workers=1
```

| 检查 | 证据与结果 |
| --- | --- |
| V1 L1 | `d04-v1.log` 1 分 39 秒。357 条单测与 1 条无界面初始化均通过。主包、api、role-api 的 SHA-256 前 16 位分别为 `91b65298f1f6509e`、`47b91713ed668c77`、`689afa2906dfff5c` |
| V1 Core | `d04-v1-core.log` 2 分 59 秒。合计 2230 条，零失败，跳过 2 条真实场景语料基准和 3 条回放视频导出或混音。主包、api、dev 前缀 `f6e59c4958bad931`、`4d5cf842a5b47da1`、`94d9b44e4cea060f`。各仓 `build/test-results/` 有各套件 XML |
| V2 L1 | `d04-v2-l1.xml` 107/107，零跳过。报告 SHA-256 前缀 `8b0c5e1ef0fbcee4` |
| V2 L1 加 Core | `d04-v2-core-b.xml` 124/124，零跳过。报告 SHA-256 前缀 `b5ae10740b8f707c`。首轮同 tick 重用目录遇到结算锁，已改用独立批次，结算后等两 tick 再核对恢复 |
| V2 L1 额外 A05 变体 | `d04-reload-l1.xml` 108/108，零跳过，报告前缀 `723004f80a12a1ac`。在隔离副本的 GameTest 额外运行 `deletedFirstDiscInWorldPack`，未改产品包。夹具差异为 `inputs/drop-first-gametest.patch`，摘要前缀 `8b9110baae87981b` |

| 用例 | 可复验输入与实际结果 |
| --- | --- |
| D01-1 | `OfferBindingsTest` 共 5 条通过。删首档后按 5、4、2、3 排列，首项准确关联原第 5 个行为。同物同价、改价、跨命名空间和完整旧表亦覆盖。`OfferGameTest.invalidAndLegacyCatalogs` 再插入免费木棍，实购 500 后余额 2000→1500、音乐类型 5、回放键为 `disc_5` |
| D01-2 | 同一 GameTest 向真实解析和发布链路提供重复 `disc_2`、未知 `unknown` 和无名删首档三个覆盖。诊断包括 `sre_roles/singer.json` 与 `entries[i].offer_id`，目录版本和五档保持原值。相应 INVALID 日志是预期故障注入 |
| D02-1 | `sameRoundReconnectAndCatalogBoundary` 设置每档限购 1，原生技能冷却期间拒绝，冷却解除后购买第 5 首。局中反序覆盖不立即生效。关闭连接并用同 UUID 重进，旁观无票据，余额 1500、花费 500、商店冷却 120 tick。复活后旧票据与重复购买均失败，另一档 100 可买。结算后首位变为第 5 首 |
| D02-2 | `grantRollbackReentryAndReplay` 将 100 改成 50。旧价拒绝，回调尝试重入并先给物品再返回 false、成功一次、再抛异常。最终余额 1950、仅一个物品、一次成功回放，没有失败造成的冷却。抛异常后的重试没有再次执行。日志 `Injected shop callback failure` 属预期。另有 `ShopRoundTest` 4 条通过 |
| D03-1 | 服务端旧价与旧票据拒绝通过。Core `SnakeFruitRuntimeTest` 13 条、`TemperanceVirtueTest` 4 条通过。测试服务器双客户端的 `e2-shop` 三端均 PASS，旧按钮拒绝与新价成交详见下表 |
| D03-2 | 旧 L1 索引消息经真实接收器拒绝，无扣费。Core 旧消息编解码通过。测试服务器 `e2-shop-legacy` 两端均 PASS，旧客户端分别看见普通商店和红苹果版本提示 |
| D04-1 | `reorderedPotionAndSoundOffers` 将两个角色各自完整表反序并设每档限购 1。各买四档再逐档尝试重复购买，逐一核对投影原堆栈、药水内容或对应声效冷却、实付与回放键。两组各有四次成功 |
| D04-2 | `restoreLegacyPriceAndBalanceSnapshot` 使用旧格式价格表字节副本、旧 owner 同步字段 `Balance=941`、`PurchaseCooldowns.minecraft:stick=[7,20]`。升级后扣 500 得 441。从快照恢复 941，旧字段、价格表哈希与原行为顺序一致。原版持久化 NBT 读写均为空，旧按索引限购表只在局内存活。该用例未将旧客户端同步值视作可导入的权威存档 |

额外 A05 验证只删除 `disc_1`，保留第 2、3、4、5 首的顺序和价格。启动前放入测试模组的合并层先于内置表读取，产生缺少基表的预期诊断。直接预放替换表时内置资源后加载，仍然五档，这两次不计删档通过。最终在隔离副本用 `git apply inputs/drop-first-gametest.patch` 加入额外用例并执行 V2。首局临时启用文件数据包，局内目录不变。结算后确认只有四档，次局调用购买通道实购末档，`d04-reload-l1.log` 记录 `[D01] offers=4 price=500 disc=5 balance=1500`。移去该包后再次核对原始顺序。夹具已从副本源码撤下，原始测试保留。

## D03 兼容与回退

| 客户端和服务端 | 协议与预期 |
| --- | --- |
| 新客户端和新服 | `starrailexpress:store_buy_offer_v2` 包含完整报价键、展示金额和所有者票据。红苹果走 `habitrain_core:apple_shop_buy_v2`，额外携带版本和帧。旧按钮只允许拒绝并刷新 |
| 旧客户端和新服 | `starrailexpress:storebuy`、`habitrain_core:apple_shop_buy` 保留旧码流和接收入口，提示版本不兼容，不按位置成交 |
| 新客户端和旧服 | 未注册对应 v2 通道时，本地提示版本不兼容，禁止回退到按位提交。已在 [反向验证](review-D.md) 中核对两种窗口，旧服未收到订单 |
| 旧客户端和旧服 | 仅作为整组恢复方案，保留未经重排的旧目录。原始风险见 [A05 复核](review-AB.md) |

### 测试服务器实测

核对 `build/sre-20261220/remote/pairs/` 下三个 `summary.json`，均为 CLASSIC、OpenJDK 21.0.13.1。前两次服务端 22 份输入逐项相同，新客户端两边 23 份输入逐项相同。旧客户端与新客户端的 23 份输入仅有 L1、Core 两个发行包不同。旧版 SHA-256 与 `base/dist/` 对应主包完整比对相等。以下列摘要前 16 位。远端新 L1 为 `1132fbd78306caa9`，新 Core 为 `f6e59c4958bad931`，前两次验证包为 `6eb3056381d00190`。远端组合与本机 V1 使用不同 L1 摘要，分开记录。

| 运行和摘要 | 实测行为 |
| --- | --- |
| `e2-shop/summary.json` · `9d2c3803f55dce52` | 首局 SreBuyer 在经典界面位置 4 看到 500，实付后 2000→1500，服务器记录花费 500、第五首、一次成交。保留位置 0、价 100 的旧按钮和购买消息。目录从版本 3 切到 4，位置 0 改成第五首、价 500。旧按钮本地提示拒绝，重放旧消息后服务端仍为余额 2000、花费 0、未发放、零成交。新票券成交后客户端余额 1500，服务器第五首且仅一次成交。SreOther 看不到买家的余额 |
| `e2-shop-legacy/summary.json` · `8e4ae195f93e64f8` | 客户端基线 L1 为 `83dc41f25b1a2107`，Core 为 `c7412512f9419dc3`。旧界面位置 4 显示 500，普通购买与红苹果消息两次均出现版本不兼容提示。客户端余额 2000，服务端余额 2000、花费 0、未发放、零成交 |
| `e2b-shop/summary.json` · `f6dd7eed0317c848` | 相对 `e2-shop`，三端仅验证包变为 `12fdf9047955fe22`。三端均 PASS。重复验证正常成交、重排后旧消息拒绝、新票券第五首成交和余额隔离，服务端撤包后记录 `Original five offers restored`，随后收齐客户端确认 |

专用验证模组在 `verification/sre-refactor/shop/`，ID 为 `appletrain_shop_test`，只用于测试服务器隔离环境。以新 L1 和 Core 的命名开发类路径编译。服务端使用 `-Dfabric-api.gametest -Dpair.port=<port>`，限回环监听、CLASSIC。真实客户端 `SreBuyer` 使用同一端口。旧版测试切换实际客户端二进制并仅在旧客户端加 `-Dshop.legacy=true`。可在服务端加 `-Dshop.other=true` 配合第二客户端 `SreOther` 检查他人余额。各自工作目录的 `shop.txt` 首行须为 PASS，且核对细项和双方运行版本，RUNNING 与 FAILED 均不得计为通过。未在工作站启动客户端。上述三份记录是测试服务器上的自动化客户端操作，未覆盖真人对局、新版红苹果随机跳价的实机购买及所有下游回调。撤包后五档恢复的远端证据仅取自 `e2b-shop`。

若出现错价、错误回调、无法恢复或混合版本误成交，停止新购买并保存诊断和回放。待当前局完整结束，在隔离副本按配套的 L1、Core、客户端、目录和价格缓存恢复。局中临时额度没有旧版持久化载体，不能只降级一侧或猜测旧索引。待所有活动服务和客户端都支持 v2、匿名多报价已迁移并完成整组恢复复核后，再评审旧通道与顺序适配器退役。正式发布、退役和阶段签认均未授权。

冻结组合 `FR01-28c44239c4b3` 的重测为 e04-shop、e04-legacy、e04-reverse。上下游、测试包、结果、独立回执和输入摘要见 [冻结记录](verification-fr01.json) 及 [反向复核](review-D.md)。
