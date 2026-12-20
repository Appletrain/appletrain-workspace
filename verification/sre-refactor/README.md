# 独立扩展验证

这些项目只供隔离验证。真实清单、部署目录和两个预设不应包含任何试验模组。公共契约为 Minecraft 1.21.1、Java 21、Loom 1.17.13、Fabric API 0.116.13、Loader 0.18.2 及 Core Role API 3.0。试验约定和包的责任范围见 [PILOT](../../docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/PILOT.md)。

## 准备上游

用已配套的只读实验输入。工作区应包含两个独立、干净的实验检出、已有 wrapper、workspace.manifest.json、shared-libs 和 dist。冻结目录应包含 tools/freeze.py 生成的 upstream.json、jars 下五份副本和 maven 下两个已发布坐标及元数据。运行包是以下两个坐标的主包。编译仅选择三个分类器。

| 坐标 | 分类器 |
| --- | --- |
| org.agmas:star_rail_express:5.1.0 | api、role-api |
| com.habitrain.core:habitrain_core:2.2.0 | api |

角色包自己的目录可独立提供给构建器。它应当包含 build.gradle、settings.gradle、可选的 gradle.properties 和 src。生产检查套件使用共享的 `../../verification/role-v3/production-boundary.gradle`。对三个上游分类器只声明非传递 modCompileOnly，主包仅作非传递 modRuntimeOnly。Wathe 的编译路径是 `../../shared-libs/wathe-1.3.2.jar`，需要组件基础接口时可用 `org.ladysnake.cardinal-components-api:cardinal-components-base:6.1.3`。仓库优先 mavenLocal，使用 Mojang mappings 及本地已准备的 Gradle 缓存。包内的 Fabric 元数据应标明 custom.appletrain:verification 为 true。

本轮技术输入是 [FR07-896a634b3a64](../../docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/evidence/upstream-fr07.json)。早期冻结的问题见[断线和重连](../../docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/evidence/GAP-B03.md)和[跨重启回放](../../docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/evidence/GAP-H04.md)。封存由集成方在新目录执行一次。角色作者直接校验，不重建上游。以下命令中工作目录位于工作区根。

```bash
P=build/sre-20261220
python3 -B verification/sre-refactor/capture.py "$P/frozen07" --maven "$P/maven-full7" --workspace "$P/full7"
```

## 公开资源格式

同一角色的服务端和客户端资源使用相同的命名空间和短路径。两个不同角色可以使用相同短路径，命名空间必须能区分它们。路径直接决定角色 ID，两个文件的顶层都是 JSON 对象。资源根为 `src/main/resources/`。在发布包内核实路径和小写文件名。以下列出常用字段。

* `data/<ns>/sre_roles/<path>.json` 必填 `faction`。允许 `starrailexpress:` 加 `civilian`、`vigilante`、`killer` 或 `loose_end`。可选 `spawn` 的 `weight`、`min_players`、`max_count` 默认分别为 100、4、1，`incompatible_roles` 默认空数组。
* 可选 `skills` 是数组，每条要有 `slot` 和完整的 `handler` ID，引用已注册处理器，不能重复。`slot` 允许 `primary_g`、`secondary_shift_g`、`passive_tick`、`on_kill`、`on_death`、`on_task_complete`。`cooldown_ticks`、`initial_charges`、`show_on_hud` 默认 0、-1、true。`state_slot` 仅引用 L1 的 SparseRoleSlotKey。Core 的独立状态声明不应填入该字段。`win_predicate` 可省，指定时引用已注册的完整谓词 ID。
* `components` 按完整组件 ID 索引。`starrailexpress:shop_catalog` 的 `entries` 是数组，默认空。每条必填已注册的物品 ID `item` 和非负整数 `cost`。新报价使用在本角色中唯一的 `offer_id`，可选正整数 `max_purchases`，默认 2147483647。若指定 `initial_coins`，值为非负整数。
* `assets/<ns>/sre_roles/<path>.json` 允许空对象。可选 `theme.primary_color` 采用 `#RRGGBB`。`localization` 的 `name_key`、`intro_key`、`announcement_key` 默认分别为 `role.<ns>.<path>.name`、`role.<ns>.<path>.intro`、`announcement.sre.role.<ns>.<path>`。在 `assets/<ns>/lang/zh_cn.json` 及 `en_us.json` 配套提供翻译。客户端校验中文键，未知样式字段会被拒绝。可选 `hud_widget` 仅用于已注册的 L1 小部件。

显式 `offer_id` 必须匹配该角色已注册的商店条目。即使只售出一件原版物品，也要在行为侧登记带相同 ID 和物品的购买回调。仅在资源文件里填 ID 会报 `unknown callback`，缺失、重复、物品冲突都会阻止这一版目录生效。报价顺序不参与显式 ID 匹配。请勿用删掉 ID 的方式规避绑定验证。

