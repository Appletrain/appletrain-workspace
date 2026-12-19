# Architecture & Storage (`habitrain-lottery`)

> 源码与文档依据：`mods/habitrain-lottery/src/main/java/com/habitrain/lottery/HabiLotteryMod.java`、`docs/architecture-guardrails.md`、`README.md`。

---

## 1. 包结构与功能边界（`com.habitrain.lottery`）

| 包 | 职责 |
| --- | --- |
| `api/player/` | 玩家资产公开 API v2：`HabiLotteryApi`、`HabiCardApi`、`HabiCardKind`（6 种：`civilian`/`neutral`/`neutral_for_killer`/`killer`/虚拟 `self_select`/虚拟 `limit_break`）、`HabiMailApi`、`HabiTitleApi`、`HabiSkinPlayerApi`、`HabiSystemItemApi`、`ApiGuards` |
| `api/skin/` | 独立皮肤目录 API v3（`HabiSkinApi`、`SkinDefinition`、`SkinQuality`、`SkinItems`、`SkinRegistrar`、`SkinRegistrationTransaction`）与特效/音效/卡片文字 API v1（`SkinEffects`、`SkinSounds`、`SkinCardText`），**零上游引用** |
| `api/daily/` | 每日任务公开 API v2（`HabiDailyTaskApi`） |
| `api/bridge/` | `LotteryPublicQueryAndSkinApi` 提供开箱与每日任务快照、每日商店购买和[客户端衣柜控件注册](../client/state-isolation-and-ui.md)。沿用现有 `fabric.mod.json` 能力键 |
| `storage/` | 世界数据路径（`WorldLotteryPaths`、`MetaFeaturePaths`）与 `PlayerLotteryStore` / `PlayerLotteryData`（`version = 2`）主账本 |
| `mail/` / `crate/` / `backpack/` / `warehouse/` / `card/` / `title/` / `daily/` / `grant/` | 邮箱、开箱与周/月品质配额（WHITE/BLUE/PURPLE/GOLD/RED）、背包预约、账户仓库、阵营卡/自选卡/破限卡、称号、14 种每日任务与每日商店 |
| `record/` | 对局详情录制（`MatchDetailRecorder`）与本地对局记录索引（`LocalMatchRecordStore`） |
| `bridge/` | `LotteryQueryBackend` 提供查询实现。`SkinStateCoordinator`、`InventorySkinApplier`、`SkinEffectRuntime`、`DisguiseIdentityBridge`、`RestAreaStateBridge` 负责与 SRE / Core 交互 |
| `skin/` | 独立皮肤引导（`SkinContentBootstrap` 按扩展 mod ID 字典序注册 + 事务回滚）、`SkinComponents`（`habitrain_lottery:skin` / `skin_custom_sound`）与网络同步（受 `verifyIndependentSkins` 保护） |
| `network/` | 服务端/双端网络包与分页协议（`LotteryNetwork`、`MailboxPages`、`CrateNetwork`、`MatchRecordNetwork`、`SelfSelectAdminNetwork`、`DailyTaskAdminNetwork`、`DailyShopNetwork`） |
| `mixin/` & `mixinplugin/` | Mixin 类（纯净受管包）与独立插件包 `mixinplugin/HabiLotteryMixinPlugin` |
| `command/` | `/hlt`（别名 `/habitrain_lottery`）：管理命令需 OP + 专用服 Core `MenuGate` 放行；玩家命令受 `PlayerStateGate` 门控 |
| `block/` / `config/` / `time/` / `meta/` | 方块（`login_calendar`、`mailbox`、`daily_task_board`）、旧配置退役（`LegacyConfigRetirement`）、世界时钟（`LotteryDayClock`） |

### 跨模组调用边界与已退役功能（不可回流）

- **只消费 `habitrain_core` 公开 API**：仅允许引用 `com.habitrain.core.api.*`（**不含 `api.spi`**）；`MatchDetailRecordMixinsTargetTest` 字节码校验 `record` / `client.record` 严禁引用 `com/habitrain/core/{game,config}/`；`RolePoolVisibility` 必须委托 `RoleVisibilityApi.filterVisible`。
- `RestAreaStateBridge` 直接调用 Core 的 `MatchRestStateApi`。查询出现运行时异常或链接错误时，邮件与用卡按休息中拒绝，铭牌显示先用 `isAvailable()` 判断，接口不可用时按非休息处理。服务端 `DisguiseIdentityBridge` 通过 SRE 的 `AmonPlayerComponent.getDisguiseTarget()` 读取可空的目标 UUID。
- **已退役功能**：旧金币、抽数、兑换、奖池和抽奖终端已移除，严禁回写或折算绿苹果；上游账户金币本模组加载后只减不增（保留维修模式解锁扣费）；仓库仅展示账户奖励；本模组不内置皮肤内容（全由 `habitrain_lottery_skins` 扩展提供）。

### 开箱与每日商店接口

`HabiLotteryMod.onInitialize()` 只安装一次 `LotteryQueryBackend`。`LotteryPublicQueryAndSkinApi.available()` 只表明后端已注册。服务端查询还需满足 `ApiGuards.isServerThreadAndReady()`，涉及玩家时要求该玩家在当前服务器在线。条件不满足时查询返回空集合或空 `Optional`，后端不跨存档保留玩家对象。

