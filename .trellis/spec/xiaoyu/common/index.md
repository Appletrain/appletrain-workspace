# `xiaoyu` — Common / Server Layer Index

> **模块**：`xiaoyu`（Mod ID：`xiaoyu`）· 目录 `mods/xiaoyu` · 版本 `1.1.0` · 许可证 `LGPL-3.0`（`LICENSE`）+ `GPL-3.0`（`COPYING`）
> **仓库**：`Appletrain/xiaoyu-addon`（单分支 `main`）
> **依赖**：强依赖 `starrailexpress >= 5.1.0`、`habitrain_core >= 2.2.0`、`geckolib >= 4.9.2`（jar 内嵌）、`wathe`、`cloth-config`；软依赖 `voicechat`
> 小羽通过 `sre:role_bootstrap` 绑定 8 个数据包角色。XiaoyuGameRules 负责倒戈、强制判死上下文、附身与语音等公共规则。ExternalDeaths 将酒狐、荒与太渊的外部死亡交给 SRE 判死。生产包没有 Mixin 声明。

---

## 文档导航

| 文档 | 内容摘要 | 何时阅读 |
| --- | --- | --- |
| [Architecture & Roles](./architecture-and-roles.md) | 入口点装配（`HabitrainRoleProvider`）、五层包结构、8 角色与阵营/机制总表、注册契约（`roleFactory`/技能全量/商店/默认物品）、刷新配置 v2（5 份 JSON + 迁移）、状态同步、14 个网络包、命令与配置文件 | 改角色、注册、技能、商店、刷新、网络包前必读 |
| [Death, Faction & Revive](./death-faction-and-revive.md) | 死亡三路径与禁止项、`AfterShield` 顺序、游魂/太渊/夺舍、荒与倒戈者三套口径、万业真血、酒狐墓碑与重生、6 格复活限制 | 任何沾死亡/击杀/复活/胜负/附身/墓碑的改动前必读 |
| [Build & Testing](./build-and-testing.md) | Maven 与 `shared-libs/` 依赖矩阵、wrapper 构建、GeckoLib 内嵌与整合包冲突、`verify_xiaoyu_jar.py`（工作区 66 项）与 14 个测试类、交付与推送纪律 | 构建、换基线、加测试、发布前 |
