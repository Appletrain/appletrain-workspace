# E 扩展点、角色视图和上游封存

本轮技术冻结为 **FR07-896a634b3a64**，编号取 [冻结文件](upstream-fr07.json) 的 SHA-256 前 12 位。仅用于隔离试验。主工作树和团队子仓均未创建发布提交。早期组合的中止原因见 [GAP-E01](GAP-E01.md)、[GAP-B03](GAP-B03.md) 和 [GAP-H04](GAP-H04.md)。

## FR07 上游

在 `full7` 清洁副本按拓扑构建，使用独立 `maven-full7`。L1 共 4,971 份输入，Core 共 1,727 份，逐项核对根工作区与隔离副本。L1 359 项、Core 2,238 项均通过，无跳过。Core 场景使用[真实采集语料](review-scene.md)。[FR07](upstream-fr07.json) 的 SHA-256 为 `896a634b3a647cecaeecdaa9df8d55761d2afc9f2b87e26d55f379ca16430d21`。与 [FR06](upstream-fr06.json) 相比，两个主包有变，L1 的 api、role-api 和 Core 的 api 均无字节变化。两位独立作者另核了全部只读输入及运行包。

连续两次执行以下命令。对三个新目录分别用 FR06 L1、FR05 Core、FR01 L1 role-api 替换原件。验证器准确报告各自的 `sre.jar`、`core.jar` 和 `sre-role-api.jar`，最后再次核对原件通过。边界反例另外识别三处实现类依赖和三项待人工判断的提示。

```bash
P=build/sre-20261220
D=docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220
python3 -B "$D/tools/freeze.py" verify "$P/frozen07/upstream.json" --artifacts "$P/frozen07/jars" --workspace "$P/full7"
```

## FR07 测试服务器复验

八次运行在测试服独立专服及客户端副本完成，均用 CLASSIC。先在本地由预期包和运行输入生成 [14 组输入摘要](inputs-fr07-e.json)，再在服内核对每一端的实际包、共享库、配置、Java 与夹具。验证脚本从原始记录重建结果，检查进程、标记、摘要以及适用的 XML 和双方检查点。服内留存 `fr07-clients-e.json`，SHA-256 为 `dabeacac0fecc1876c41c2eefcacfa5dfac74748e35e03bac741f57709154427`。计划文件的 SHA-256 为 `9f7af4a787a9aff115004239cb1e6a11af087e4e6523f06d5c416d5e415d2b02`。以 [verify_inputs.py](../../../../verification/sre-refactor/launcher/verify_inputs.py) 比对，8 次运行、14 种输入完全匹配。原始玩家数据和服内结果文件不外传。

| 项目 | 运行 | 结论 |
| --- | --- | --- |
| E01 | `e7a-a04`、`e7a-base` | 直接安装旧 A04 二进制，摘要 `e6b94ec4f3bb1f13c49417723c253bbc95207796b25a7036908d4bff2bfafd1a`，注册 194 项，移除后 193 项。另从原样源码用三份公开编译包重建，3 项边界用例通过。 |
| E02、E03 | `e7a-views` | 两条独立连接各核验 9 个视图检查点。换队、授权、过期、重连和不同观察者可见性按连接断言。静态反例和内置内容另见 [G03](G03.md) 及 [三套 GameTest](verification-fr07.json)。 |
| B03、E03 | `e7a-world`、`e7a-vote` | 测试服客户端单装 L1 检查座位与世界退出，再以 L1 加 Core 走两个世界的投票、开局与清理。 |
| D03 | `e7a-shop`、`e7a-legacy`、`e7a-reverse` | 双连接商店与双向旧版本组合通过。旧请求与旧按钮的可接受范围见 [D](D.md)。 |

## FR06 历史预检

FR06 在 Core 生命周期检查中复现先归还后清包，已停止晋级。[两序回归](review-B03.md) 在开发副本各通过 137 项后重新封存。下文 FR06 及更早的验证只记录定位经过。

