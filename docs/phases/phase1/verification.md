# Appletrain 第二步本地验收记录

2026-12-18，在第一步完成后的工作树上执行。**SRE 5.1.0 与 Core 2.2.0 需一起升级或回退**。已构建本地 Maven 和 `dist/`，未发布到远端或正式服。17 个 L3/L4 成品的 SHA-256 与本次改动前一致。

## 生产 Mixin 对账

| 范围 | 第一步结束 | 第二步结束 | 净减少 | 第二步上限 |
| --- | ---: | ---: | ---: | ---: |
| SRE | 269 | 185 | 84 | 199 |
| Core | 236 | 103 | 133 | 112 |
| 其余 17 仓 | 351 | 351 | 0 | 351 |
| 19 仓合计 | 856 | 639 | 217 | 662 |

19 仓逐仓门禁通过，包含四个私有仓。新 SRE 的 185 项里双端 83、客户端 102。Core 的 103 项里双端 37、客户端 66。SRE 和 Core 的自注入均为 0，SRE 保留针对 Wathe 的覆盖。两仓生产代码均无 `@Redirect`。Core 仍有 23 对指向 SRE 的 Mixin 与目标类，主要涉及尚未迁移的角色行为和客户端兼容。

## 工作项

| 编号 | 负责范围 | 结果 |
| --- | --- | --- |
| 1.1 | L1 | 新增独立 `src/api/java`、`remapApiJar`、`verifyApiSourcePurity` 和 `verifyApiJar`。保留主包和 `:dev`。 |
| 1.2 | L1 | 接入战斗、经济与任务、角色与目标验证、局内生命周期和展示事件，接通餐盘附着物、只读槽位与回放采集。旧入口保留。 |
| 1.3 | L1 | 同仓自注入 63 → 0。背包面板、角色行为和引擎事件改用原生入口。键位、玩家渲染各有一个适配器。四个 P0 文件已去掉对 NoellesRoles 的逆向引用。 |
| 1.4 | L1、L2 | 移除 Core 介绍层撤回器和独立 guards 清单。SRE 在主干执行规则，Core 通过角色桥和技能目标校验器注册。 |
| 1.5 | L2 | 回放、武器道具、经济、任务和 HUD 改订阅事件。保留 Lottery 依赖的结算顺序和调用位置。SRE 局末显式发送既有通知包，触发 Core 客户端清理。 |
| 1.6 | L2 | API 迁入独立源码集，原包名保留。接入绑定物品、C2S 校验、角色规则、票夹选人、输入锁及客户端会话重置。 |

SRE 的 `modPacketVersion` 保留 5.0.0，窗口标题使用模组版本 5.1.0。Core 的能力版本与角色 API 版本保留 2.5 和 2.0。Core 独立编译 API，运行时把实现与 API 合并到同一代码来源，保持原有生命周期装配校验。两个接口包均在清单中声明 `Fabric-Loom-Remap: true`，仅供下游 `modCompileOnly`。完整运行包已经包含这些类。

## 构建与兼容性

- SRE 干净构建和本地发布通过。292 项测试通过，接口包 122,479 字节，低于 150 KiB。Core 干净构建和本地发布通过。2,190 项测试中 2,185 通过，缺少外部场景数据的 2 项基准与缺少 FFmpeg 的 3 项导出测试跳过。Core 接口包 664,300 字节。两个接口包均不含 Mixin。
- 用 Bing 的 Loom 配置建立独立编译探针，两个 Maven `:api` 构件均进入 remapped_mods。探针验证含玩家、物品和资源标识符的 Mojmap 签名。Lottery、Paths Role 在独立副本切换到新上游并重新生成映射缓存，原测试分别通过 688、13 项。Lottery 构建中 Loom 对 Core 的 `sources.jar` 报源码重映射不完整，二进制编译和测试通过。
- 将两份生产包与 17 份旧成品、运行依赖放入独立 Fabric Knot 服务端环境。实际加载并转换 145 个目标类，验证 4 个访问加宽字段。`verifyProductionMixins` 通过 57 个源码钩子和 5 个转换后处理器检查。另对旧包的 299 个方法选择器、79 个显式注入目标、39 个 Shadow 或 Overwrite、8 个 Accessor 或 Invoker、11,114 条成员引用和 9 个方法句柄做字节码对照，未发现新增失效项。
- `verify-dist.py --strict-drift` 校验 19 个成品，0 警告。升级热点硬门禁和 7 项工作区脚本测试通过。未放宽 Mixin 预算。

