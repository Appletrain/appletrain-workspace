# HUDs, Commands & Keybinds (`star-rail-express`)

> 源码依据：`mods/star-rail-express/src/main/java/io/wifi/starrailexpress/client/SREClient.java`、`org/agmas/noellesroles/client/NoellesrolesClient.java`、`org/agmas/noellesroles/client/hud/{CommonClientHudRenderer,UnifiedSkillHud}.java`、`org/agmas/noellesroles/client/commands/SREClientCommand.java`、`CLAUDE.md`。

---

## 1. 客户端缓存与 HUD 渲染管线

- **`SREClient`**：维护客户端热缓存（`gameComponent`、`modifierComponent`、`areaComponent`、`trainComponent`、`moodComponent`、`cachedPlayerRole`、`cachedKiller`、`cachedPlayerAliveAndInSurvival`、`cachedHighLightMap`），注册全局 HUD 覆盖层（监控摄像头、瞄准镜、路标、AFK、高级镜头、字幕、定时手雷、地图状态栏）、输入处理、命令宏与流式皮肤（`assets/<ns>/player_skins.json`，见仓内 `CUSTOM_STREAMING_SKIN.md`）。
- **`CommonClientHudRenderer`**：
  - 使用按 tick 缓存的 `FakeHudRenderCallback` / `FakeGuiGraphics` / `OptimizedTextRenderer`（注意：对几何线条请用 `fill()`，详见 `habitrain-core` 客户端规范）。
  - 绘制基础 HUD（角色名、大厅人数、回合文字、倒计时、商店金币、理智、小游戏、防暴盾、安全时间、播音员）后，派发 `CommonHudRenderCallback.EVENT` 与按角色分派的 `RoleHudRenderCallback.EVENT`（单角色 HUD 抛异常会自动注销并在聊天提示，防崩屏）。
  - **右上角一体化低对比度局内态势窄条（`TrainHudChrome#renderUnifiedTopRightStatusStrip` + `HudStoreRenderer` + `StatusEffectRenderer`）**：对局内（`client.screen == null`）由 `HudStoreRenderer#renderHud` 将代币与共用滚动票币状态（`TrainHudChrome.SHARED_COIN_BALANCE`）暂存至 `TrainHudChrome#stageTopRightHudBalance`，合并进 `(guiWidth - 8, 6)` 唯一一条约 `55%~62%` 低对比度午夜蓝黑窄条（`0x8C121D31 -> 0xA0090F1C` + `1px` `0x788A6A35` 暗古铜细切角边，零高光铆钉、零 `2px` 亮金厚边）。`NoellesrolesClient.isShowHelpDisplay` 默认值为 `false`（折叠态仅 `15px` 单行展示 `模式 · 地图 | 代币 + 滚动票币 | [H]`；高优异常/技能禁用/死亡惩罚/已开启任务透视紧贴顶行展示，按 `H` 在同一容器内展开快捷键与语音提示并触发 `OptimizedTextRenderer.INSTANCE.markTickDirty()`）。`CommonClientHudRenderer.creditText` 与 `RoundTextRenderer.copyright` 旧团队水印已全面清除；`StatusEffectRenderer` 采用同色系轻薄暗蓝切角微底衬（`0x820D1526`）紧随 `effectStartY` 下方右对齐排布；所有 `FakeGuiGraphics` 文字绘制前严格校验 `(argb >>> 24) >= 8`。
  - **`BOTTOM_RIGHT_HUD_LIFT = 34`**（Appletrain 团队版在 `56f9f89` 引入）：全局右下角 HUD 抬升偏移，已同步应用于 `CommonClientHudRenderer`、`UnifiedSkillHud`、`CommanderHudRender` 及 34 个独立角色 HUD；下游模组（如 `habitrain-core` 暴怒 HUD、`paths-role` 吉良 HUD）绘制右下角元素时需注意协同避让。