用专服注册报告检查缺失的处理器、组件与物品。再在客户端核实翻译和样式，两边各自报告问题。此格式说明按 RoleFileDefinition、RoleComponents、RoleShops、OfferBindings、RoleAssets、RoleClientAssets 的解码与校验规则整理。

## 一次构建

在根目录执行。按工作区的缓存环境设置 GRADLE_USER_HOME。每次选择一个不存在的输出目录。脚本复制上游仓库自带的 wrapper，在输出目录建立只包含两个上游和本次扩展的临时清单。不会构建或发布上游，也不会启动客户端。Windows 由脚本选用 gradlew.bat。

```bash
P=build/sre-20261220
export GRADLE_USER_HOME="$PWD/$P/gradle"
python3 -B verification/sre-refactor/probe.py a "$P/f-replica07" --workspace "$P/full7" --freeze "$P/frozen07"
python3 -B verification/sre-refactor/probe.py b "$P/g-replica07" --workspace "$P/full7" --freeze "$P/frozen07"
```

默认源码分别为 verification/probe-a 和 verification/probe-b。只执行本人负责的一条。使用 `--source` 指定独立源码。离线构建失败时保留依赖诊断。不要向上游添加字段、注入实现包或改变冻结输入。每次构建前后均执行 V5，核对 Maven、五份副本和 dist 主包。运行目录中的 `verification/probe-*/build/reports/probe-paths.json` 与 `compile-isolation.json` 分别包含实际解析文件摘要和可见类。再查 roleV3BoundaryTest XML、入口、资源对及最终重映射 JAR。独立审计可在已完成 20 项构建的隔离环境另跑 `scripts/role_boundaries.py --root <workspace> --frozen <freeze>/jars --probe <jar> --report <path>`。

## 公共验收约定

使用 sre:role_bootstrap 和 sre:role_client_bootstrap。不要使用实现类、SPI、私有访问、Mixin、类覆盖或在引擎写入特判。服务端在 RoleBootstrap.Context 取 RoleBindings 并绑定 RoleDefinition。用同一个命名空间的 data 与 assets 双侧资源。动作、状态和商店使用命名空间限定，两个试验角色短路径均为 watch，目标动作短路径为 mark，状态短路径为 progress，独立报价短名为 refresh。对临时的纯服务端对象可以声明 SyncPolicy.NONE。其余同步策略需要编解码器。普通受击指未取消、成功且非致命的普通伤害，直接淘汰只解除关系。按服务器 tick 及同局身份判定。每局对换角色、死亡、离开和过期分别处理。

独立的 QA 模组只在隔离验证进程使用。它读取运行结果或作为测试夹具创建参赛者，不参与角色包编译，也不允许加入发布清单。客户端必须使用测试服务器中的客户端副本。禁止从工作站启动客户端。

专服和两个客户端各自写入有序检查点。观察员单装 24 步，包括目标先跨世界、本人先跨世界和回到主世界。另用 `f_return` 验证目标在本人断线时换世界且本人于标记过期前恢复连接。援护者单装先双端确认 `g_initial`，再发 `g_cast`，共 17 步。两包混装先确认 `clean`，再发 `mixed_cast`，共 25 步。同一轮中未收到另一端初始确认前不得发起绑定。离线前须等服务端收齐双方确认并写入对应的 `armed-` 标记。核对断线受害者、次数、主线程与重连后的状态。移除任一必需检查点后即使重算本地摘要，导出器也应拒绝。

观察员通过 `Context.hud` 注册的键要与角色资源的 `hud_widget` 一致。QA 在真实 `GuiGraphics.drawString` 返回时检查进度、翻译及递减的秒数。双端轮流担任观察员。验收含观察员的当批结果时，向 `launcher/evidence.py` 传入 `--require-hud`，拒绝缺行、重复、错端、计时不递减及只提供援护者的报告。该开关不用于回顾早期未装绘制探针的记录。

测试服务器使用 `launcher/client.py` 的 `round` 模式时，`PRESET` 只允许 `CLASSIC` 或 `PRODUCTION_V5`。验收同时检查六次开局的实际预设、覆盖提供者、五次进出、六个不同回放和十三类账目。恢复试验的 `launcher/evidence.py` 必须从外部传入 `--seed` 和 `--backup-sha256`，在同一台主机对照封存的原件复核。只保留去标识的汇总供评审。

G02 合并记录在服内核对。对含最新援护者单装夹具的完整批次，导出时增加 `--require-offline`，同时用 `--require-hud` 检查观察员。前者核对双方确认放行、离线 5 tick 后的死亡数、重进时刻和清场。独立对照启动计划时，给 `launcher/verify_inputs.py` 另传 `--g02` 并依次列出 CLASSIC 下 AB、BA、BZ 与 PRODUCTION_V5 下 AB、BA、BZ 的实际标签。AB 与 BA 安装文件相同，需核对三端的发现顺序及服务端的提交顺序。详见 [G02 实测](../../docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220/evidence/G.md)。