## 客户端与场景边界

客户端使用 19 仓开发映射构件，1920×1080，临时平坦存档。第二个独立客户端仅在回环地址提供联机房间，未连接线上游戏服务器。单人局在测试进程内将谋杀模式最低人数调到 1，以两选项投票结果触发原生开局，生产人数限制保持原值。

- 完成 6 次单人投票、开局、分配角色、结算与 3D 回放加载，5 次连接本机房间后返回单人世界，共 10 次切换。每局只收到一次 `ROUND_ENDED`，回放均达到 `READY` 并检查进入和退出通知，断连后旧连接代次失效。
- 实测 GUI 3 和 4、F6 低动效、衣柜动作按钮回执、任务面板数据、商店旧价拒绝和正确报价扣款。使用 40 个合成玩家档案测试头像选择，5 页各 8 项，逐项点击并检查回调无重复或遗漏。
- 角色专项覆盖巫毒目标、处决者商店解锁、交换者重复及自身目标拒绝、傀儡师收集和阶段推进、时停重复触发保护、指针方向锁定与解除。实机槽位探针验证只读、创建、跨线程写入拒绝和清除。
- 仍需预生产复核真实多人模式与地图两阶段投票、多人技能对抗、任务完整结算及语音回放。测试环境缺少麦克风与旁白组件，音频源及 Mojang 会话服务有环境报错。未验证多人满房、线上专用服连续对局或正式服滚动发布。

## 复测与回退

在工作区根目录执行下列命令。生产转换验证使用与本次构建完全一致的 JAR 和相应的 Mixin 导出目录，重新构建后须重新生成导出。

```bash
(cd mods/star-rail-express && ./gradlew clean build publishToMavenLocal --no-daemon)
(cd mods/habitrain-core && ./gradlew clean build publishToMavenLocal --no-daemon)
python3 scripts/check_mixin_ratchet.py --workspace . --phase 1 --all
python3 scripts/check-upgrade-hotspots.py --all --strict
python3 scripts/verify-dist.py --strict-drift
python3 -m unittest discover -s scripts -p 'test_*.py'
```

本地临时探针及日志在 `build/phase1/`，不随包分发。关键文件为 `final-*.log`、`expanded.log`、`verify-expanded.log`、`client-final.log`、`client-skills2.log`、`bing/recheck.log`、`downstream-*.log`、`ratchet-final.log` 与 `SHA256SUMS`。重放原有本地验证可运行 `python3 build/phase1/expanded.py`，然后在 Core 目录执行 `./gradlew verifyProductionMixins -Ps0RuntimeDir=../../build/phase1/production-expanded -Ps0Dedicated=true --no-daemon`。

| 本地发布文件 | SHA-256 |
| --- | --- |
| `star_rail_express-5.1.0.jar` | `f84b329b36d4388bffcdfcfd2d5872f034a394e2514cf47fa10b8aed6cb47e00` |
| `habitrain_core-2.2.0.jar` | `7f864294986a890a641294ea44181e6b06382fc44242b874f308abc7d661cc37` |

本次本地回退快照在 `build/phase1/before/dist/`，校验清单在 `build/phase1/before/SHA256SUMS`。需要回退时移出新版本两包，成对恢复 `star_rail_express-5.0.0.jar` 与 `habitrain_core-2.1.2.jar`。发布前另行备份预生产和线上实际运行版本，按方案的 1.4 批次同步更新客户端和服务端。
