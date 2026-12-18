# Appletrain 第三步本地验收记录

第三步覆盖 PR-2.1 至 PR-2.4。19 仓生产 Mixin 从 639 减至 476，减少 163 个，全部满足 Phase 2 分仓预算。计数按生产清单中的类统计，同一目标的多个处理方法可能共用适配器。预生产放行仍待多人复测与复核。

| 工作项 | 模组 | 改前 | 改后 | 上限 | 改动 |
| --- | --- | ---: | ---: | ---: | --- |
| 上游 | star-rail-express | 185 | 186 | 190 | 补齐原生经济、战绩、称号、角色和渲染入口，增加护甲层适配 |
| 上游 | habitrain-core | 103 | 63 | 64 | 改用原生策略，合并相同原版目标，开放限流接口 |
| 2.1 | habitrain-lottery | 31 | 5 | 5 | 发布 1.3.0 API，Common 清单为空，保留五个原版客户端适配器 |
| 2.2 | habitrain-skins | 21 | 1 | 1 | 仅保留 ClawCameraMixin，隔离工作台预览 |
| 2.2 | pifu-mod | 13 | 0 | 1 | 两个皮肤包均注册到 CustomSkinRenderPipeline |
| 2.3 | habi-role-port | 32 | 1 | 1 | 12 个角色通过 Core 注册，撤销独立 CCA，仅保留 AnglerFishingMixin |
| 2.4 | train-double-kghua | 38 | 4 | 6 | 决斗和举枪改用事件，保留四个原版适配器 |

## 构建与回归证据

在工作区根目录执行以下命令。Linux 环境的 Pifu 检查需要 PATH 中有 pwsh。本轮使用本地已有的 PowerShell、CI 模式及离线缓存。

~~~sh
./build-all.sh --offline --max-workers=4
python3 scripts/verify-dist.py --strict-drift
python3 scripts/check_mixin_ratchet.py --workspace . --phase 2 --all
python3 scripts/check-upgrade-hotspots.py --all --strict
~~~

- 19 仓全量构建通过。随后单独重建并发布 SRE 到本地 Maven，修复结束消息漏发。最终 19 个成品零漂移，预算和升级热点硬性检查通过。仍有后续阶段的热点提示。普通开发模式中 Loom 对 Core 源码附件报告部分映射失败，二进制编译和成品检查通过。
- 成品通过 Knot 转换 115 个服务端目标，Core 的 verifyProductionMixins 核对 57 个原生入口和 11 个处理方法。该检查不含多人服务器对局。
- SRE 292 项通过，Core 主测试 2141 项中 5 项跳过，涉及场景语料基准和视频导出，另有 46 项专项通过。Lottery 691 项、移植仓 17 项、皮肤仓联合构建 122 项、牛仔 17 个 SelfTest 通过。Pifu 成品 133 项、奖池 76 项、几何和资源 19 项通过，634 款皮肤通过资源审计。
- 本机日志位于 build/phase2/，包括 all2.log、sfinal.log、drift.log、ratchet.log、hotspots.log、expanded-final.log、verify-final.log、client10.log 与 record.log。临时测试代码和日志仅供本机复核。SHA256SUMS 记录最终成品，before/ 保存本轮改动前的源码、19 个本地 JAR 和校验值。

## 客户端验证边界

- 在 1920×1080、GUI 4 的独立单人平坦测试存档加载 19 个开发模组，执行投票、开局、角色切换、结算和战绩落盘。向服务端商店逐笔提交 13 类受控变动，对比实际余额、账本和分类合计。零初始余额样本中收入 50、支出 3、结余 47，保存 13 笔明细与一份 ECON_SUMMARY。受控变动独立于实际任务完成次数和购买次数。
- 衣柜加载三个提供者共 660 项，测试切换 12 个代表条目，涵盖背饰、头饰、USP、法棍、MCS 刀、星杖及牛仔动作。搜索 t_knife 同时命中 ct_knife 时，测试按完整 ID 选中对应条目。检查动作确认、左轮手臂与袖层旋转一致、决斗客户端倒计时和清理。
- 黑警验证消音器开关对声音、枪口和弹道的判定。德古拉只在月决斗参与者状态下免手铐，单人测试显式设置了决斗状态。局末同步的快照可以存在且载荷为空，客户端应直接返回无决斗状态。
- 复现结算世界玩家列表为空而该维度仍有在线连接的情况，SRE 改按服务器在线名单和维度发送结束通知。修复后客户端收到一次 ROUND_ENDED，完成退出。

## 预生产复测与回退

经济负责人复核真实完整对局的任务、退卡、每日进度及战绩。皮肤负责人检查双包局内换装、第一和第三人称开火、贴图与枪口效果。角色负责人复核实际双人决斗、消音射击、月决斗手铐及换角清理。命途 PigEvents 中仍以 ComponentKey 反射清理血仆槽位，需联测复活路径。测试环境缺少麦克风、旁白及可听输出。完成多人连续两局和交叉复核后再记录放行结论。

SRE 5.1.0 与 Core 2.2.0 沿用原坐标，部署需核对本批制品。过渡期 SRE 和 Lottery 的 :legacy-api 提供旧公开签名，仅用于编译。运行时使用完整主包。Lottery 1.3.0、habitrain-skins、pifu-mod 联动升级与回退，牛仔同步匹配其声明的 Lottery 最低版本。若恢复旧环境，按上线前备份整组恢复上游、附属包与客户端清单，包含 Lottery 1.2.1。使用本轮本地快照时先校验哈希，不把本地快照视为线上备份。
