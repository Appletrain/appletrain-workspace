# 第三人称与多人表现

本轮逐图复核了 104 份双端接触表和 261 份四帧筛查。下表中的编号可回到原始断言、角色报告和实现位置。示例反映列出的条件，不能据此推断所有外观和阵营。A 的 F5 使用测试桥切换游戏摄像机，B 为独立渲染进程。

## 复核结论

| 范围 | 看见的现象 | 边界与证据 |
| --- | --- | --- |
| 骨骼和模型 | [酒狐](roles/R271.md)正面可见狐耳，背面可见长发和尾部，蹲起后仍显示，转平民恢复基础模型。 | [动作与转职](pictures/live_R271_model.jpg)显示部分姿态。尚无角色完成所有动作、打断、坐骑、重连和饰品的动画验收。 |
| 可见性随身份变化 | 酒狐的 B 端第 2 对仍在旁观，能看到狐狸与名牌，切平民后第 4 对显示人形。Jeb_ 生效时 A 的狐狸也被替换，移除后恢复。 | [酒狐与 Jeb_](pictures/live_R271_modifier_09_near.jpg)及[观察者状态](pictures/live_R271_modifier_09_near.json)。职业同步会按接收方过滤，不能凭 A、B 皮肤不同就判同步异常。这里也未证明每 5 秒双方必须抽到同一皮肤。 |
| 动物替身 | [妖姬](roles/R273.md)把 B 变成猪时，第 10、11 对双方同时出现粉色猪形。B 分别处于背面和正面。第 12 对切回第一人称时仍可见猪身，随后清空。 | [真实目标](pictures/live_R273_target_cam.jpg)与[先前的猫形](pictures/live_R273_animal.jpg)。切镜头过渡待高帧率复核，未验证两名妖姬同时作用。 |
| 全身或单部位缩放 | 蚁人、两种萃香有明显体型变化。侏儒在平民上到 0.67，移除后回 1。巨化对原版玩家模型指定部件生效，酒狐近景 B 端可见画面右侧手臂增宽。 | [侏儒](pictures/live_R031_control_39.jpg)、[巨化](pictures/live_R271_modifier_60_near.jpg)、[实现与步骤](modifier-runs.json)。头饰、命中范围和逐骨比例未验完。 |
| 叠加顺序 | A 是萃香，B 是蚁人。[A 先施放](pictures/live_R254_stack_ab.jpg)时为 1 → 2 → 2.35，[B 先施放](pictures/live_R254_stack_ba.jpg)时为 1 → 1.35 → 2。两组 B 都是 1，A 转职回 1。 | 相同距离和角色，A 的 s028、s030 或 s031、s033、s045、s057 为对照。B 的 G 见[按键记录](actions.jsonl)。BingSuikaRole.restore 第 346 行清除其他属性来源的风险需设计确认。 |
| 动作和粒子 | [药剂师](pictures/live_R005_gather.jpg)有潜行和起身，[静默猎手](pictures/live_R266_dash2.jpg)有横向移动与白雾，[皮革噶的](pictures/live_R096_frenzy.jpg)有向两侧扩散的浅云，[小町](pictures/live_R125_edges.jpg)有冲刺与爆炸粒子。 | 采样能确认动作或粒子。没有依据排除更短的骨骼动画。 |
| 世界空间表现 | [均衡的巫女](pictures/live_R241_cost100.jpg)在两端显示红墙，结束时消失。[幽露](pictures/live_R183_fog.jpg)放烟前 A 灰度，放烟后 B 大幅变暗。[布谷鸟](pictures/live_R040_redo.jpg)脚边出现蛋。 | 画面存在不能证明付费、范围、时长合格。 |
| 私有反馈 | [葬仪](pictures/live_R116_redo.jpg)切换文字、[范海辛](pictures/live_R211_mark.jpg)棕色轮廓、[监守者](pictures/live_R216_echo.jpg)目标隐藏和边线均未同步给对应 B。女仆咲夜在 B 可见全局标题，但没有 A 的进度条。 | 分别见 R116-04.01、R211-06.01、R216-06.02、R105-04.01。优先保持目标与资源信息私有。 |
| 隐身与身份 | [幽灵对平民](pictures/live_R132_redo.jpg)和[对同阵营](pictures/live_R132_ally.jpg)隐身时本人模型及姓名不可见，[梦境杀手](pictures/live_R052_redo.jpg)的平民复测也未出现无身份 B 首轮看到的名牌。 | [图帕](pictures/live_R276_target_near.jpg)绑定真实 B，未转化就恢复实体，属于已确认的提前显形。未证明职业文字也泄露，尚缺第三名无关观察者。 |
| 遮挡与异常 | [幽露](pictures/live_R183_escape.jpg)在魂游时两面 F5 均只见头部贴图。矮小未使人物变矮，高大移除后残留。 | [缺陷 004、007、008](issues.md)。近处 B 挡住 A 的正面、名牌盖住动作以及天气遮挡单列为取证限制。 |

## 无外部表现的判定

没有完成全视角、全过程排除的技能，能确认为完全没有任何外部表现的数量为 **0 项已证实，实际总数未知**。下列为五种处理口径，不能相加当作无表现技能数。

1. 按设计隐藏的内容可核对幽灵、梦境杀手及私有目标描边，隐身本身就是外部状态变化。
2. 配方、模式和资源等本人信息无需另向全场广播。药剂师切换以及葬仪模式仍可能有普通动作。
3. 已有实现异常包括幽露镜头与两个尺寸修饰符。图帕问题发生在可见状态解除时机。
4. 目前没有证据足以单独认定某个技能必须新增第三人称动画。短暂未采到、目标未入镜、无音频或前置未成均不能下此结论。
5. 可选反馈优先考虑接受者护盾提示、施法者落点和作用区预览、采集完成动作。具体优先级见[建议](suggestions.json)。

## 复用边界

- 把渲染层的可见性判断统一到带观察者参数的公共检查。可对照 [BackSkinLayer](../../../mods/habitrain-lottery/src/main/java/com/habitrain/lottery/client/render/BackSkinLayer.java#L36)、[HatPlayerLayer](../../../mods/habitrain-skins/src/main/java/com/mike/habitrainskins/client/hat/HatPlayerLayer.java#L68)、[HatRenderLayer](../../../mods/pifu-mod/src/main/java/com/pifu/client/render/HatRenderLayer.java#L80)。外观和职业数据分别授权。
- [JiuhuFoxRenderSupport](../../../mods/xiaoyu/src/main/java/net/xiaoyu/addon/client/JiuhuFoxRenderSupport.java#L127) 的相机分支、动作复制和坐姿补偿，以及 [AnimalDisguiseRenderMixin](../../../mods/xiaoyu/src/main/java/net/xiaoyu/addon/mixin/client/AnimalDisguiseRenderMixin.java#L59) 的替换成功再取消原绘制，可供其他模型复用。
- 为体型建立按来源添加和移除的公共约定，分别记录人物属性、碰撞盒、客户端模型与饰品附着。先解决高大残留及萃香叠加顺序，再扩大组合测试。
