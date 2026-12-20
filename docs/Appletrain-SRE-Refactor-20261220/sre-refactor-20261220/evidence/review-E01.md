# E01 独立技术复核 · G 受击与双人提示

2026-12-20 · 独立复核者 Codex（edges） · 冻结前，依据 [PILOT G](../PILOT.md) 第 1、2 项及 [G01](../cards/G01.md)。

**现有公开面可以表达非致命成功受击，以及两人各自获准的提示。** 需要在冻结时写清“合规受击”的判定条件。当前有两条不同的结算路径，没有同时覆盖原版伤害、SRE 直接淘汰、实际扣血和取消原因的统一通知。不能把一次允许死亡投票当成一次成功受击。

本次只检查公开产物、实现调用顺序与反例。未实现挑战包，未运行专服、客户端或两个连接的抓包。E01 的完整编译、旧插件兼容，E03 的实际下发和 G01 的连击仍需分别验收。

## 受击在哪一步成立

| 路径 | 服务端顺序与有效范围 | 对 G 的影响 |
| --- | --- | --- |
| 普通伤害 | Fabric `ServerLivingEntityEvents.ALLOW_DAMAGE` 可令 `LivingEntity.hurt` 提前返回 false。L1 `LivingEntityMixin.java:233–236` 在返回点只对返回 true、传入量大于零的 `ServerPlayer` 触发 `RoleBehaviorEvents.AFTER_DAMAGE`，签名为 `PlayerAction.run(ServerPlayer)`。 | 若以这次调用成功且双方仍存活参赛为准，可直接订阅这个公开通知一次。它只给受击者，不能推断攻击来源、实际扣血或整套武器动作的最终结果。 |
| 需要伤害来源的普通受击 | Fabric `ServerLivingEntityEvents.AFTER_DAMAGE` 在方法尾部对未死亡实体提供受击者、`DamageSource`、两项伤害值及 `blocked`。本机依赖 `fabric-entity-events-v1 1.8.0+2b27e0a419` 的 `LivingEntityMixin.java:137–149` 核实了取消早退及尾部判断。 | 若选这条路径，服务端限定玩家、来源、未格挡及有效正值。盾挡也能到尾部，伤害参数未扣除护甲、附魔等全部减免。两个 AFTER_DAMAGE 不要同时消费。 |
| SRE 直接淘汰 | `GameUtils.java:1374–1411` 的普通请求先过 `BEFORE_STANDARD_REQUEST`，五参数入口再过参与检查和 `BEFORE_KILL`。默认 `GameMode.java:184–376` 按顺序处理击杀触发、安全期、击杀归因、角色和事件否决、护甲与破盾后否决。强制路径绕过部分检查。 | 归因、`allowDeathByKiller` 和 `afterShieldAllowDeathByKiller` 均可先于其他监听器否决。破盾也可能立即返回。枪、刀可直接请求淘汰，分别见 `GunShootPayload.java:141`、`KnifeStabPayload.java:70`，不要求先调用 `hurt`。 |
| SRE 已完成淘汰 | `GameMode.java:421–509` 先处理角色死亡及可选遗体，再检查存活参与、切旁观并发死亡包。随后 `OnPlayerDeath` 分发 Core 的 `onDeath`、`onAnyDeath`，`OnPlayerDeathWithKiller` 再分发受害方及击杀方通知。奖励、掉落与成功记录之后才有 `PlayerEliminationEvents.AFTER_KILL`。见 `RoleEventDispatcher.java:666–679`。 | `AFTER_KILL` 只证明该淘汰路径完成，携带 `victim/killer/reason/forced`。若先在 `onAnyDeath` 清关系，届时关系已失效。断线强制淘汰也能到这里。死亡清理不能触发援护消费。 |

**真实反例**　`NunchuckHitPayload.java:65–75` 先调用 `hurt`，不使用其布尔结果，随后在撞墙或连击条件满足时还会调用 `killPlayer`。前者成功后即使后者被否决，也已产生一次普通受击。反过来，前者返回 false 也不保证后者不执行。按玩家加 tick 合并无法分辨同 tick 的两次独立受击。

建议 G 明确选取一种现有的、可取消的非致命受击事实，死亡独立解除关系。消耗前在服务器线程复核双方和截止 tick，先使关系失效再发定向反馈，反馈不造成伤害。若验收要求跨路径恰好一次的武器动作结算，或要求精确的生命值下降，则仍有**条件性缺口**。此时应在 E01 阻断相应冻结，先定义动作的起止和两条路径如何归并，再由掌握最终事实的引擎给出只读、不可否决的结算通知，带关联标识、受击者、来源和结果。仅凭当前 G 文本不建议新增上游事件。

## 两人分别能看见什么

