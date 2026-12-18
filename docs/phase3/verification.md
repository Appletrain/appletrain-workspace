# 第四步本地验收记录

本批在第三步工作树上推进。19 仓生产 Mixin 声明由 476 经 430、321 降至 218，低于总量上限 232。严格检查从 235 条违规降到 0，所有仓库都在各自上限内。PR-3.1 至 PR-3.5 已完成本地迁移，PR-3.6 仍需上线后的观察结果。

| 工作项 | 改动和剩余内容 |
| --- | --- |
| PR-3.1 | 命途 21 → 0，奶酪 7 → 1，Bing 0，Tulpa 1 → 0。四仓严格检查通过。命途六个角色改用安全槽位和原生回调，奶酪仅保留 Ratatouille 可选兼容。 |
| PR-3.2 | 风凉 58 → 4。餐盘、食物、武器、任务、失忆、梦境及渲染改接回调。枪械按服务端校验后的事件录制。Better Dream 复用原生放船流程，移除失败时清场的兜底。 |
| PR-3.3 | 七海 21 → 1，仅留假人存档。小羽 36 → 0，改用公共任务、死亡、附身、阵营、语音、头像和模型回调。 |
| PR-3.4 | 军团 6 → 0，严格检查通过。莫菲斯 8 → 0，梦境选人改用公共头像网格，物品冷却使用 SRE 商店覆盖层和原版冷却字段。沃芬 22 → 0，太刀渲染依赖抽奖的皮肤 API。Projekt Red 10 → 1，仅留可选语音兼容。 |
| PR-3.5 | 原版覆盖 26 → 0。移除临时 AW 和 6 个独立对局 CCA，两个替换角色使用稀疏槽位。临时绑定、武器、狂暴、商店与角色规则接入上游。移植仓负责定身及按来源清理，起义军通知和反杀默认 1 tick，复活 60 tick。 |
| PR-3.6 | L3、L4 构建脚本已无 SRE :dev 编译引用。部分签名仍需要 :legacy-api。保留过渡桩、缓存刷新和原有 CI。 |

## 分仓门槛

按生产清单统计类，严格检查还校验目标和注入方式。SRE、Core 对相同原版目标合并了部分适配类，保留相应处理方法。减少的声明数不能直接换算成删除的方法数或 Tick 性能收益。

| 仓库 | 生产声明 | 上限 | 严格检查违规数 |
| --- | ---: | ---: | ---: |
| star-rail-express | 160 | 165 | 0 |
| habitrain-core | 42 | 42 | 0 |
| habi-role-port | 1 | 1 | 0 |
| habitrain-lottery | 4 | 4 | 0 |
| train-double-kghua | 3 | 4 | 0 |
| bing | 0 | 0 | 0 |
| cheese-role-pack | 1 | 1 | 0 |
| fengliang | 4 | 4 | 0 |
| habitrain-skins | 1 | 1 | 0 |
| legion | 0 | 0 | 0 |
| morpheus | 0 | 0 | 0 |
| paths-role | 0 | 0 | 0 |
| pifu-mod | 0 | 0 | 0 |
| projektred | 1 | 1 | 0 |
| qihai | 1 | 1 | 0 |
| tulpa-addon | 0 | 0 | 0 |
| vanilla-override | 0 | 0 | 0 |
| wofen | 0 | 3 | 0 |
| xiaoyu | 0 | 3 | 0 |

## 保留适配点与复测责任

各仓维护者负责下表对应功能。具体类名以该仓 fabric.mod.json 指向的生产清单为准。

| 责任仓 | 适配点与回归用例 |
| --- | --- |
| star-rail-express | 原版实体、物品、输入、声音、光照、渲染及外部兼容。复测武器、背包、热栏、手臂贴图、黑暗光照、Wathe 和可选模组加载。 |
| habitrain-core | 原版玩家、容器、回放、相机、输入、音频及资源加载。复测休息区状态、临时绑定、无人机、回放进出与加载时取消连接。 |
| habitrain-lottery | 登录日历方块、独立皮肤、手持绘制和模型查找。复测区块更新、换装及重载资源。 |
| train-double-kghua | 监守者尖啸渲染、相机及月饼投掷。复测视角切换、效果清理和投掷命中。 |
| habi-role-port / habitrain-skins | 各保留钓鱼与爪类相机适配，分别核验收杆及视角恢复。 |
| fengliang | 风弹中心击退、物品冷却、表演者交互、可选 ReplayVoiceChat。核验命中范围、重复使用、伪装及语音可见性。 |
| qihai / cheese-role-pack / projektred | 分别核验训练假人不写入玩家存档、Ratatouille 无人机和可选语音距离兼容。 |

