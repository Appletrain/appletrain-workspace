# 源码索引与复核记录

2026-12-18 · 工作区清单 19 个模组，38 条直接构建关系。工作区本身单独计。已读取的 12 个模组共 220 条生产 Mixin 声明。统计只对主资源 fabric.mod.json 引用的各 JSON 配置中 mixins、client、server 数组求和，不能代表每次实际加载量。

## 七海的新增阻塞

[提交对比](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/compare/a069f6aa4cd6d70041c4c0d7eea04c0d6114f40a...050390c8f151127f7e6f4dfd9b905789e1029b1e) 显示七海在原评审后新增了三项跨仓注入。模组版本仍为 2.3。SRE 当前 RoleIntroScreenRegistry 写明旧介绍界面已移除。七海另引用 Core 实现类 RoleChangeServiceImpl，编译隔离也需核验，尚未实测编译结果。

使用下列工作区提交的原始 check_mixin_ratchet.py、工作区清单、七海的 fabric.mod.json、qihai.mixins.json 与全部 4 个 Mixin 源文件，在临时目录运行严格检查，退出码为 1。没有纳入七海其他 Java 文件，也没有运行全量构建。详见 [原始检查输出](evidence/qihai-strict.txt)。

| 模组 | 清单版本 | 复核提交 | Mixin | 工作区直接依赖 |
| --- | --- | --- | ---: | --- |
| star-rail-express | 5.1.0 | [7245aa5bb4](https://github.com/Appletrain/star-rail-express/commit/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508) | 160 | 无 |
| habitrain-core | 2.2.0 | [1977d6b499](https://github.com/Appletrain/StarRail-Express-Further-modifications/commit/1977d6b49969fd5fc34d4bf2f83074555b61275c) | 42 | star-rail-express |
| habitrain-lottery | 1.3.0 | [dcf604d230](https://github.com/Appletrain/More-miscellaneous-modifications-for-the-Train/commit/dcf604d23097a9414ee198e8cd2b100bb4566a76) | 4 | star-rail-express, habitrain-core |
| habi-role-port | 1.1.0 | [b7f67cf70f](https://github.com/Appletrain/habi-role-port/commit/b7f67cf70f3e3c4f3459a810ff7d95c426aa670c) | 1 | star-rail-express, habitrain-core |
| train-double-kghua | 3.5.2 | [7425cf1e8b](https://github.com/Appletrain/Train-double-kghua/commit/7425cf1e8be031881f55a2af8e27bf4d3f397985) | 3 | star-rail-express, habitrain-core, habitrain-lottery |
| habitrain-skins | 1.1.0 | [fa600244e4](https://github.com/Appletrain/habitrain-skins/commit/fa600244e4688b54db823e92e1856181b1d651a3) | 1 | star-rail-express, habitrain-lottery |
| pifu-mod | 1.21.1-1.0.0 | 未直接读取 | 未知 | habitrain-lottery |
| vanilla-override | 1.1.0 | [3cf7ac717a](https://github.com/Appletrain/vanilla-override/commit/3cf7ac717a915f3cb5d615d1981986467f0254a1) | 0 | star-rail-express, habitrain-core, habi-role-port |
| cheese-role-pack | 1.1.0 | [0734f5db12](https://github.com/Appletrain/CheeseRolePack/commit/0734f5db12b13420063ad3f4fc766cfaec16ee94) | 1 | star-rail-express, habitrain-core, train-double-kghua |
| paths-role | 1.1.0 | [a10b4a919e](https://github.com/Appletrain/Paths-Role-Addon/commit/a10b4a919ee3c8ef6700fbc6ddae0109cf7e9371) | 0 | star-rail-express, habitrain-core |
| qihai | 2.3 | [050390c8f1](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/commit/050390c8f151127f7e6f4dfd9b905789e1029b1e) | 4 | star-rail-express, habitrain-core |
| bing | 1.0.3 | [225f43b079](https://github.com/Appletrain/Bing/commit/225f43b079d864e0c0cbcf8373bd767ea18b66d0) | 0 | star-rail-express, habitrain-core |
| fengliang | 1.1.0 | [b27a4c6b1d](https://github.com/Appletrain/fengliang/commit/b27a4c6b1d454d74a70979162b7c21c1190bc1c4) | 4 | star-rail-express, habitrain-core |
| xiaoyu | 1.1.0 | 未直接读取 | 未知 | star-rail-express, habitrain-core |
| tulpa-addon | 1.0.0 | 未直接读取 | 未知 | star-rail-express, habitrain-core |
| wofen | 1.0.0 | 未直接读取 | 未知 | star-rail-express, habitrain-core, habitrain-lottery |
| projektred | 1.0.0 | 未直接读取 | 未知 | star-rail-express, habitrain-core |
| legion | 1.0.0 | 未直接读取 | 未知 | star-rail-express, habitrain-core |
| morpheus | 1.0.0 | 未直接读取 | 未知 | star-rail-express, habitrain-core |


[复核快照](evidence/baseline.json) 的 null 表示未确认。internal_fabric 仅列内部模组相关的声明，不含第三方依赖。清单中的构建关系不等于运行必装关系。以下链接均固定到复核提交。

## star-rail-express

- [src/main/java/org/agmas/noellesroles/utils/RoleUtils.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/org/agmas/noellesroles/utils/RoleUtils.java)
- [src/main/java/org/agmas/noellesroles/client/screen/RoleIntroScreenRegistry.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/org/agmas/noellesroles/client/screen/RoleIntroScreenRegistry.java)
- [src/api/java/io/wifi/starrailexpress/contract/role/RoleCatalogBridgeSpi.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/api/java/io/wifi/starrailexpress/contract/role/RoleCatalogBridgeSpi.java)
- [src/main/java/org/agmas/harpymodloader/component/WorldModifierComponent.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/org/agmas/harpymodloader/component/WorldModifierComponent.java)
- [src/main/java/org/agmas/harpymodloader/modifiers/HMLModifiers.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/org/agmas/harpymodloader/modifiers/HMLModifiers.java)
- [src/roleApi/gameplay.api](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/roleApi/gameplay.api)
- [src/api/java/io/wifi/starrailexpress/contract/combat/IdentityRestrictions.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/api/java/io/wifi/starrailexpress/contract/combat/IdentityRestrictions.java)
- [src/main/java/io/wifi/starrailexpress/game/ProductionBalance.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/io/wifi/starrailexpress/game/ProductionBalance.java)
- [src/api/java/io/wifi/starrailexpress/contract/match/RoleBalancePreset.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/api/java/io/wifi/starrailexpress/contract/match/RoleBalancePreset.java)
- [src/main/java/io/wifi/starrailexpress/util/BrokenGunDropUtils.java](https://github.com/Appletrain/star-rail-express/blob/7245aa5bb40e2af880f1a9cec4b3ddc778ca0508/src/main/java/io/wifi/starrailexpress/util/BrokenGunDropUtils.java)

## habitrain-core

- [src/api/java/com/habitrain/core/api/role/v2/RoleAssignmentProtectionApi.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/role/v2/RoleAssignmentProtectionApi.java)
- [src/main/java/com/habitrain/core/role/change/RoleChangeServiceImpl.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/role/change/RoleChangeServiceImpl.java)
- [src/main/java/com/habitrain/core/client/gui/RoleArchiveCatalog.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/client/gui/RoleArchiveCatalog.java)
- [src/main/java/com/habitrain/core/client/gui/AppleRoleArchiveScreen.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/client/gui/AppleRoleArchiveScreen.java)
- [src/main/java/com/habitrain/core/game/sre/match/SingleMatchGate.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/match/SingleMatchGate.java)
- [src/api/java/com/habitrain/core/api/match/MatchStateApi.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/match/MatchStateApi.java)
- [src/main/java/com/habitrain/core/game/sre/role/HabiRoundSession.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/role/HabiRoundSession.java)
- [src/main/java/com/habitrain/core/game/sre/match/MatchEventBridge.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/match/MatchEventBridge.java)
- [src/api/java/com/habitrain/core/api/role/v2/state/RoleStateSpec.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/role/v2/state/RoleStateSpec.java)
- [src/api/java/com/habitrain/core/api/role/v2/skill/RoleSkillSpec.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/role/v2/skill/RoleSkillSpec.java)
- [src/api/java/com/habitrain/core/api/role/v2/definition/RoleDefinition.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/role/v2/definition/RoleDefinition.java)
- [src/api/java/com/habitrain/core/api/role/v2/behavior/RoleTickHooks.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/api/java/com/habitrain/core/api/role/v2/behavior/RoleTickHooks.java)
- [src/main/java/com/habitrain/core/game/sre/role/sins/component/LustRestrictionService.java](https://github.com/Appletrain/StarRail-Express-Further-modifications/blob/1977d6b49969fd5fc34d4bf2f83074555b61275c/src/main/java/com/habitrain/core/game/sre/role/sins/component/LustRestrictionService.java)

## habitrain-lottery

- [src/api/java/com/habitrain/lottery/api/bridge/LotteryOperations.java](https://github.com/Appletrain/More-miscellaneous-modifications-for-the-Train/blob/dcf604d23097a9414ee198e8cd2b100bb4566a76/src/api/java/com/habitrain/lottery/api/bridge/LotteryOperations.java)
- [src/main/java/com/habitrain/lottery/HabiLotteryMod.java](https://github.com/Appletrain/More-miscellaneous-modifications-for-the-Train/blob/dcf604d23097a9414ee198e8cd2b100bb4566a76/src/main/java/com/habitrain/lottery/HabiLotteryMod.java)

## train-double-kghua

- [src/main/java/com/kghua/npcai/NpcAiMod.java](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/java/com/kghua/npcai/NpcAiMod.java)
- [src/main/java/com/cowboymod/modifier/CowboyModifiers.java](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/java/com/cowboymod/modifier/CowboyModifiers.java)
- [src/main/java/com/kghua/npcai/mailbridge/LotteryMailSender.java](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/java/com/kghua/npcai/mailbridge/LotteryMailSender.java)
- [src/main/java/com/cowboymod/CowboyMod.java](https://github.com/Appletrain/Train-double-kghua/blob/7425cf1e8be031881f55a2af8e27bf4d3f397985/src/main/java/com/cowboymod/CowboyMod.java)

## vanilla-override

- [src/main/java/com/habitrain/vanillaoverride/event/VanillaBalance.java](https://github.com/Appletrain/vanilla-override/blob/3cf7ac717a915f3cb5d615d1981986467f0254a1/src/main/java/com/habitrain/vanillaoverride/event/VanillaBalance.java)
- [src/main/java/com/habitrain/vanillaoverride/event/EntityRoundScope.java](https://github.com/Appletrain/vanilla-override/blob/3cf7ac717a915f3cb5d615d1981986467f0254a1/src/main/java/com/habitrain/vanillaoverride/event/EntityRoundScope.java)

## cheese-role-pack

- [src/main/java/com/cheese/rolepack/compat/CowboyGigantismCompat.java](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/src/main/java/com/cheese/rolepack/compat/CowboyGigantismCompat.java)
- [src/main/java/com/cheese/rolepack/role/OtakuRole.java](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/src/main/java/com/cheese/rolepack/role/OtakuRole.java)
- [src/main/java/com/cheese/rolepack/role/OtakuSkillServer.java](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/src/main/java/com/cheese/rolepack/role/OtakuSkillServer.java)
- [build.gradle](https://github.com/Appletrain/CheeseRolePack/blob/0734f5db12b13420063ad3f4fc766cfaec16ee94/build.gradle)

## qihai

- [src/main/java/io/qihai/mixin/LastHopeRoleChangeApiLockMixin.java](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/blob/050390c8f151127f7e6f4dfd9b905789e1029b1e/src/main/java/io/qihai/mixin/LastHopeRoleChangeApiLockMixin.java)
- [src/main/java/io/qihai/mixin/LastHopeRoleChangeLockMixin.java](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/blob/050390c8f151127f7e6f4dfd9b905789e1029b1e/src/main/java/io/qihai/mixin/LastHopeRoleChangeLockMixin.java)
- [src/main/java/io/qihai/mixin/client/HideUnfinishedRolesIntroMixin.java](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/blob/050390c8f151127f7e6f4dfd9b905789e1029b1e/src/main/java/io/qihai/mixin/client/HideUnfinishedRolesIntroMixin.java)
- [src/main/java/io/qihai/role/lasthope/LastHopeRoleChangeGuard.java](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/blob/050390c8f151127f7e6f4dfd9b905789e1029b1e/src/main/java/io/qihai/role/lasthope/LastHopeRoleChangeGuard.java)
- [src/main/java/io/qihai/QihaiFeatureFlags.java](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/blob/050390c8f151127f7e6f4dfd9b905789e1029b1e/src/main/java/io/qihai/QihaiFeatureFlags.java)
- [src/main/java/io/qihai/role/QihaiRoleExtensionProvider.java](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/blob/050390c8f151127f7e6f4dfd9b905789e1029b1e/src/main/java/io/qihai/role/QihaiRoleExtensionProvider.java)
- [src/main/resources/qihai.mixins.json](https://github.com/Appletrain/Train-Military-Technology-Invasion-DLC/blob/050390c8f151127f7e6f4dfd9b905789e1029b1e/src/main/resources/qihai.mixins.json)

## bing

- [src/main/java/com/bjs/rolepack/role/SuikaRoleProvider.java](https://github.com/Appletrain/Bing/blob/225f43b079d864e0c0cbcf8373bd767ea18b66d0/src/main/java/com/bjs/rolepack/role/SuikaRoleProvider.java)
- [src/main/java/com/bjs/rolepack/role/BingSuikaRole.java](https://github.com/Appletrain/Bing/blob/225f43b079d864e0c0cbcf8373bd767ea18b66d0/src/main/java/com/bjs/rolepack/role/BingSuikaRole.java)

## appletrain-workspace

- [scripts/verify_workspace.py](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/scripts/verify_workspace.py)
- [scripts/check_mixin_ratchet.py](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/scripts/check_mixin_ratchet.py)
- [scripts/audit_api_consumers.py](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/scripts/audit_api_consumers.py)
- [scripts/compile-isolation.init.gradle](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/scripts/compile-isolation.init.gradle)
- [verification/closeout/run.py](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/verification/closeout/run.py)
- [verification/closeout/server/java/WorkspaceGameTest.java](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/verification/closeout/server/java/WorkspaceGameTest.java)
- [.github/workflows/build-all.yml](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/.github/workflows/build-all.yml)
- [workspace.manifest.json](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/workspace.manifest.json)
- [docs/phase3/verification.md](https://github.com/Appletrain/appletrain-workspace/blob/7c018c39d1998fb30b5d816f5a124112cd9def1d/docs/phase3/verification.md)