1. **授权**　关系、双方身份和触发资格留在服务端。为每种许可内容分别声明带编解码器的 `StateScope.PLAYER`、`SyncPolicy.OWNER` 临时槽。用 `RoleStateApi.set` 分别写到拥有者与受援者自己的 UUID。受援提示只需有限状态，无需对方身份、私有计数或整个关系。不同完整槽 ID 可避免同一人兼任两种身份时覆盖。
2. **下发**　`RoleStateServiceImpl.java:304–338,665–676` 检查声明、启用项、类型和玩家 UUID，未要求收件人持有声明者角色。`RoleStateSyncService.java:148–169,250–277` 对 OWNER 的增量及快照都以槽上玩家 UUID 为准。跟踪者和旁观者没有自动权限。`OWNER_AND_TRACKING`、`ALL` 会扩大接收集，`RoleVisibilityApi` 用于角色目录过滤，均不适合这项授权。
3. **展示**　`RoleStateClientApi.read` 用本人 UUID、完整键和 PLAYER 作用域读取已同步镜像。仅显示可解码、有效且未到期的许可值。L1 `RoleClientAssets.java:129–137` 与 Core `RoleClientExtensionHooks.java:128–146` 按当前角色选择 HUD。对不同角色的受援者，可用已有 Fabric 客户端 `HudRenderCallback` 读取本人镜像，或用服务器定向发一次提示。不能假定注册在拥有者角色下的 HUD 会替另一角色绘制。
4. **撤销**　`RoleStateServiceImpl.java:342–368` 按声明的重置原因筛选槽。`ROLE_LOST` 与 `ROLE_ASSIGNED` 同时受玩家和角色限制，受援者自己的角色变更通常不会命中援护角色声明的槽。`MANUAL` 不按玩家筛选，可能清掉其他人的关系。`set(..., null)` 表示 PRESENT 且值为空，见 `RoleStateClientService.java:39–47`。可按键写无私有内容的失效值，客户端须判断其有效性。若另行要求精确删除单槽并读为 MISSING，现有公开接口缺少按键删除能力。

## 双方失效与重连

| 时点 | 必须核对的事实与操作 |
| --- | --- |
| 绑定及每次消费前 | 在服务器线程按 UUID 重新取得已连接玩家。确认不同人、同一局、同队、存活且 `PlayerParticipation.isActive`，并分别保留 `MatchStateApi.assignment` 返回的 `MatchAssignment`。每次校验两份 `isRunningFor` 和当前参赛资格。令绑定 tick 为 t，接受区间为 [t, t+80)，第 80 tick 即使清理回调尚未执行也不得消费。 |
| 任一方改角 | `RoleLifecycleHooks.onLost` 只覆盖所订阅角色。普通换角可从公开的 `ModdedRoleRemoved/Assigned` 观察。原生 `RoleChanges.java:74–82` 支持跳过通知，直接写入也可能无事件。每次消费前和每个服务器 tick 检查双份分配凭据。相同角色重发或 A→B→A 会改变序号，见 `SRETrackedMaps.java:229–250`。回滚也不倒退序号，旧授权应保守失效。静默换角的提示最迟在下一次清理检查撤销，不能据此声称同一调用栈内立即撤销。 |
| 任一方死亡、退局或断开 | SRE 的 `onAnyDeath` 可覆盖双方。原版死亡可用 Fabric `AFTER_DEATH`。在线退局、换世界和停局还须检查参赛资格、局标识和阶段。`PlayerConnectionHooks.java:26–33` 对仍参赛者尝试强制淘汰。另用 `ServerPlayConnectionEvents.DISCONNECT` 按 UUID 主动解除双方关系和许可，即便死亡未发生也执行。重复通知做成幂等，清理不重置无关限购或计数。 |
| 重连、到期和局末 | 断开时清服务端关系及两个临时许可，`Persistence.NONE/ROUND` 只说明内存存储。Core `LifecycleEventsRegistrar.java:319–325,451–488` 在 JOIN 发快照，断开不自动删除所有角色槽。`RoleStateServiceImpl.java:421–467` 会发送仍获准的旧值。客户端断开/切世界清镜像见 `ClientLifecycleHandler.java:224–232`。同 UUID 重连可能仍有同一局和分配序号，凭据不能代替断线清理。另在到期、局末和停服清理关系索引，槽声明局末重置。 |

**待运行验证**　交替对任一方执行换角、同角色重发、死亡、退局和同 UUID 重连，先取消一次再允许一次，补同 tick 连击、无关目标、第 79 与第 80 tick、两组关系并存。逐连接核对增量和重连快照，未授权者不收到专属字段，已解除者无有效许可。允许一次只产生一次反馈，所有清理分支均不触发反馈。

## 可复查输入

本地 `build/sre-20261220/dev/mods/<id>/build/libs/` 中 L1 5.1.0 与 Core 2.2.0 产物。用 `javap -public` 核对三个公开分类包和 Fabric 依赖，用 `javap -p -c` 核对主包中的实现顺序。实现类只用于审计。源文件行号对应本次隔离副本。工作目录 `build/sre-20261220/edges/` 保留 `review-E01-api.log`、`review-E01-order.log` 和 `review-E01-fabric.log`。此次读取前后 SHA-256 一致，以下为摘要前 16 位，用于区分后续重建。

| L1 主包 | L1 api | L1 role-api | Core 主包 | Core api |
| --- | --- | --- | --- | --- |
| `b6c0140cdb87dbdc` | `47b91713ed668c77` | `689afa2906dfff5c` | `93fa8cd03271263b` | `07c36678bdb79360` |
