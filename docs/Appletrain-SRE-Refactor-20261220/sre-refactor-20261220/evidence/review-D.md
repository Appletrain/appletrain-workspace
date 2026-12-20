# D03 独立复核 · 新客户端连接旧服

2026-12-20，测试服务器隔离副本 `e04-reverse` 双端通过。普通界面和票券界面各点击一次有效商品按钮，新客户端均明确提示版本不兼容，旧服未收到购买包，未扣款或发放。这是对 [D03](../cards/D03.md) 的反向组合补测。旧客户端连接新服和同版重排见 [D 的验证记录](D.md)。

## 版本与独立复核

主执行者在测试服务器运行专服 GameTest 和一个真实游戏客户端。复核人独立编写[验证模组](../../../../verification/sre-refactor/reverse/)，仅静态检查产物和取回的原始记录。双方均使用 CLASSIC。逐项重新计算本地 JAR 的 SHA-256，与 `build/sre-20261220/remote/pairs/e04-reverse/summary.json` 的完整摘要一致。下表显示前 16 位。

| 进程 | L1 | Core | 验证模组 | 结果 |
| --- | --- | --- | --- | --- |
| 旧专服 A04 base | `83dc41f25b1a2107` | `c7412512f9419dc3` | `354e927302454654` | `server.result=ok` |
| 新客户端 frozen01 | `780eb2945483f916` | `f6e59c4958bad931` | `354e927302454654` | `pair_one.result=ok` |

检查 `frozenqa-reverse.jar` 中重映射后的常量池，以 `scripts/role_boundaries.py` 解析类、成员和描述符，并沿 Wathe、Minecraft 和 JDK 父类查找继承成员。服务端与共享入口引用的 35 个业务类型、50 个成员均可在旧依赖中解析。客户端的 12 个业务类型、24 个成员均可在新依赖中解析。将客户端类静态对照旧依赖，可重现两个缺失类型和三处缺失成员，分别为 `StoreOfferBuyPayload.ID`、`AppleShopBuyPayload.Bound.TYPE`、`SREPlayerShopComponent.displayedToken()`。这些引用仅在客户端入口。

## 拒绝路径

旧服的 `StoreBuyPayload.Receiver` 将整数位置交给 `SREPlayerShopComponent.tryBuy`，旧同步数据没有 `OfferTicket`。旧服仍接受两个旧购买通道。新客户端确认两个旧通道可用，两个 v2 通道均不可用，且本地票据为空。`LimitedInventoryScreen.StoreItemWidget.displayedOrder` 在不支持 v2 时先显示 `message.tip.shop_version` 并返回空值，发送端仅在订单非空时发包。

客户端以 `SreFirst` 进入活动对局，歌手商店共五档同物品。探针分别调用可见、可用按钮中心的 `mouseClicked`，检查点击返回成功，点击前不存在同一提示，点击后当前覆盖消息为已翻译的版本提示，余额仍为 2000。验证模组只发测试回执，未自行构造购买包。

| 界面 | 目录位置（从零开始） | 商品目录价 | 新提示 | 旧服累计回执 |
| --- | --- | --- | --- | --- |
| 普通商店 | 4 | 500 | `message.tip.shop_version` | 2 |
| 票券商店 | 0 | 100 | `message.tip.shop_version` | 3 |

旧版 `NetworkReceiveStatisticsMixin` 对游玩连接使用 CLIENTBOUND 统计桶。按包 ID 合计两个方向，回执与服务端指令分别用独立的单向 ID。准备、两次点击、额外等待 20 个服务端 tick、最终确认时，旧服观察到回执数依次为 1、2、3、3、4，证明计数器确实收到客户端流量。五次检查中旧购买包和 v2 购买包均为 0，余额 2000、花费 0、购买前事件 0、提交事件 0、歌手曲目 -1、回放成交 0。等待期间逐 tick 检查玩家存活、角色和局内状态及扣款、发放、事件计数。

## 重跑和保留边界

在测试服务器使用干净的双端隔离副本。以新版本编译并重映射 `reverse`，两端加同一验证包和 `-Dpair.port=<port>`，旧专服另加 `-Dfabric-api.gametest`。等待回环监听标记 `listening=ok` 后启动唯一客户端 `SreFirst`。核对 `reverseserver.legacyserver`、双方 `passed=ok` 和两份 `reverse.txt` 的完整序列。此次归档的 SHA-256 如下。

| 文件 | SHA-256 |
| --- | --- |
| `summary.json` | `b81b98f5aaf85bfe491c21618be937e714c1a0e911da510634375eed5f642724` |
| `pair_one/reverse.txt` | `00c435db607540de8dd114291ad14ef86c1efc608c1d7488493562969935c4ea` |
| `server/reverse.txt` | `9427a46dc96f1f3aa49a46bb2483c6df2606e561be171080329ee7610003a7af` |

本次未启用红苹果动态报价。`TicketShopItem.onPress` 在没有该报价时沿用普通按钮逻辑，因此不能据此认定动态报价分支已运行。此证据限于上述双端版本、两个窗口中的自动点击及观察时段，不覆盖真人对局、全量下游组合或正式签批。
