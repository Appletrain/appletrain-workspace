# 证据定位与断点续测

## 读取现有证据

从 [工作簿](audit.xlsx) 的「分项裁决」按子编号和视角过滤。同一子编号、同一视角以当前行统计。示例可先看 [图帕](roles/R276.md) 和 [配对图](pictures/live_R276_target_near.jpg)，再看[帧索引](pictures/live_R276_target_near.json)第 10、11 对。每组从左到右 A、B，图片标签为配对序号、主端步骤、该端镜头、世界 tick 和时间戳尾数，JSON 留完整时间。

[证据包](evidence.zip) 内的 index.json 逐案记录 machine、path、剧本、操作步骤及采集数量。按 path 进入对应目录可查 scenario.json、verdict.json、requests.jsonl、responses.jsonl、state_timeline.jsonl、game.log 及实际生成的帧和音频索引。双端另有 host.jsonl 与 observer.jsonl。角色页面中的步骤以各自 case 为准，不能跨场景比较相同编号。剧本内 RPC tick 与双端世界时钟不是同一计数器。

远端在 sjcmc-t2 测试账户的 `live-1216-7eed` 下。原帧位置按证据包内 media.sha256 的相对路径解析。双端帧位于 pair，剧本帧位于对应机器的 agent-qa/reports 下。原始集成服与客户端日志保留在 host-v1.log、host-v2.log、host-client.log、observer2.log、obs-v2.log、obs-v3.log 和 solo-client.log。日志只在受控测试环境查看，不发布启动参数、会话文件或凭据。

在报告目录中使用已有 SSH 别名，先将环境变量 QA_ARCHIVE 指向远端这轮审计目录。下面的命令按序号取两张图，仅接受已登记的路径，并用本轮 SHA-256 清单复查内容。也可将 media.sha256 中的文件相对路径作为参数。新增原帧另选输出目录，保持本次提取样本的 26 张原图不变。

```sh
python3 -B fetch.py --output extra-frames live_R276_target_near:11
python3 -B compare.py R254_stack R031_control
```

## 离线校验

保留上级清单与同级历史目录 audit-20261216。标准库脚本使用 Python 3.10 以上。下列命令在本轮报告目录执行。生成表格会重算时间戳相关文件哈希，verify.py 针对这轮封存的批次与数量，复测新版本时要另存对应基线。

```sh
python3 -B scenarios/validate.py
python3 -B modifier_index.py
python3 -B record.py
python3 -B issues.py
python3 -B workbook.py
python3 -B verify.py
```

validate.py 保留两个早期 X12 脚本的 s028 错误并明确输出排除提示。归档保留原样，extra_cases.py 已为下次生成增加读数。新回归优先使用 extensions.py 中的 stack_ab、stack_ba。工作簿以 facts、judged、visual、reviews 和 panel 系列 JSONL 为输入。没有看过的新帧不得直接沿用旧视觉记录。每次增改后核查 metrics.json、verification.json 和全部变化的证据链接。

## 在新副本运行

1. 新建独立工作目录。只复制测试客户端的离线资产、依赖和干净 AuditWorld，保留对应 classpath.txt 与原有 runner，不复制守护状态、临时目录和旧 reports。按 Host、B、Solo 三份准备，每份有独立 agent-qa。选择空闲 Xvfb 显示和回环端口。本轮脚本使用 127、128、129 号显示与 28571 端口，如果占用则同时调整启动器和采集器。记录每个 Xvfb 的独立 PID。保证进程只服务测试世界。
2. 使用 snapshot.py 冻结本地 JAR 和源码快照，将对应运行包按 Mod ID 放入各测试副本的 runtime/mods，检查无重复包。原生 QA 客户端先调用 bridge.health 重新导出实际清单。在全新的报告目录重建清单、检查哈希并替换测试目录中的 inventory.json、batches.json 与 health.json。若源码或加载包有变，按工作区层级构建复核。不能仅用历史清单或上轮的通过记录。静态定位步骤见 [source/README](source/README.md)。
3. 构建测试桥只需本机已有 Java 21、agent-qa 的 build-cached.sh、命名映射缓存和有效 classpath。在本轮工具副本中运行 `python3 -B build_third.py "$QA_SOURCE"`，QA_SOURCE 指向原 agent-qa。脚本在临时目录编译测试桥并执行桥接器自检，输出系统临时目录中的 pair-v3.jar。仅替换新 Host、B 测试副本的 qa-harness/build/libs/qa-harness-1.0.0.jar。Solo 使用其原桥。历史的 build_observer.py、build_pair.py 和两次 switch 脚本供追溯，不能在原始客户端或已封存目录执行。
4. 把本目录的执行脚本、scenarios、screening 与快照放在三份客户端的共同父目录。准备 pair 和 reports/m1。以测试账户运行，配置 Java 21、DISPLAY、软件渲染与空音频驱动。先在 Host/agent-qa 以 QA_DUAL=host 运行 `python3 runner/client_daemon.py start`，等 pair/ready 为 AuditWorld。再在 B/agent-qa 的另一显示运行 `python3 ../../observer.py`，确认 B 加入。Solo/agent-qa 在第三个显示用原守护程序启动。双端是在副本内的回环连接，不要将该桥暴露到其他网络。
5. 在共同父目录运行下列示例。每个世界只允许一条执行队列。run_live 和 third 使用 dual.lock，run_solo 使用 solo.lock。新脚本用新 case ID，已有 verdict 会跳过，部分执行沿用 runner 的 resume。锚点复测脚本 anchor.py 依赖本次筛查进程的 screen.pid。重跑历史脚本优先提取归档内完整 scenario.json，避免调用生成器覆盖当前快照。

```sh
QA_DUAL=host python3 -u third.py R254_stack_ab R254_stack_ba R273_target_cam
QA_DUAL=host python3 -u run_live.py live_R276_target_near
python3 -u run_solo.py
python3 -u run_solo.py ../../screening
```

6. 按实际测试需求调用 display_run.py 的窗口输入、third.py 的 B 端输入或原测试桥。前者只验证 X11 事件发送，后者在 B 的游戏循环内处理。V3 中带 qa_modifier 的 round.skip_safe 分支只调用 changeModifier 命令并返回标记，不额外清冷却。普通 round.skip_safe 属于准备阶段，会跳过安全期并重置 A 冷却。涉及游戏事件、物品、金币或目标的前置步骤看完整请求。复跑时先核对初始倍率、状态、参与者和当前角色，不能信赖 clean 一项。
7. 每批完成后在测试副本运行 `python3 package_run.py pictures`。接触表生成要求 Pillow。筛查图另用 panels.py。运行 media.py 生成媒体校验文件后再次打包。检查所有帧文件，复制证据包和接触表，逐一复核后再写功能与视觉裁决。close_qa.py 针对本次副本的三轮切换痕迹、PID 和目录设计。新副本使用对应守护程序 stop，按记录的 PID 和工作目录核实后停止 B 和显示进程，禁止批量清理 Java。最后导出关闭记录再打包。