## timegap 装卸和边界复测

[迁移试验](migration/trial.py)使用两个独立的专服预设。每个预设冷启动 20 项并移除唯一的 timegap 开发包重启对照。加 `--check-boundaries` 则仅测试装入组的跨局历史和拒单副作用。原始组合会保留两个失败的 XML 并非零退出。以下从仓库根运行，需已准备好的独立工作区、测试缓存、Java 21、Python 3.10+ 和 Git。每次改用新的输出目录。

```bash
P=build/sre-20261220
V=verification/sre-refactor/migration
python3 -B -m unittest discover -s "$V"
python3 -B "$V/prepare_proposal.py" --workspace "$P/full7" --out "$P/migration/proposal-repeat"
(
  export GRADLE_USER_HOME="$PWD/$P/gradle"
  export GRADLE_OPTS="-Dmaven.repo.local=$PWD/$P/maven-full7"
  cd "$P/migration/proposal-repeat/mods/timegap"
  ./gradlew build --no-daemon --offline --max-workers=2 -PappletrainDistDir=../../dist
)
export GRADLE_USER_HOME="$PWD/$P/perf/gradle"
export GRADLE_OPTS="-Dmaven.repo.local=$PWD/$P/perf/maven"
J="$P/migration/proposal-repeat/mods/timegap/build/devlibs/TimeGap-1.0.0-dev.jar"
python3 -B "$V/trial.py" --workspace "$P/full7" --manifest "$P/full7/build/verification/SHA256SUMS" --out "$P/migration/repeat-normal" --experimental-timegap-dev "$J"
python3 -B "$V/trial.py" --workspace "$P/full7" --manifest "$P/full7/build/verification/SHA256SUMS" --out "$P/migration/repeat-edges" --experimental-timegap-dev "$J" --check-boundaries
```

去掉 `--experimental-timegap-dev` 及其参数后可以测原冻结输入。旧组使用 `--workspace "$P/base" --manifest "$P/old20"`。补丁准备器在独立的 `build/` 子目录检查补丁、恢复四文件行尾并核对字节。运行时替换只用于试验，保留替换前后摘要和 `experimental` 标记。不可将试验件复制到工作区交付目录。

### 致死回溯和离线购买

[补充专服用例](migration/reactions/java/TimegapReactionTest.java)从实际淘汰和商店入口触发回溯及购买。每种输入分别启动 CLASSIC 和 PRODUCTION_V5。检查历史缓冲第 99～101 次取样、同维度成功与跨维度拒绝、主动与被动共用冷却、伤害来源消失、缓刑期限、连续开局和沙漏拒单。已有会话的重复启动直接调用投影处理器。第一个独立补丁仅处理历史和拒单，第二个补丁再移除会提前吞掉来源的旧监听。第二个补丁以当前 L1 在同一入口传递可空伤害来源为前提。

沿用上一段创建的第一个开发包 `$J`。第二份试验在独立目录复用原补丁，再验证[补充补丁](migration/timegap-keep-source.patch)和处理器的完整摘要。每次重跑使用新目录。命令在工作区根执行。

```bash
python3 -B "$V/prepare_rewind.py" --workspace "$P/full7" --out "$P/migration/rewind-repeat"
(
  export GRADLE_USER_HOME="$PWD/$P/gradle"
  export GRADLE_OPTS="-Dmaven.repo.local=$PWD/$P/maven-full7"
  cd "$P/migration/rewind-repeat/mods/timegap"
  ./gradlew build --no-daemon --offline --max-workers=2 -PappletrainDistDir=../../dist
)
J2="$P/migration/rewind-repeat/mods/timegap/build/devlibs/TimeGap-1.0.0-dev.jar"
python3 -B "$V/reactions.py" --workspace "$P/full7" --manifest "$P/full7/build/verification/SHA256SUMS" --out "$P/migration/reaction-repeat" --experimental-timegap-dev "$J" --experimental-timegap-dev "$J2"
python3 -B "$V/reactions.py" --workspace "$P/base" --manifest "$P/old20" --out "$P/migration/reaction-old-repeat" --experimental-timegap-dev "$J2"
```

原输入总是先测，随后按参数顺序跑 `trial-1`、`trial-2`。任何一组断言不通过时总退出码为 1。逐组核对 `inputs.json`、`results.json`、`checks.txt` 和 `reports/perf.xml`，以完整记录中的 `passed` 与 `failed` 区分各组。若原输入能复现问题，整个命令会返回非零。缺结果文件、普通崩溃、XML 跳过和观测不全都不能作为缺陷已复现的依据。将上文两条 `trial.py` 命令的参数改为第二份包并另选输出目录，可再验证常规装撤与跨局边界。