独立实验检出 `full6` 的 L1 与 Core 按顺序构建并发布到隔离仓库 `maven-full6`。用 `capture.py` 核对实际模块、Maven 和运行包，归档五件套、两份 POM、两份 Gradle 元数据和冻结摘要至只读目录 `frozen06`。对照 [FR05](upstream-fr05.json)，仅 Core 主包摘要改变，L1 主包及三个分类器逐字节一致。实验提交只为校验副本内的受管输入。可复核的源码映射须与原仓工作树差异一起使用。

连续两次核对通过。将三个独立负例副本分别换成 FR04 的 L1 主包、FR05 的 Core 主包、FR01 的角色接口包，三次都准确拒绝被换过的文件。之后再核验原件通过。负例均使用同一坐标。旧包不能只按版本字符串判断。

```bash
P=build/sre-20261220
D=docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220
python3 -B "$D/tools/freeze.py" verify "$P/frozen06/upstream.json" --artifacts "$P/frozen06/jars" --workspace "$P/full6"
```

FR05 的测试服专服与客户端预检共八次，旧 A04 包加载 194 项，撤下恢复 193 项。两端视图、商店、旧客户端、新客户端、世界切换、投票均完成。另一次旧世界恢复发现展板时钟缺口，不能用早期通过结果签认新组合。

## FR03 复验

| 检查 | 结果 |
|---|---|
| E01 | 旧 A04 包在测试服 `e03-a04` 中为 ACTIVE，194 项。撤下后 `e03-base` 恢复 193 项。两次均无无效角色或链接错误。另以旧样例源码在 `fr03-a` 全新目录重编，三项生产边界通过，成品 SHA-256 为 `2beab603c462907b6f1c27701d287fa393172f58aa1167b3b0c4eebf32e911ee` |
| E02 | [公开声明和 ABI 核对](review-ABI.md) 及 [人工复核](review-G03.md)。未引入观察员或援护者的上游业务分支 |
| E03 | `e03-views` 两连接各核验 9 个视图检查点。`e03-world` 单装、`e03-vote` 桥接客户端均为 PASS。商店 `e03-shop`、旧客户端 `e03-legacy`、旧服 `e03-reverse` 均通过，后两者只在指定端加载旧运行包 |
| E04 | 先后对照两个干净实验仓和 5 份文件，两个运行主包与实验 dist 一致。仅在独立负例副本中分别换入 FR01 同版本 Core 主包、SRE role-api，均非零退出并指明替换文件。返回原目录核验通过 |

运行和配置按 [客户端证据](clients-ef.json) 中的输入摘要查表。测试服使用 Java 21.0.13.1。两次旧协议检查的旧端为基线 L1 `83dc41f2` 和 Core `c7412512`，新端为 `780eb294`、`1b07eb56`。仅 SRE 单装省略 Core。下列命令在工作区根运行。

```bash
P=build/sre-20261220
D=docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220
python3 -B "$D/tools/freeze.py" verify "$P/frozen03/upstream.json" --artifacts "$P/frozen03/jars" --workspace "$P/full3"
python3 -B verification/sre-refactor/probe.py a "$P/a04-repeat" --source verification/sre-refactor/a04 --freeze "$P/frozen03" --workspace "$P/full3"
```

以下保留首轮实验 `FR01-28c44239c4b3` 的 [原始冻结文件](upstream-fr01.json) 和 [验证结果](verification-fr01.json)。该轮随后触发公开声明与重连缺口，不能用作挑战或候选的有效冻结。

## E01 对照

原编译的 A04 观察员主包 `e6b94ec4f3bb1f13c49417723c253bbc95207796b25a7036908d4bff2bfafd1a` 在新 L1 与新 Core 专服中载入，194 个角色，观察员 ACTIVE。移除后 193 个。两次无 INVALID、缺方法、缺字段或重复角色。两侧额外依赖与配置按摘要核对。这个结论限于代表性插件。

A04 原始源码另存 `verification/sre-refactor/a04`。用新 Maven 冻结副本重编译，编译路径只选三份上游公共分类包，角色边界 3 项通过，重映射样例摘要 `3c92064df47ba6384a444457f408c6caa7823a2f796a4895566ebd3278b6c410`。编译、测试、加载阶段分别留证。旧样例的匿名同物品报价仅作兼容输入，新样例提供显式报价键。

