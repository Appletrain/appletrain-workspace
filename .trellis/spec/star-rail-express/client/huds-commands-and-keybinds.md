# HUDs, Commands & Keybinds (`star-rail-express`)

> 源码依据：`mods/star-rail-express/src/main/java/io/wifi/starrailexpress/client/SREClient.java`、`org/agmas/noellesroles/client/NoellesrolesClient.java`、`org/agmas/noellesroles/client/hud/{CommonClientHudRenderer,UnifiedSkillHud,SkillHudPanel}.java`、`org/agmas/noellesroles/client/commands/SREClientCommand.java`、`CLAUDE.md`。

---

## 1. 客户端缓存与 HUD 渲染管线

- 扩展角色在 `sre:role_client_bootstrap` 的 `RoleClientBootstrap.Context.hud` 注册组件后，还须在 `assets/<namespace>/sre_roles/<role>.json` 将 `hud_widget` 设为同一个完整组件标识。`RoleClientAssets` 按本地角色查资源，再按此字段查组件。空资源可以解码，缺少绑定时不会调用组件。验收应在实际绘制后检查本人可见的进度及剩余时间，并在换职后交换两端身份复验。
- 在局玩家的 HUD 和原版背包通过 `StatusEffectRenderer.suppressEffects` 隐藏通用药效列表。左下角药效面板只用于审计预览，正常绘制前清空占位，保留真实效果与职业技能 HUD。
- 普通本能由服务端按真实职业计算。角色视图 v2 的 `instinctHidden` 表示始终隐藏，可选的 `instinctHiddenWhenEnabled` 表示只在开启本能时隐藏。仅同步目标 UUID，客户端在最终配色回调前及异步只读查询时检查。显式授权的技能标记独立处理，普通颜色不能恢复已隐藏的目标。
- `SRERole.canIdentifyKillerTeammates()` 控制观察者是否可识别同伙，独立于职业名权限。小丑禁收同伙集合与近距同伙提示，其他角色仍可按原规则辨认小丑。独立查验单独授权。
- 常规本能和夜视成对声明。限时解锁可通过客户端 `RoleViewEvents.GRANT_INSTINCT` 读取已同步状态，获得授权时自动开启，之后复用本能键、禁用状态及原版光照和 Iris 渐变。不要向玩家添加真实夜视药效。
- **`SREClient`**：维护客户端热缓存（`gameComponent`、`modifierComponent`、`areaComponent`、`trainComponent`、`moodComponent`、`cachedPlayerRole`、`cachedKiller`、`cachedPlayerAliveAndInSurvival`、`cachedHighLightMap`），注册全局 HUD 覆盖层（监控摄像头、瞄准镜、路标、AFK、高级镜头、字幕、定时手雷、地图状态栏）、输入处理、命令宏与流式皮肤（`assets/<ns>/player_skins.json`，见仓内 `CUSTOM_STREAMING_SKIN.md`）。
- **`CommonClientHudRenderer`**：
  - **左上角心情与任务**采用 14×17 图标、无框任务文字和细进度条。`HudMoodRenderer#renderCivilian` 和 `renderKiller` 各自直接调用一次 `FakeGuiGraphics.blitSprite(ResourceLocation, int, int, int, int)`。`paths-role` 和 `fengliang` 在此替换图标参数。箭头单独绘制，避免被替换成职业图标。
  - **准星下的玩家名字**由 `RoleNameRenderer` 按 `SREClient.playerHUDScale` 绘制无框文字，角色与同伴信息沿用 `OnRenderRoleName` 可见性判断。傀儡和纸条保留 `renderTagStackPlaque`，`fengliang` 依赖傀儡分支的调用点。
  - 使用按 tick 缓存的 `FakeHudRenderCallback` / `FakeGuiGraphics` / `OptimizedTextRenderer`（注意：对几何线条请用 `fill()`，详见 `habitrain-core` 客户端规范）。
  - 绘制基础 HUD（角色名、大厅人数、回合文字、倒计时、商店金币、理智、小游戏、防暴盾、安全时间、播音员）后，派发 `CommonHudRenderCallback.EVENT` 与按角色分派的 `RoleHudRenderCallback.EVENT`（单角色 HUD 抛异常会自动注销并在聊天提示，防崩屏）。
  - **顶部正中无底框纯净倒计时（`TimeRenderer`）与右上角局内无底框纯净金币及按键提示 HUD（`TrainHudChrome` + `HudStoreRenderer` + `StoreRenderer`）**：对局正上方倒计时（`TimeRenderer#renderHud`）已去除悬挂发车钟装饰底牌（`TrainHudChrome#drawHangingDepartureClock`），仅保留带文字阴影与垂直滚动裁剪的纯净滚动时间数字（`MM:SS` / 冻结态前缀）并推进 `markTopClockRendered(20)` 流式锚点以避让下方安全时间胶囊与事件进度牌。对局游玩过程中（`client.screen == null`）由 `HudStoreRenderer#renderHud` 将代币与共用滚动票币状态（`TrainHudChrome.SHARED_COIN_BALANCE`，初始默认含个位 `0` 滚轮防止 `0` 金币漏绘数字）暂存至 `TrainHudChrome#stageTopRightHudBalance`，由 `TrainHudChrome#renderUnifiedTopRightStatusStrip` 在 `(guiWidth - 8, 6)` **渲染无装饰底框的纯净金币（及小游戏代币）与默认展开的按键提示**，不展示对局模式/地图名称、不绘制切角装饰底框（默认展开任务点透视、杀手直觉切换、语音设置及按 `H` 折叠帮助提示，按 `H` 折叠后显示按 `H` 展开帮助提示并触发 `OptimizedTextRenderer.INSTANCE.markTickDirty()`；高优异常/技能禁用/死亡惩罚/已开启任务透视同样以无底框右对齐阴影文字排布于金币下方，不显示出局 `/vt_mode` 与 `/rest`）；仅在打开背包（`LimitedInventoryScreen` → `StoreRenderer#renderHud` → `TrainHudChrome#renderInventoryTopRightPlaque`）时，才在右上角绘制切角装饰底框并完整展示 `模式 · 地图 | 代币 + 滚动金币`。`CommonClientHudRenderer.creditText` 与 `RoundTextRenderer.copyright` 旧团队水印已全面清除；所有 `FakeGuiGraphics` 文字绘制前严格校验 `(argb >>> 24) >= 8`。
  - **右下角技能面板**由 `SkillHudPanel.SKILLS` 统一排版。角色回调使用 `line(text, color)` 追加一行，使用 `above(text, color)` 在本角色已有行上方插入，可传入玩家头像纹理。保留原有冷却数据源，例如鹈鹕使用 `PelicanPlayerComponent.cooldownTicks`。不要为加边框重复注册技能或手算屏幕坐标。
  - `CommonClientHudRenderer` 依次派发通用和角色回调，共享一块 `TrainHudChrome.drawChamferPlaque` 底板，每次绘制后在 `finally` 清空行。面板右边距为 6，底边距为 `18 + BOTTOM_RIGHT_HUD_LIFT`，其中全局抬升量仍为 34。其他模组独立渲染的 HUD 需继续避让。