- `getCrateQuotas(crateId)` 按品质返回只读快照，跳过无限额项，保留上限为零的项。已用量包含已产出量与待结算预留量，`allows` 表示还能否再分配一份。`nextRefreshEpochSecond` 按 `LotteryDayClock` 时区计算下一周或下月起点。`getCratePool(crateId)` 返回奖池设置和额外奖励快照。
- `getDailyBoard(uuid)` 提供绿苹果、角色卡和任务进度。`getDailyOffers(uuid)` 提供商店商品、价格、限购及对局锁定状态，展示依据是文本与奖励类型，当前 `displayIcon` 为 `ItemStack.EMPTY`。
- `isDailyShopOpen()` 可用于展示。已向玩家报价的购买必须调用 `tryBuyDailyOffer(player, offerId, expectedPrice)`，由 `DailyShopService.buy` 重新核价并返回原状态码（含 `price_changed`）。两参数重载只适合按当前价格即时执行的服务端操作。

---

## 2. 世界数据目录与 `AtomicJsonFiles` 原子写盘

全部玩家资产保存在 `<world>/habitrain_lottery/`，不依赖上游 MySQL：

```text
<world>/habitrain_lottery/
  config/
    clock.json
    crates.json
    daily_tasks.json
    self_select_roles.json
  players/<uuid>.json                # 绿苹果、系统物品、皮肤解锁/数量/装备、有界收据窗口、pending 集合
  mail/players/<uuid>.json           # 离线/在线邮箱与附件
  backpack/players/<uuid>.json       # 账户背包资产
  records/                           # index.jsonl + matches/<matchId>.json
  titles/                            # catalog.json + players/<uuid>.json
  reward-deliveries/<uuid>/<tx>.json # 跨文件奖励投递意图与回执
  faction-refunds/<uuid>/<act>.json  # 每次用卡独立编号的退款记录
```

- **`AtomicJsonFiles` 铁律**：使用每 JVM 唯一 `.tmp`（`CREATE_NEW`）→ 可选 `fsync` → 原子更新 `.bak`（更新 `.bak` 失败则中止替换）→ `ATOMIC_MOVE`。读取坏文件时隔离至 `.corrupt-<ts>` 并尝试从 `.bak` 恢复；无法恢复时返回 `Status.CORRUPT`，**严禁**静默返回空对象覆盖玩家资产。
- **离线缓存淘汰**：`PlayerLotteryStore` 超过 `MAX_OFFLINE_CACHE = 64` 时淘汰干净离线条目。

---

## 3. 无 DB 多文件 JSON 账本两阶段范式（强制）

任何“扣减资产 A 换取资产 B”或跨多文件写入的业务（每日商店购买、开箱、邮件领取、用卡激活/退款）必须严格执行：

1. **前置纯校验（零副作用）**：
   - 检查 `!isFlushDeferred()`、目标 Store 非 `corrupt`、全维度对局门禁 `ServerMatchGate.hasActiveMatch`（空维度或异常一律 fail-closed 返回 `true`）、玩家状态门禁 `PlayerStateGate.spectatorRestOrDead`（组合旁观/`RestAreaStateBridge`/死亡，fail-closed `true`）、目标资产存在性及余额/配额不溢出。
   - 管理员负附件扣款邮件须先校验全部资产充足，不足直接拒绝。
2. **第一阶段（主账本原子预扣 + 意图单落盘）**：
   - 落盘意图文件（`RewardDelivery` / `CrateService.PendingOpen` / `MailClaimTransaction` / `CardActivationJournal`）并在主账本单次原子写入完成扣减与业务单号绑定；任一步失败（含 `Error`）立即回滚内存快照并清理未生效意图单（`Error` 回滚后原样重抛）。
3. **第二阶段（幂等收据投递）**：
   - 通过带去重收据的投递器向外部 Store 发奖，确认收据落盘后清理临时意图文件；未完成奖励的主账本回执单独保留，不受历史有界窗口裁剪影响。
4. **重连与重启恢复门禁对齐**：
   - `SERVER_STARTED` 与 `JOIN`（经 `server.execute(...)` 延后执行，跳过假玩家）触发的 `recoverPending` 必须遵守与实时领奖一致的对局门禁，且恢复邮件附件后必须同步标记 `claimed = true`。

---

## 4. 生命周期与异常隔离铁律

- **`SERVER_STARTED` 失败即中止**：`LegacyConfigRetirement.retire()` 返回 `false` 或启动异常时必须调用 `abortPlayerStoreStartup()`，防止半初始化写坏存档。
- **`SERVER_STOPPING` 异常隔离**：外层 `try/catch/finally`，内部每步（`MailDispatchExecutor`、`LotteryBackupService`、未完成用卡退款、箱子/主账本/每日/商店/称号/对局记录落盘）均通过 `runQuietly(...)` 独立执行，确保单步失败绝不跳过同服其他模组的停服收尾（注意 `runQuietly` 有 `Runnable` 与 `BooleanSupplier` 重载，对 `void` 方法使用 lambda 防重载歧义）。
- **`DISCONNECT` 清理**：取消开箱动画、刷盘玩家与称号缓存、清理 `BackpackJoinService`、`LotteryNetwork` 限流器、`SkinStateCoordinator` 背包指纹与 `DailyTaskTracker`。
- **启动时修复战绩索引**。以 `records/matches/*.json` 中完整的实体为准。重新生成的 UTF-8 内容与 `index.jsonl` 逐字节相同且无需裁剪时，跳过备份和写盘。其余情况按原子替换流程处理，先成功写入索引再删除超限实体。不得凭文件大小或修改时间跳过实体校验。
