# Appletrain 5.0 第一步本地验收记录

2026-12-18 工作区实测。19 仓已纳入构建，生产 Mixin 声明从 **896 降到 856**。子仓独立管理，代码保留在本地工作树。当前状态为本地技术检查通过，待受影响仓复核、预生产联机验证和发布决定。

## 分工和发布依赖

下表按方案列出建议复核岗位。表中编号是工作项，尚未创建远程 PR 或获得人工签核。

| 编号 | 建议主责 / 复核 | 前置 | 本次改动和证据 |
| --- | --- | --- | --- |
| 0.0 | 架构 / L2 | 无 | 归档 13 个原有 JAR、SHA-256、各仓起始提交及工作区状态。初次扫描发现 53 项待处理问题。 |
| 0.1a | 牛仔与角色移植 / L3 | 0.0 | 统一风凉、牛仔、Bing、Cheese 依赖。牛仔按 3.5.2 发布到本地 Maven，17 项自测通过。Bing 采用源码和原包的 1.0.3。 |
| 0.1b | 私有仓 / L1 | 0.0 | Wofen、Projekt Red、Legion、Morpheus 升至 SRE 5.0，补齐 wrapper，校正映射和语音兼容。四仓合计 54 → 46，均参加联编和加载，逐角色玩法仍需联机复核。 |
| 0.2 | L1 与对应附属仓 / L2 | 0.1a | CCA 编译基线 6.1.3。SRE 保留三个别名并将 ModMenu 设为可选。七海保留真实依赖。风凉采用独立 ID 并兼容 12 角色、3 词条的旧出生配置。可选注入由插件判断是否启用。 |
| 0.3 | L3 经济与牛仔 / 命途 | 0.0 | 查询快照、带报价购买、衣柜扩展、休息区、伪装身份和语音复位改走公开接口。核验见下。 |
| 0.4 | 各仓主责 / L1、L2 | 0.3，私有仓另需 0.1b | 13 个仓的 AW 已按实际映射打包。清单中的 13 个静态初始化风险和额外发现的预览等问题已处理，SRE、Core、Lottery 接入无头初始化及 Mixin 包检查。 |

## 按仓对账

起始提交只用于定位，开始时已有未提交改动。生产声明按 `src/main` 统计，开发台预览另计。每仓的 `--phase 0 --mod <id>` 独立通过。

| 仓库 | 起始提交 | 改前 | 改后 | 第一步上限 |
| --- | --- | ---: | ---: | ---: |
| `star-rail-express` | `91248fc55c` | 276 | 269 | 269 |
| `habitrain-core` | `3d822851e0` | 244 | 236 | 236 |
| `habi-role-port` | `9c2bc145d1` | 32 | 32 | 32 |
| `habitrain-lottery` | `d8337c9e08` | 32 | 31 | 31 |
| `train-double-kghua` | `25bcb0c846` | 42 | 38 | 38 |
| `bing` | `7181ba9fc6` | 0 | 0 | 0 |
| `cheese-role-pack` | `6374eb4943` | 7 | 7 | 7 |
| `fengliang` | `004e395bd9` | 61 | 58 | 58 |
| `habitrain-skins` | `66a7fa17d3` | 21 | 21 | 21 |
| `legion` | `f910302356` | 6 | 6 | 6 |
| `morpheus` | `84ad332cab` | 11 | 8 | 8 |
| `paths-role` | `b371cefeb3` | 23 | 21 | 21 |
| `pifu-mod` | `b1910020d8` | 15 | 13 | 13 |
| `projektred` | `b878630da5` | 11 | 10 | 10 |
| `qihai` | `96882a9528` | 23 | 21 | 21 |
| `tulpa-addon` | `eb2b42c767` | 1 | 1 | 1 |
| `vanilla-override` | `99c0cabb94` | 27 | 26 | 26 |
| `wofen` | `2b5858ff93` | 26 | 22 | 22 |
| `xiaoyu` | `5eb2a9df51` | 38 | 36 | 36 |
| 合计 | | 896 | 856 | 856 |

净减 40 条包含 37 个纯原版访问器接口、L1 的 `MaxPlayerAccessor` 以及两个改为回调的客户端注入。风凉蘑菇描边在当前源码中仍有作用，已迁移渲染逻辑。保留自研类访问器和带其他行为的混合注入。门禁覆盖的原版纯访问器及跨仓桥接类 `setAccessible(true)` 均为 0。自研背包界面父级、非原版帽子模型及风凉旧 API 兼容等后续事项仍保留。

## 复测和证据

从工作区根目录执行。离线构建依赖已预热的缓存。Linux 和 macOS 的 pifu 校验需要 `pwsh`，本次使用临时 PowerShell 7，SimpleBedrockModel 与 mae 来自 pifu 现有本地编译依赖。Windows 入口 `.\build-all.ps1` 和 `.\sync.ps1` 已做语法检查，未在 Windows 上联编。