- **`UnifiedSkillHud`** 为 `showOnHud = true` 的 `RoleSkill` 和已注册被动提交自动行，排除 `MA_CHEN_XU_ID`、`EXAMPLER_ID`、`RETURN_TRAVELER_ID`。无人机等模式通过 `HudVisibilityGate` 控制可见性。
- **角色介绍可插拔桥接（`RoleIntroScreenRegistry`）**：原 `RoleIntroduceScreen` 旧 UI 已从 L1 物理移除；标题页、设置页、背包菜单、角色名单、`U` 键与 `OpenIntroPayload` 全部统一派发至 `org.agmas.noellesroles.client.screen.RoleIntroScreenRegistry`，由下游（如 `habitrain-core`）在客户端初始化阶段注册替换实现（未注册时安全空转不崩溃），保留 `setSuppressDefaultInventoryIntroOverlay(boolean)` 兼容旧入口。内置介绍由 `ClientUiFeatureFlags` 控制，角色面板使用 `LimitedInventoryScreen.registerPanelAdapter`。

---

## 2. 已注册按键总表（共 20 项，防冲突速查）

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
| `InputHandler` | `key.starrailexpress.sniper_reload` | `R` | 特警狙击枪装弹（需手持狙击枪且背包含马格南子弹，双端统一 `120` tick 冷却） |
| `MeetingClientHandler` | `key.starrailexpress.meeting_report_and_speak` | `SEMICOLON` | 会议报告/发言 |
| `NoellesrolesClient` | `key.noellesroles.role_intro` | `U` | 角色图鉴 |
| `NoellesrolesClient` | `key.noellesroles.map_intro` | `COMMA` | 地图图鉴 |
| `NoellesrolesClient` | `key.noellesroles.guess_role_note` | `I` | 推理笔记 |
| `NoellesrolesClient` | `key.noellesroles.ability` | `G` | 角色主技能（下游 `paths-role` 复用 `G` 键） |
| `NoellesrolesClient` | `key.noellesroles.next_ability` | `Y` | 切换技能 |
| `NoellesrolesClient` | `key.noellesroles.taskinstinct` | `B` | 任务透视 |
| `NoellesrolesClient` | `key.noellesroles.task_instinct_option` | `UNKNOWN` | 任务透视选项 |
| `NoellesrolesClient` | `key.noellesroles.show_help_display` | `H` | 帮助显示（默认展开 `true`，在右上角金币下方无底框展示，按 `H` 折叠后显示展开提示） |
| `NoellesrolesClient` | `key.noellesroles.fool_prayer` | **`K`** | `56f9f89` 从 `J` 改为 `K`，消除与 `open_clue_archive` 冲突 |
| `SplitPersonalityKeybinds` | `key.stupid_express.switch_personality` | `EQUAL` | 切换人格 |

---

## 3. 命令注册入口

- **客户端命令**：唯一入口为 `org.agmas.noellesroles.client.commands.SREClientCommand`（当前注册 `/sre:client resource reload` 与 `/sre:client chat clear`）；新增无需快捷键的客户端 UI 入口优先挂载于此。
- **服务端命令**：分散在 `SRECommandRegister`（`tmm:*`、`sre:*`、`goods:*`、白名单全局、称号、字幕、运镜、对局记录）、`Harpymodloader#registerCommands`（含 `harpymodloader:role`/`modifier` 参数类型）、`NRCommandRegister` + `PresetCommand` 与 `ModWhitelistServer`（仅专用服白名单管理）。
