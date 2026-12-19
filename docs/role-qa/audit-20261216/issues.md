# 待复核问题与阻塞

已复现 P2 一项，P0、P1、P3 暂无确认项。按 [原始异常](exceptions.json) 和 [逐剧本记录](live.json) 查找关联角色。

* QA-01 · 跨局异常。在 A 端连续使用多角色剧本后，多个 exceptions 断言出现西部牛仔 NPC 队列键冲突。见 real_xiaoyu01/xiaoyu_huang 的 s051。DurableOutbox.enqueue 第 102 行在相同键对应不同数据时抛错。需隔离存档、事件键和回合初始化验证来源。不要把这些异常独立归给每个角色。
* QA-02 · 离线身份。部分剧本同时出现玩家资料 HTTP 429。优先使用预热好的测试皮肤和受控加载条件，分别确认皮肤、身份标记与角色功能。语音、音效未验收。
* QA-03 · 吉良吉影。基础剧本 s020 缺 rewind_ready，阻塞死亡回溯。扩展剧本要另查，不能以赋职成功代替该事件。
* QA-04 · 伊吹萃香。标准剧本 s014、s063 缺 owner。原始包比较依据旧快照，当前三份运行层与本地清单另已逐包校验。黑色遮挡、变身及恢复见 [视觉记录](visual.md)。
* QA-05 · 赏金猎人、丰饶猪、均衡的巫女、酒狐等有目标、投喂、物品或参数前提未证实。先核验事件是否被接受、同一投喂者的 600 tick 冷却和实际主手，再定级。


## AT-1216-001 · P2 · Paths-Role 吉良吉影引爆冷却

使用 pathsrole_kira_full 完成标记，s045 左击头像，s049 右击，等待 5 tick，关闭 UI 后在 s052 读服务端 DetonateCooldown。中文图鉴写 5 秒，对应上限 100 tick，实际仍有 191 tick。旧报告为 192 tick，本轮复现。证据在 evidence.zip 的 extra_paths-role-01/pathsrole_kira_full/ 下，见 requests.jsonl、responses.jsonl、scenario.json。原图按该目录下 frames.jsonl 在独立副本回查。

PacketHandler.handleKiraDetonate 第 266 行和 handleKiraDetonateAll 第 376 行均传入 200。单体路径有本轮实机读数，群体路径仅源码。建议统一引用图鉴约定的 100 tick 常量，复测 99、100、101 tick 的实际可用性。其他异常另查。

R122 从 nostalgist 变为 killer，R244 从 anderson_lurking_disguise_robot 变为 avenger，均为 s006 与 s009 不同。R215 初次被旧目录命名空间误拦。复测与当前覆盖见 verification.json。