技能使用 RoleSkill 和数据定义的冷却，角色状态须选择同步策略。没有编解码器的临时历史集合用 NONE，仅保留在服务端。SERVER_ONLY 同样要求声明编解码器。玩家自己的显示视图用 OWNER 和编解码器。受击选择成功、未取消的非致命普通伤害，直接淘汰独立解除关系。范围见 [受击时点复核](review-E01.md)。没有为试验角色添加上游分支。

## E02 绑定迁出

布谷鸟的胜利提交经过候选，座位渲染改为内置内容在客户端装配时注册，RoleSeats 仅调用绑定。A05 否决错误保留作失败样本。测试服务器客户端以相同 e1qa-world.jar 先后对基线及迁移版演练，seat-before、seat-after 两份 world-cycle.txt 均返回 PASS。再对冻结版执行 e04-world。依赖登记、精确反例和复查入口见 [G03](G03.md)。

## E03 可见性真值表

CLASSIC，测试服客户端副本和回环专服。两客户端的数字是解码后可见角色数。1 表示只有本人。每步在下一次状态操作前等待双方确认，测试不向客户端发送期望答案。

| 步骤 | 第一人 | 第二人 | 断言 |
| --- | --- | --- | --- |
| 1 开局 | 1 | 1 | 双方无额外权限 |
| 2 第二人临时获权 | 1 | 2 | 仅第二人看到平民，来源为查验 |
| 3 40 tick 到期 | 1 | 1 | 查验标志和身份同时清除 |
| 4 第一人获权 | 2 | 1 | 第一人看到雇佣兵 |
| 5 双方改角 | 2 | 1 | 杀手按队友权限看到小丑，原查验消失 |
| 6 改回后第二人旁观 | 1 | 2 | 旁观可见，无查验或队友权限 |
| 7 退出旁观 | 1 | 1 | 旧旁观数据移除 |
| 8 第二人再获权 | 1 | 2 | 第二人有查验 |
| 9 原账号重连并恢复参赛 | 1 | 1 | 新实体未继承旧查验，客户端断开即查清空 |

E03-2 以 e04-world 及 e04-vote 检查进出世界，包含独立 JVM 和两个集成世界。早期平坦测试场未设列车场地，玩家被判出界。补齐站台和合法边界后重新执行，弃用失败记录。未将授权数据缓存扩展到其他连接。测量设计和漏失效反例见 [H03](H03.md)。

## E04 封存与复查

由实时源码逐文件拷贝到独立实验工作区。仅在临时 L1 和 Core 仓建立本地快照，提交号只用于 Git 干净度检查，不能当作团队已提交版本。与 [A 基线](A.md) 对照。全量拓扑脚本新建实验 Maven 库，先验证并发布 L1、Core。两个运行包分别和 dist、Maven、测试服务器加载输入比对，三个接口包和 Maven 比对，五份均一致。测试服务器 Java 21 和本地构建 Java 21 的具体小版本分别保留。

从工作区根运行，路径简写适用于这次工作区。封存目录的 jars 和 maven 只读，挑战期间不重新发布上游。测试包只在独立的验证项目和测试服临时实例内使用。

```bash
P=build/sre-20261220
D=docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220
python3 -B "$D/tools/freeze.py" verify "$P/frozen01/upstream.json" --artifacts "$P/frozen01/jars" --workspace "$P/full"
python3 -B verification/sre-refactor/probe.py a "$P/replica-a04" --source verification/sre-refactor/a04 --freeze "$P/frozen01" --workspace "$P/full"
```

连续两次核验通过。另做负例，复制五份文件到 negative，将 core-api.jar 替换成相同 2.2.0 的旧包，摘要前缀 `07c36678bdb79360`。验证点名 core-api.jar 不一致并非零退出。每次新试验使用新目录，先后查两仓五件及 Maven 运行和编译输入。证据文件在隔离工作区之外保留一份。若上游、目录、映射或运行依赖变化，重新建立组合，明确重新执行受影响挑战和全量验证。
