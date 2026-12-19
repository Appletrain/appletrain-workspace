# 实机缺陷与复测

按根因归并。P1 表示身份或核心机制受到明显影响，P2 表示功能、参数或画面与约定不符。以下问题均未改业务源码。

## AT-LIVE-001 · P2 · paths-role · R239 吉良吉影

**复现**　空手标记两格处的 QaPeer，在背包用左右键操作目标头像。检查首次生效和至少 100 tick 后的状态。

**预期**　中文图鉴约定 5 秒，100 tick 后冷却应已结束。

**实测**　Solo s052 剩 191。双端 s045 剩 179，s048 再过 112 tick 仍剩 70，s059 恢复为零。

**定位**　[mods/paths-role/src/main/java/org/agmas/pathsrole/network/PacketHandler.java:266 handleKiraDetonate](../../../mods/paths-role/src/main/java/org/agmas/pathsrole/network/PacketHandler.java#L266)。单体路径传入 200。第 376 行批量路径也为 200，仅静态核查。

**建议**　确认设计后统一使用冷却常量，覆盖 99、100、101 tick 和批量路径。

**复测**　双端与单端均复现，未修复。

[双端采样](pictures/live_R239_timer.jpg) · [配对帧索引](pictures/live_R239_timer.json) · [请求、响应和日志](evidence.zip) 中的 `pair_live_R239_timer/live_R239_timer/`。

[16A 原帧](originals/pair/live_R239_timer_host_1797428484764.png) · [16B 原帧](originals/pair/live_R239_timer_observer_1797428484767.png)

## AT-LIVE-002 · P2 · paths-role · R241 均衡的巫女

**复现**　独立起局，分别预置 99、100、200 金币后按 G。对比 s030、s033 及 s045。

**预期**　大结界消耗 200 金币，低于 200 时应拒绝。

**实测**　99 被拒。100 成功且余额为 0。200 成功且余额为 100。成功两局均有双端红墙，结束消失。

**定位**　[mods/paths-role/src/main/java/org/agmas/pathsrole/game/roles/paths/equilibrium/reimu/ReimuPlayerComponent.java:307 activateBarrier](../../../mods/paths-role/src/main/java/org/agmas/pathsrole/game/roles/paths/equilibrium/reimu/ReimuPlayerComponent.java#L307)。第 53 行 BARRIER_COST 为 100，第 316 和 320 行据此检查和扣款。

**建议**　确定定价并统一图鉴、消息和实现。另核文案半径 24 与代码 35 的边界。

**复测**　单端及双端三档复现，未修复。

[双端采样](pictures/live_R241_cost100.jpg) · [配对帧索引](pictures/live_R241_cost100.json) · [请求、响应和日志](evidence.zip) 中的 `pair_live_R241_cost100/live_R241_cost100/`。

[9A 原帧](originals/pair/live_R241_cost100_host_1797428400797.png) · [9B 原帧](originals/pair/live_R241_cost100_observer_1797428400771.png)

## AT-LIVE-003 · P1 · tulpa-addon · R276 图帕

**复现**　A 是图帕，B 是 3 格内的平民。A 用 G 绑定 B，B 不使用信件。

**预期**　转化前图帕保持隐身。

**实测**　s031 已绑定且仍隐身。s033、s045 角色未变，Transformed 为 0，隐身已消失。第 11 对起 A 的手及 B 眼中的 A 均可见。

**定位**　[mods/tulpa-addon/src/main/java/org/agmas/tulpa/cca/TulpaPlayerComponent.java:145 serverTick](../../../mods/tulpa-addon/src/main/java/org/agmas/tulpa/cca/TulpaPlayerComponent.java#L145)。wantInvisible 同时要求未绑定和未转化。每 20 tick 检查时会在绑定后移除自身隐身。

**建议**　按最终设计校正结束条件，保留其他来源的隐身，再测用信、死亡、退服与转职。

**复测**　Solo、假人绑定及真实 B 目标均复现。未判碰撞和无关第三人可见性。

[双端采样](pictures/live_R276_target_near.jpg) · [配对帧索引](pictures/live_R276_target_near.json) · [请求、响应和日志](evidence.zip) 中的 `pair_live_R276_target_near/live_R276_target_near/`。

[10A 原帧](originals/pair/live_R276_target_near_host_1797428374952.png) · [10B 原帧](originals/pair/live_R276_target_near_observer_1797428375039.png) · [11A 原帧](originals/pair/live_R276_target_near_host_1797428376738.png) · [11B 原帧](originals/pair/live_R276_target_near_observer_1797428376657.png)

## AT-LIVE-004 · P2 · star-rail-express · R183 幽露 · F5 视野

**复现**　在第一人称启动魂游，依次切正面、背面再回第一人称。对照直接 Esc 退出。

**预期**　魂游应能观察场景，视线不被本体完全遮挡。

**实测**　A 在两个第三人称视角只见贴满屏幕的灰色眼睛，第一人称仍能看见场景。B 正常看到站立本体。

**定位**　[mods/star-rail-express/src/main/java/org/agmas/noellesroles/client/YouluFreeCamClient.java:36 enter、:74 tick](../../../mods/star-rail-express/src/main/java/org/agmas/noellesroles/client/YouluFreeCamClient.java#L36)。镜头从本人眼睛起算，固定视点后 F5 仍渲染本体，画面与摄像机落入头部相符。

**建议**　魂游期间单独处理本地本体遮挡或锁定第一人称，退出后恢复原视角。

**复测**　两版测试桥均复现。观察端未发生遮挡。

[双端采样](pictures/live_R183_escape.jpg) · [配对帧索引](pictures/live_R183_escape.json) · [请求、响应和日志](evidence.zip) 中的 `pair_live_R183_escape/live_R183_escape/`。

[11A 原帧](originals/pair/live_R183_escape_host_1797429302833.png) · [11B 原帧](originals/pair/live_R183_escape_observer_1797429302934.png) · [12A 原帧](originals/pair/live_R183_escape_host_1797429303801.png) · [12B 原帧](originals/pair/live_R183_escape_observer_1797429303771.png)

## AT-LIVE-005 · P2 · star-rail-express · R125 小野冢小町

**复现**　在空场同高放置多个平民。正前、侧方各距 2 格，另测 2.5 和 2.51 格。按 G 后对照 s032 和 s036。

**预期**　图鉴写震飞周围 2.5 格玩家，未列正前方例外。

**实测**　正前 2、2.5 格未动。侧面 2 格到 3.097，侧面 2.5 格到 3.597。2.51 格侧面或后方也受影响，3.5 格未动。

**定位**　[mods/star-rail-express/src/main/java/org/agmas/noellesroles/content/item/BowenBadgeItem.java:45 fowardAndKnockbackPlayerNearby](../../../mods/star-rail-express/src/main/java/org/agmas/noellesroles/content/item/BowenBadgeItem.java#L45)。第 53–60 行取扩张盒并排除正前碰撞盒。中心距与实体边界口径也不同。

**建议**　先确认前方豁免与半径定义。若按中心距，做半径过滤，按设计标明方向例外。

**复测**　两组假人对照与 B 独立实体坐标复核，判方向差异。距离口径待设计确认。

[双端采样](pictures/live_R125_edges.jpg) · [配对帧索引](pictures/live_R125_edges.json) · [请求、响应和日志](evidence.zip) 中的 `pair_live_R125_edges/live_R125_edges/`。

[10A 原帧](originals/pair/live_R125_edges_host_1797429265721.png) · [10B 原帧](originals/pair/live_R125_edges_observer_1797429265647.png)

## AT-LIVE-006 · P2 · star-rail-express · R183 幽露 · 取消操作

**复现**　第一人称空手用技能进入魂游，按使用键或鼠标右键，最后按 Esc。

**预期**　图鉴和简述均列出右键退出且不进冷却。

**实测**　提示为 ESC 取消。s031 已激活，s033、s039 仍在魂游，s042 Esc 后退出。

**定位**　[mods/star-rail-express/src/main/java/org/agmas/noellesroles/client/YouluFreeCamClient.java:65 tick](../../../mods/star-rail-express/src/main/java/org/agmas/noellesroles/client/YouluFreeCamClient.java#L65)。取消包在打开界面时发送。使用键按住 2 和 8 tick 也未退出。窗口事件有投递记录，未单独验证鼠标回调。

**建议**　统一图鉴与按键，若保留右键则处理使用键并避免与物品交互冲突。

**复测**　标准使用键、窗口投递及 Esc 对照。按图鉴与实际提示冲突定级。

[双端采样](pictures/live_R183_mixed.jpg) · [配对帧索引](pictures/live_R183_mixed.json) · [请求、响应和日志](evidence.zip) 中的 `pair_live_R183_mixed/live_R183_mixed/`。

[11A 原帧](originals/pair/live_R183_mixed_host_1797430428417.png) · [11B 原帧](originals/pair/live_R183_mixed_observer_1797430428536.png)

## AT-LIVE-007 · P2 · star-rail-express · M04 矮小 · R031 平民、R271 酒狐

**复现**　基线倍率 1，使用 changeModifier 加入 stupid_express:tiny，潜行后起身再移除。

**预期**　人物应变矮，源码定义 -0.15。

**实测**　平民 s028 为 1，s031 和 s035 标记生效却仍为 1，s047 移除后也是 1。酒狐对应 s030 也为 1。

**定位**　[mods/star-rail-express/src/main/java/pro/fazeclan/river/stupid_express/constants/SEModifiers.java:241 assignModifierComponents](../../../mods/star-rail-express/src/main/java/pro/fazeclan/river/stupid_express/constants/SEModifiers.java#L241)。分支删除旧的 TINY_MODIFIER 后没有重新添加。

**建议**　赋予时应用本修饰符的属性增量，补齐移除和互斥切换测试。

**复测**　管理命令路径双角色复现，未验证随机分配。

[双端采样](pictures/live_R031_control_04.jpg) · [配对帧索引](pictures/live_R031_control_04.json) · [请求、响应和日志](evidence.zip) 中的 `pair_live_R031_control_04/live_R031_control_04/`。

[13A 原帧](originals/pair/live_R031_control_04_host_1797431496241.jpg) · [13B 原帧](originals/pair/live_R031_control_04_observer_1797431496265.jpg)

## AT-LIVE-008 · P2 · star-rail-express · M05 高大 · R031 平民、R271 酒狐

**复现**　基线 1，使用 changeModifier 加入并移除 stupid_express:tall。平民转会计并清场。

**预期**　标记移除后倍率应恢复为原有值。

**实测**　s031 为 1.0763，s047 标记已清、s050 已转职、s064 已清场仍为 1.0763。酒狐 s045、s059 同样残留，后续侏儒以 1.0763 起步。

**定位**　[mods/star-rail-express/src/main/java/pro/fazeclan/river/stupid_express/constants/SEModifiers.java:253 assignModifierComponents](../../../mods/star-rail-express/src/main/java/pro/fazeclan/river/stupid_express/constants/SEModifiers.java#L253)。使用永久属性修饰，移除回调 101–108 没有对称移除高大。

**建议**　在移除事件和局间清理时只删除所属 ID，勿删除其他来源的体型加成。

**复测**　管理命令路径双角色复现。测试清场不等同正常局末，重登和自然局末待验。

[双端采样](pictures/live_R031_control_05.jpg) · [配对帧索引](pictures/live_R031_control_05.json) · [请求、响应和日志](evidence.zip) 中的 `pair_live_R031_control_05/live_R031_control_05/`。

[12A 原帧](originals/pair/live_R031_control_05_host_1797431549091.jpg) · [12B 原帧](originals/pair/live_R031_control_05_observer_1797431548936.jpg) · [17A 原帧](originals/pair/live_R031_control_05_host_1797431552954.jpg) · [17B 原帧](originals/pair/live_R031_control_05_observer_1797431552832.jpg)
