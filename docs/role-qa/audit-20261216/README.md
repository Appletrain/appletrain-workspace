# Appletrain 实机检查点 · 2026-12-16

[Excel](audit.xlsx) · [本地证据包](evidence.zip) · [进度计数](progress.json) · [逐角色记录](roles/) · [待验收清单](matrix/) · [双端视觉记录](visual.md) · [异常与复测](issues.md)

本轮在 sjcmc-t2 的 appletrain-qa 测试账户目录下使用 audit-1216-v1 独立副本。原始游戏日志、音频、截图、连续帧按 evidence.zip 内 index.json 的 path 在 A/agent-qa/reports 下定位，pair_ 开头的在 Host/agent-qa/reports 下定位，独立观察画面见 pair/。压缩包保留逐剧本原始裁决、请求、响应、时间线和帧索引，媒体以测试机为准。未复制桥接令牌。已有 [历史测试记录](../README.md) 不计入本轮通过率。

## 口径

* [运行时快照](health.json) 来自原始桥接器。96 个加载模块包含全部 15 个工作区模组。[本地产物](inventory.json) 与证据包 A、Host 和 B 三份运行层的 SHA-256 一致。Bing 采用源码与构建的 1.0.3，manifest 为 1.0.2。三个 build=false 模组均已装配。工作树含未提交改动，产物相等只证明复制一致，未逐包重建证明源码可复现。
* [注册表](registry.json) 覆盖 255 个实机注册 ID。276 条中文目录记录中 270 条命中，含 15 条重复映射。R046、R053、R071、R077、R084、R110 的候选未注册，条件和模式待核。R208、R230 分开记账。覆写角色仅在当前装配下观察，不能推断原版结果。
* 35 批清单按角色拆分。11,454 条自动候选来自原文、边界、修饰符和联动，逐项保留上下文，未去重为技能总数。每个角色的静态实现可由 [主模组索引](sre/index.json) 或 [扩展索引](addons/index.json) 回查。自动线索可能包含误匹配。
* progress.json 的 runs 为已取回的剧本数，cases_by_role 是按剧本主测字段去重的目录数，roles_assigned 含测试中临时切换的身份。survey_ 只能证明赋职和相机流程的执行情况。runner 的 fail 含环境异常、历史前提不匹配与行为断言。工作簿复测记录保留原值，按 reviews.jsonl 单独裁决。未完成全部分支的角色均不可判通过。

## 续测

仅在测试副本中运行。将 A 作为独立单端客户端，Host 和 B 使用各自的存档、进程及显示端。原框架要求 Java 21、Xvfb、原 classpath 和离线资产。本轮为中文 zh_cn、资源包列表空、软件渲染 Mesa llvmpipe。A 的视距为 6，双端设为 4。F5 透视由 camera.set 切换，按键和鼠标由原桥接器模拟游戏内操作。共享绑定见 [按键表](shared-keys.json)。

1. 在工作区根目录运行 python3 docs/role-qa/audit-20261216/inventory.py。更新基线后必须重新清点运行时及静态候选。
2. 保留原始 agent-qa 的 runner 与 scenarios，用隔离副本中的 runtime/mods 覆盖同 ID 包。使用 python3 runner/client_daemon.py start 启动。按清单用 runner/run_qa.py --shared-client --scenario-file 指向剧本，后接 --run-id 和新编号。后续以同一组剧本加 --resume 恢复。queue.py 读取旁边的 batches.json，survey.py 另读 health.json，分别从 A/agent-qa 串行运行。原始框架在每个剧本边界落盘。
3. 双端在全新副本中用 build_observer.py 加 agent-qa 路径生成测试 JAR，替换 Host 和 B 副本里的 qa-harness/build/libs/qa-harness-1.0.0.jar。先建立同级 pair 目录。设置 QA_DUAL=host 启动 Host 守护客户端，出现 pair/ready 后在 B/agent-qa 从单独显示端运行 observer.py。观察端用本机回环地址进入存档。确认 B 已渲染再从 Host/agent-qa 运行 dual_case.py。运行结束用 client_daemon.py stop 关闭房主，并核实专属进程退出。
4. 在远端副本根目录运行 collect.py，取回 evidence.zip。保留旧检查点后运行同目录 merge.py 和 report.py，重建进度、角色页和工作簿。保留手工裁决 reviews.jsonl，变更版本后另建目录。批次进度以归档中已有 verdict.json 为准。
