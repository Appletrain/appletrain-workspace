# 对局、断线和商店

## 1 适用范围

修改 L1 开局、组队、排队、投票、断线、商店、结算及 Core 桥接时使用。L1 主包提供 `starrailexpress_lifecycle_v2`，配套 Core 依赖同一能力。打包及回退见[候选规范](../../guides/release-candidates.md)。下游扩展按公开分类器编译，`GameSession`、`ServerDisconnect` 和 `ShopRound` 均为宿主内部实现。

## 2 入口签名

- L1 的 `GameLifecycleEvents.RESERVE_START` 回调为 `boolean reserve(ServerLevel, UUID request, boolean confirmation)`。`START_RESOLVED` 通知 `void resolve(ServerLevel, UUID request, boolean started)`。保留原有 `ALLOW_START`、`START_FAILED` 和 `START_CONFIRMED`。开始请求可多次经过预约，本轮 ID 保持一致。
- 停局许可为 `ALLOW_STOP.allow(ServerLevel, @Nullable String winnerId)`。`FINALIZE_ROUND` 使用 `boolean begin(ServerLevel, FinalizationScope)`。已注册的清理在作用域关闭时按逆序执行。
- Core 的 `MatchStateApi.assignment(ServerPlayer)` 可取得 `Optional<MatchAssignment>`。角色延期动作使用 `executeIfRunning(MinecraftServer, Consumer<ServerPlayer>)`。只用回调中重新解析的玩家。
- 两个宿主内部各使用本层的 `ServerDisconnect.connection(Disconnect)` 和 `ServerDisconnect.round(Disconnect)`。L1 另有仅处理旧连接对象的 `handler(Disconnect)`。
- 具名报价由 `OfferKey(ResourceLocation role, String id)` 标识。新客户端提交 `StoreOfferBuyPayload(OfferKey key, int displayedPrice, UUID token)`。

## 3 数据和时序

1. 同一服务器只允许一项预留。Core 的 SingleMatchGate 校验服务器代次、局次、维度和请求 ID。取消只释放所拥有的预留。原生准备超过 6000 游戏 tick 进入超时清理。Core 下一次 tick 确认运行后，角色绑定动作才可执行。
2. 断线通知可能来自网络线程。仅在服务器线程读玩家表、访问 CCA、修改世界或发布死亡。连接清理核对 handler、玩家实例、当前登录和服务器代次。局内回调再核对原世界和局次。快速重连要考虑新 JOIN 先于旧清理。统计不得用上次落盘覆盖已加载的内存条目，维修退出须释放旧锁，原库存只在安全大厅归还。
3. `starrailexpress:store_buy_offer_v2` 依次编码角色资源名 UTF 最长 256、报价路径 UTF 最长 192、展示价 VarInt、一次性 UUID。凭据只同步给所有者，绑定本局账户、角色、目录版本，有效 600 tick。价格、余额、限购、冷却均由服务器校验。旧索引报文的字段保留。只有可唯一映射的旧订单能执行。
4. 同局重连的余额、累计支出、手雷与商店冷却在 `UNLOADED_WITH_PLAYER` 实体卸载时保存在局内账户，核对 UUID 表中的旧玩家对象。相同角色的 JOIN 只取一次，冷却扣除离线经过的 tick。禁止持久化凭据和单局账目。按角色完整资源名及报价名记录实付与回放。
5. 胜利裁决收集候选，否决不得公布赢家。成功路径保留 `BEFORE_STOP`、`FINALIZE_ROUND`、`OnGameEnd` 和 `AFTER_WIN_STATS` 的相对顺序。重复终结不能再发布。旧胜者短名只在唯一时解析。持久化失败保留局 ID 或请求 ID，按业务键复核。

### 登录、离线与维修库存

Fabric 默认 JOIN 由 `PlayerConnectionHooks` 执行一次物品和效果清理，再确定出生点或旁观位置。100 毫秒后的 `PlayerJoinUtils` 重定位必须核对玩家和原世界实例、休息区及复活状态，禁止重复清包。Core 的 `repair_revoke` 和 `repair_restore` 分别在默认阶段前后运行。两仓初始化顺序可以改变，不得依赖注册先后。

至少分别用 JVM 参数 `-Dfabric.debug.disableModShuffle=true` 配合 `-Dfabric.debug.loadLate=habitrain_core` 和 `-Dfabric.debug.loadLate=starrailexpress` 运行 Core 生命周期。覆盖新连接抢先、断线回调抢先、连续断线、停服、局中旁观、初始化、恢复后定位与中途取消飞行。恢复文件保护见 [Core 服务端](../../habitrain-core/common/architecture-and-lifecycle.md)。

## 4 拒绝与恢复

| 条件 | 动作 |
|---|---|
| 竞争开局、迟到确认、上一局技能 | 拒绝过期请求，保留新预约、当前余额和大厅任务 |
| 同 UUID 换连接或换世界 | 丢弃与替代玩家冲突的旧操作。按连接对象索引的旧缓存单独回收 |
| 凭据过期、报价重排歧义、价格变化、非存活买家 | 不发货、不扣款，按当前权威目录重新展示 |
| 发放返回 false | 回滚本地背包、余额、支出和冷却 |
| 发放抛错或外部副作用不明 | 保留待核对项并阻止重复提交。禁止自动补发 |
| 否决、结算回调异常或写入异常 | 核对提交阶段，已提交的业务键不得再次发奖 |

## 5 正例、基准与反例

同一物品的两档回调使用相异的具名报价。单项旧物品采用 `item/<namespace>/<path>`。未命名多档必须能按原始资源与回调逐项还原，再使用 `legacy/slot_<原位置>`。拿物品 ID 或可变位置作为多档报价唯一身份会使重排后的购买和限购错位。

## 6 回归断言

按[构建规范](./build-publish-and-testing.md) 运行 L1、Core 和 Lottery 的独立生命周期套件。检查 `RefactorGameTest` 的跨局与连接替换、`OfferGameTest` 的普通与抢先重连、`CoreRestAreaGameTest` 的维修退出、`ServerDisconnectTest` 的服务器更替及 `PlayerStatsManagerSnapshotTest` 的脏统计。两个真实连接分别检查授权、重连全量快照、结算和撤装。执行 `scripts/check_l1_l2.py --dist --strict-api` 时源码与字节码均不得绕过断线入口。

## 7 常见错误与修正

直接在网络回调按 UUID 查世界并淘汰玩家会与 tick 并发。持有旧玩家对象到下一局还可能误扣款。L1 内部注册断线回调时区分会话寿命。以下代码为两个独立的使用示例。

```java
ServerDisconnect.connection((handler, server) -> sessions.remove(handler.player.getUUID()));
ServerDisconnect.round((handler, server) -> releaseRoleEffects(handler.player));
```

下游角色异步工作在服务器线程取得当前分配后再排队。回调中使用 `live`，失效时没有动作。

```java
MatchStateApi.assignment(player).ifPresent(ticket ->
        ticket.executeIfRunning(server, live -> applyEffect(live)));
```