```bash
./build-all.sh --offline --max-workers=4 --console=plain
python3 scripts/verify-dist.py --strict-drift
python3 scripts/check-upgrade-hotspots.py --all --strict
python3 scripts/check_mixin_ratchet.py --workspace . --report-only
python3 scripts/check_mixin_ratchet.py --workspace . --phase 0 --all
python3 -m unittest discover -s scripts -p 'test_*.py'
(cd mods/star-rail-express && ./gradlew --status --no-daemon)
```

- `build/phase0/before/` 和 `build/phase0/after/` 保存本地检查输出。`full.log` 记录 19 次构建成功，`validateResources`、`verifySkinAssets` 及牛仔 17 项自测均执行。全量任务按依赖排序，含 Gradle 增量复用。发布后仅清理直接下游的对应 Loom 缓存，额外收紧了 Maven 组目录限制并用临时目录测试。未清理用户级缓存。四个私有仓部分文件沿用 CRLF，用 `git -c core.whitespace=cr-at-eol diff --check` 核查通过。
- `after/artifacts.txt` 逐包比对 `dist/` 与各自构建输出，19 份字节一致。35 份生产配置、856 条声明均有对应类，13 份 AW 均为 `v2 intermediary`。产物对账 0 跳过、0 警告。最后检查无残留 Java 或 Gradle 守护进程。
- Gradle 测试 XML 合计 3473 项，含小鱼正式验证器 66 项，3468 项通过、5 项 Core 既有环境依赖用例跳过。工作区 Python 测试 7 项通过。小鱼旧 PowerShell 脚本另有 287 项失败，使用本次产物对照旧源码和旧脚本的 289 项，无新增失败，见 `xiaoyu-pwsh-delta.log`。该旧脚本未纳入 Gradle。
- `knot-final.log` 与 `core-final.log` 记录未安装 ModMenu 的 Fabric 专服环境。19 份发布包加载成功，导出 12 个目标类，确认 4 个字段权限，Core 的 `verifyProductionMixins` 验证 37 个处理器。另按牛仔 README 在隔离世界联调 SRE、Core、Lottery、牛仔，102 项必测 GameTest 全过，见 `coins.log`。
- `probe-all4.log` 和 `probe-all5.log` 记录 19 模组开发客户端实测。1920×1080 下分别以 GUI 3、4 打开衣柜，后者在角色档案按 F6 开启低动效，衣柜屏幕效果设为 0。过滤 `yiyi_blade` 后显示一个动作按钮，点击收到服务端状态切换。查得 5 档箱子配额与每日任务。新存档的商店商品默认关闭，仅在测试存档启用 `crate_key`，旧报价返回 `price_changed` 且余额仍为 300，正确报价购买返回 `ok` 且余额变为 0。
- 上述客户端使用独立平坦世界、单人门槛和强制就绪，从 `trueStartGame` 进入开局，绕过地图重置。两次分别分配 Courier、Agent，开局和结束各触发一次，回到空闲并保存回放，退出无崩溃。单人局很快结束，未覆盖多人战斗、地图轮转或真实语音通话。环境存在旁白、音频设备、麦克风和部分外部认证请求错误。

本地临时验证工具与原始日志位于 `build/phase0/`，未纳入发布包或版本控制。当前工作区可在全量构建后从 `mods/star-rail-express` 重跑以下命令，生成新测试存档。清理工作区构建目录后需重新准备临时工具。

```bash
./gradlew runClient -PlifecycleClientTest -PallMods -I ../../build/phase0/probe-gui3/round.init.gradle --offline --no-daemon --max-workers=2
./gradlew runClient -PlifecycleClientTest -PallMods -I ../../build/phase0/probe/round.init.gradle --offline --no-daemon --max-workers=2
```

## 发布和回退边界

1. 本次只构建本地 Maven 与 `dist/`。发布前需按实际服务器和客户端清单留存完整旧包、配置与校验值，并复核多人场景。SRE 与风凉必须同批更新和回退，保留旧配置。命途、Lottery、牛仔和 pifu 等调用新接口的包必须配套，避免同版本不同内容的上游混用。
2. `dist-baseline-phase0/SHA256SUMS` 已验证 13 个原文件，含原来参与构建的 12 个模组和已有的 Bing。这个本地快照不能证明线上版本，也无法提供牛仔、Cheese 和四个私有仓的旧包。若只复原本机原目录，先隔离这六个新增包，再按校验清单恢复其余文件。线上回退以实际部署前的整组快照为准。
3. 尚未推送、部署或进入第二步。预生产和发布后分别核查分角、结算、旧配置迁移与客户端兼容，连续两局正常再归档。