- **`UnifiedSkillHud`**：自动为声明了 `showOnHud = true` 的 `RoleSkill` 与 `RolePassive` 渲染右下角技能面板（显式排除拥有专属 HUD 的 `MA_CHEN_XU_ID`、`EXAMPLER_ID`、`RETURN_TRAVELER_ID`）。
- **角色介绍可插拔桥接（`RoleIntroScreenRegistry`）**：原 `RoleIntroduceScreen` 旧 UI 已从 L1 物理移除；标题页、设置页、背包菜单、角色名单、`U` 键与 `OpenIntroPayload` 全部统一派发至 `org.agmas.noellesroles.client.screen.RoleIntroScreenRegistry`，由下游（如 `habitrain-core`）在客户端初始化阶段注册替换实现（未注册时安全空转不崩溃），并提供 `setSuppressDefaultInventoryIntroOverlay(boolean)` 供下游与 MixinSquared 双重屏蔽旧版 `InventoryIntroductionRenderer` 黑框。

---

## 2. 已注册按键总表（共 19 项，防冲突速查）

遵守仓内 `CLAUDE.md` 铁律：**按键绑定必须声明为静态常量（禁止运行期动态注册）；优先复用语义相近按键，冷门功能使用小键盘或客户端命令打开 UI。**

| 来源类 | 翻译键 | 默认键位 | 备注 |
| --- | --- | :---: | --- |
| `SREClient` | `key.starrailexpress.instinct` | `LEFT_ALT` | 本能透视 |
| `SREClient` | `key.starrailexpress.stats` | `O` | 统计 |
| `SREClient` | `key.starrailexpress.skins` | `N` | 皮肤界面 |
| `SREClient` | `key.starrailexpress.manage_waypoints` | `UNKNOWN` | 路标管理 |
| `SREClient` | `key.starrailexpress.delete_looked_waypoint` | `UNKNOWN` | 删除注视路标 |
| `InputHandler` | `key.starrailexpress.open_voting_screen` | `M` | 投票界面 |
| `InputHandler` | `key.starrailexpress.open_command_macro_screen` | `UNKNOWN` | 命令宏界面 |
| `InputHandler` | `key.starrailexpress.open_clue_archive` | `J` | 线索档案 |
| `MeetingClientHandler` | `key.starrailexpress.meeting_report_and_speak` | `SEMICOLON` | 会议报告/发言 |
| `NoellesrolesClient` | `key.noellesroles.role_intro` | `U` | 角色图鉴 |
| `NoellesrolesClient` | `key.noellesroles.map_intro` | `COMMA` | 地图图鉴 |
| `NoellesrolesClient` | `key.noellesroles.guess_role_note` | `I` | 推理笔记 |
| `NoellesrolesClient` | `key.noellesroles.ability` | `G` | 角色主技能（下游 `paths-role` 复用 `G` 键） |
| `NoellesrolesClient` | `key.noellesroles.next_ability` | `Y` | 切换技能 |
| `NoellesrolesClient` | `key.noellesroles.taskinstinct` | `B` | 任务透视 |
| `NoellesrolesClient` | `key.noellesroles.task_instinct_option` | `UNKNOWN` | 任务透视选项 |
| `NoellesrolesClient` | `key.noellesroles.show_help_display` | `H` | 帮助显示（默认折叠 `false`，按 `H` 在右上角态势窄条内展开） |
| `NoellesrolesClient` | `key.noellesroles.fool_prayer` | **`K`** | `56f9f89` 从 `J` 改为 `K`，消除与 `open_clue_archive` 冲突 |
| `SplitPersonalityKeybinds` | `key.stupid_express.switch_personality` | `EQUAL` | 切换人格 |

---

## 3. 命令注册入口

- **客户端命令**：唯一入口为 `org.agmas.noellesroles.client.commands.SREClientCommand`（当前注册 `/sre:client resource reload` 与 `/sre:client chat clear`）；新增无需快捷键的客户端 UI 入口优先挂载于此。
- **服务端命令**：分散在 `SRECommandRegister`（`tmm:*`、`sre:*`、`goods:*`、白名单全局、称号、字幕、运镜、对局记录）、`Harpymodloader#registerCommands`（含 `harpymodloader:role`/`modifier` 参数类型）、`NRCommandRegister` + `PresetCommand` 与 `ModWhitelistServer`（仅专用服白名单管理）。
