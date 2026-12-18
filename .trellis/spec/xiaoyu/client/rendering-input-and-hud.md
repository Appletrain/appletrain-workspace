# `xiaoyu` — Rendering, Input & HUD（Client）

---

## 1. 按键：复用官方绑定，不要新建 KeyMapping

- 官方把「技能键」绑在 `noellesroles` 的 `abilityBind`（默认 **G**），「切换技能」绑在 `nextAbilityBind`（默认 **Y**）。
- `src/main/resources/xiaoyu.accesswidener` 仅开放 `KeyMapping.clickCount`。`TaiyuanControlKeys` 的私有方法 `consumeAbilityBindBypassingBan` 读取并一次清零本 tick 的点击数，再用 `while (abilityBind.consumeClick())` 清空多键绑定可能维护的独立队列。这样可以绕过里世界的技能键屏蔽，单次按键只发一个包。
- 新技能先加入服务端角色技能列表（如 `JiuhuSkills`），客户端负责按键触发与发包。
- 去抖：一次按压只发一个包（`lastSendTick` 间隔 ≥ 4 tick），否则会出现「G 一次触发两次脱离/两次进里世界」——这类双触发是 2026-12 修过的真实 bug。

## 2. HUD

| HUD | 类 | 表现 |
| --- | --- | --- |
| 酒狐好感 | `client/JiuhuHud` | 底部居中：9×9 粉心贴图 `textures/gui/jiuhu_heart.png` + 粉色「好感度 x/5」；只画给自己，别人看不见 |
| 酒狐选主人 | `client/JiuhuHeadWidget`（挂在背包界面上） | 背包里列出喂过自己的玩家头像，点头像 `JiuhuBindC2S` 选主人；已绑定时只显示当前主人 |
| 太渊 | `TaiyuanHud` / `TaiyuanSkillListHud` / `TaiyuanHeadWidget` | 能量、标记数、宿主、里世界倒计时、E 面板头像列表 |
| 装填终端 | `DispatchTerminalScreen` | 两阶段账本 UI，提交带 `revision`，过期弹冲突 |

HUD 只读客户端镜像状态（`SREClient` / `RoleData.getNullable`），**不要**在渲染里发请求或改状态。

## 3. GeckoLib 渲染（酒狐）

- `client/JiuhuFoxModel extends GeoModel<JiuhuFoxEntity>`：
  - geo `xiaoyu:geo/jiuhu_fox.geo.json`（1.12.0，181 bones / 408 cubes）
  - anim `xiaoyu:animations/jiuhu_fox.animation.json`（27 条：idle/walk/run/sit/gomoku/death/sleep/swim_stand/...）
  - texture `xiaoyu:textures/entity/jiuhu/jiuhu_fox.png`（256×256）
- `client/JiuhuFoxRenderer extends GeoEntityRenderer`：`shadowRadius = 0.4`；`scaleModelForRender` 里 `× 0.65`（对应女仆 `render_entity_scale: 0.65`，改缩放只改这里）。
- `client/JiuhuFoxRenderSupport`：每个玩家一个不入世界的假实体，每帧同步位置/朝向/移动动画/受击；
  - 第一人称时**隐藏首人称的头部骨骼**（`AllHead`/`AllHead2` 子树），第三人称别人看你仍是完整的酒狐；
  - 眼高由 `JiuhuEyeHeightMixin` 改（当前 **1.4**），只对酒狐本体生效，不改碰撞箱。
- `mixin.client.JiuhuFoxRenderMixin`（priority 1600）取消原版 `PlayerRenderer.render`，交给 GeckoLib 假实体。

> 已知限制：GeckoLib 模型**不显示手持物**（没有 locator 层）、不参与皮肤/披风、第一人称看不到自己的手；《车万女仆》的 19 套换装只带了基础款。

## 4. 方块/实体渲染

| 对象 | 类 | 说明 |
| --- | --- | --- |
| 墓碑 | `client/JiuhuTombstoneRenderer`（GeckoLib 静态模型） | 墓碑方块实体；碰撞箱 0.8×1.2，别按模型视觉调 |
| 棋盘 | `client/JiuhuGomokuRenderer` | 支持 1×1 与 3×3 多方块（9 格共享一个方块实体）；对局结束在棋盘上方画胜负文字（按观看者视角：酒狐/主人/其他人不同文案），16 格内可见 |
| 妖姬/高小弟 | `client/AnimalDisguiseRenderer` + `AnimalDisguiseRenderMixin` | 把玩家画成动物假实体 |
| 假名/皮肤 | `network/DisguiseNameS2C`、`SkinClearS2C` | 客户端只负责显示，判定在服务端 |

## 5. 变声（客户端侧）

- 声音变调走 voicechat 的 `HeliumPitchShifter` 效果（`JiuhuVoice` 施加 1–5 级），客户端不需要额外渲染。
- `/xiaoyu jiuhu voice <1-5|off>` 可实时试听；档位存在服务端 `JiuhuRoleData.voiceLevel`，跨端同步。
- 变声只改音高，**不**改音色；要实现「换台词/换音色」需要另做，别在客户端塞音频文件。

## 6. 客户端 Mixin（`xiaoyu.client.mixins.json` 共 14 项）

| Mixin | 作用 |
| --- | --- |
| `JiuhuFoxRenderMixin` | 酒狐用 GeckoLib 假实体替代原版玩家模型 |
| `PossessingNotSpectatorClientMixin` / `SpectatorVisionWhilePossessingMixin` | 附身中不被当旁观者、不看全场身份 |
| `MarkedHighlightMixin` | 太渊标记的深绿框 |
| `NoShopWhilePossessingMixin` | 附身中禁开商店 |
| `BlockedActionMixin` / `ForceHiddenMixin` | 里世界/隐身期间屏蔽动作与名牌 |
| `InventoryPlayerGridMixin` | 继承 `LimitedHandledScreen<InventoryMenu>`，直接调用受保护的 `addRenderableWidget` 插入酒狐和太渊头像格子 |
| `AnimalDisguiseRenderMixin` | 动物形态渲染 |
| `TraitorHudRoleMixin` / `TraitorTimeRoleMixin` / `TraitorTrainHudMixin` | 倒戈者在 HUD、时间和列车界面的身份展示 |
| `TraitorSREClientMixin` / `TraitorNightVisionMixin` | 倒戈者的本能与夜视判定 |

`JiuhuEyeHeightMixin` 位于公共配置 `xiaoyu.mixins.json`，不计入客户端清单。

新增客户端 Mixin 必须有「事件/API 为什么做不到」的理由，且 `required: true` 下任何注入失败都会崩客户端——优先用事件。