## 本地验证

使用仓库 Gradle wrapper 和 --no-daemon，按依赖顺序构建并发布上游至本地 Maven。SRE 的编译用 API 包单独编译且去除调试表，大小 147518 字节，原 150 KiB 上限不变。运行主包保留调试信息。

~~~sh
./build-all.sh --offline --max-workers=4
python3 scripts/test_phase0.py
python3 scripts/verify-dist.py --strict-drift
python3 scripts/check-upgrade-hotspots.py --all --strict
python3 scripts/check_mixin_ratchet.py --workspace . --phase 2 --all
python3 scripts/check_mixin_ratchet.py --workspace . --strict --mod paths-role --mod cheese-role-pack --mod bing --mod tulpa-addon --mod legion --mod morpheus
python3 scripts/check_mixin_ratchet.py --workspace . --strict
~~~

19 仓全量构建通过。19 份成品与清单一一匹配，零跳过、零漂移。逐包读取 fabric.mod.json 指向的生产清单，合计 218 项，与源码扫描相符。三项严格检查、第二阶段预算和 7 项脚本测试均通过。热点检查统计 @Redirect 和 ordinal= 均为 0。Gradle XML 测试报告共 3497 项，3492 通过，0 失败，5 项场景基准和视频导出相关测试跳过。构建和客户端退出后未检出 Java 进程。

生产服务端 Knot 从最终迁移清单解析出 56 个可用目标，全部转换成功。Core 的 verifyProductionMixins 在转换后检查通过 57 个原生调用点和 19 个处理方法。热点检查的迁移提示单独保留。

本机以 19 个开发模组启动隔离客户端，1920×1080。GUI 3 和 GUI 4 分别通过新界面工厂打开车票背包，每档检查 5 页、共 40 个模拟头像的边界、可用性和点选结果。F6 低动效与 660 个衣柜条目中的代表项通过检查。测试进程将单人对局的最低人数调到 1，第二个客户端提供本机回环房间。6 局单人投票、开局、角色分配和结算，5 次加入本机联机后返回单人世界，合计切换 10 次。6 份不同的 3D 回放均达到 READY，每局各触发 1 次结算、进入回放和退出回放通知。临时平坦存档的短局只用于验证流程。麦克风、旁白组件和音频源出现本机环境报错，未验证语音质量。

探针检查了生产预设已装载、260 个角色注册、命途六个角色的槽位、猪槽位创建与清理、异步写入保护、紫苑负余额、灵梦四项免疫、黑警消音、月决斗手铐以及 13 类受控账本变更。账本期末值 47 与商店一致。注册数量不能代表逐个验证过技能。

本地证据在 build/phase3/follow/，包括 all-final.log、client3.log、final-server.log、final-prod.log、cycles1.log、final-*.log 和 SHA256SUMS。临时探针与备份仅供本机复核。

## 放行与回退

SRE 默认 PRODUCTION_V5，切换 CLASSIC 需要重启。vanilla-override 仍提供职业目录、物品、部分状态和客户端界面，生产预设依赖该包。上线前需在预生产验证两档配置、双人技能交互、表演者枪刀与坐姿、Better Dream 放船、处决者掉枪、倒地定身叠加、其他职业技能及多人语音回放。40 人满房压力和 Tick 观测仍需真实负载。按方案先预生产再正式服，连续两局正常后记录结果，3.1 至 3.5 全部上线观察 1 至 2 天无回归后再清理过渡桩、自动缓存刷新并启用强制 CI。

SRE、Core、移植仓和角色仓沿用同版本坐标，按成品哈希核对。预生产和正式环境应在局末整组切换，包含客户端与原版覆盖仓。异常时使用上线前同一批备份整体回退，禁止混用旧补丁和新上游。未推送或部署。
