"""Curated reproductions. Each item is one defect even if several assertions failed."""
from pathlib import Path
import json
here=Path(__file__).resolve().parent
nr='mods/star-rail-express/src/main/java/org/agmas/noellesroles/'
paths='mods/paths-role/src/main/java/org/agmas/pathsrole/'
defects=[]
def add(level,mod,name,steps,expected,actual,evidence,location,reason,fix,retest):
    defects.append([f'AT-LIVE-{len(defects)+1:03d}',level,mod,name,steps,expected,actual,'pictures/'+evidence+'.jpg',location,reason,fix,retest])
add('P2','paths-role','R239 吉良吉影','空手标记两格处的 QaPeer，在背包用左右键操作目标头像。检查首次生效和至少 100 tick 后的状态。','中文图鉴约定 5 秒，100 tick 后冷却应已结束。','Solo s052 剩 191。双端 s045 剩 179，s048 再过 112 tick 仍剩 70，s059 恢复为零。','live_R239_timer',paths+'network/PacketHandler.java:266 handleKiraDetonate','单体路径传入 200。第 376 行批量路径也为 200，仅静态核查。','确认设计后统一使用冷却常量，覆盖 99、100、101 tick 和批量路径。','双端与单端均复现，未修复。')
add('P2','paths-role','R241 均衡的巫女','独立起局，分别预置 99、100、200 金币后按 G。对比 s030、s033 及 s045。','大结界消耗 200 金币，低于 200 时应拒绝。','99 被拒。100 成功且余额为 0。200 成功且余额为 100。成功两局均有双端红墙，结束消失。','live_R241_cost100',paths+'game/roles/paths/equilibrium/reimu/ReimuPlayerComponent.java:307 activateBarrier','第 53 行 BARRIER_COST 为 100，第 316 和 320 行据此检查和扣款。','确定定价并统一图鉴、消息和实现。另核文案半径 24 与代码 35 的边界。','单端及双端三档复现，未修复。')
add('P1','tulpa-addon','R276 图帕','A 是图帕，B 是 3 格内的平民。A 用 G 绑定 B，B 不使用信件。','转化前图帕保持隐身。','s031 已绑定且仍隐身。s033、s045 角色未变，Transformed 为 0，隐身已消失。第 11 对起 A 的手及 B 眼中的 A 均可见。','live_R276_target_near','mods/tulpa-addon/src/main/java/org/agmas/tulpa/cca/TulpaPlayerComponent.java:145 serverTick','wantInvisible 同时要求未绑定和未转化。每 20 tick 检查时会在绑定后移除自身隐身。','按最终设计校正结束条件，保留其他来源的隐身，再测用信、死亡、退服与转职。','Solo、假人绑定及真实 B 目标均复现。未判碰撞和无关第三人可见性。')
add('P2','star-rail-express','R183 幽露 · F5 视野','在第一人称启动魂游，依次切正面、背面再回第一人称。对照直接 Esc 退出。','魂游应能观察场景，视线不被本体完全遮挡。','A 在两个第三人称视角只见贴满屏幕的灰色眼睛，第一人称仍能看见场景。B 正常看到站立本体。','live_R183_escape',nr+'client/YouluFreeCamClient.java:36 enter、:74 tick','镜头从本人眼睛起算，固定视点后 F5 仍渲染本体，画面与摄像机落入头部相符。','魂游期间单独处理本地本体遮挡或锁定第一人称，退出后恢复原视角。','两版测试桥均复现。观察端未发生遮挡。')
add('P2','star-rail-express','R125 小野冢小町','在空场同高放置多个平民。正前、侧方各距 2 格，另测 2.5 和 2.51 格。按 G 后对照 s032 和 s036。','图鉴写震飞周围 2.5 格玩家，未列正前方例外。','正前 2、2.5 格未动。侧面 2 格到 3.097，侧面 2.5 格到 3.597。2.51 格侧面或后方也受影响，3.5 格未动。','live_R125_edges',nr+'content/item/BowenBadgeItem.java:45 fowardAndKnockbackPlayerNearby','第 53–60 行取扩张盒并排除正前碰撞盒。中心距与实体边界口径也不同。','先确认前方豁免与半径定义。若按中心距，做半径过滤，按设计标明方向例外。','两组假人对照与 B 独立实体坐标复核，判方向差异。距离口径待设计确认。')
add('P2','star-rail-express','R183 幽露 · 取消操作','第一人称空手用技能进入魂游，按使用键或鼠标右键，最后按 Esc。','图鉴和简述均列出右键退出且不进冷却。','提示为 ESC 取消。s031 已激活，s033、s039 仍在魂游，s042 Esc 后退出。','live_R183_mixed',nr+'client/YouluFreeCamClient.java:65 tick','取消包在打开界面时发送。使用键按住 2 和 8 tick 也未退出。窗口事件有投递记录，未单独验证鼠标回调。','统一图鉴与按键，若保留右键则处理使用键并避免与物品交互冲突。','标准使用键、窗口投递及 Esc 对照。按图鉴与实际提示冲突定级。')
se='mods/star-rail-express/src/main/java/pro/fazeclan/river/stupid_express/constants/SEModifiers.java:'
add('P2','star-rail-express','M04 矮小 · R031 平民、R271 酒狐','基线倍率 1，使用 changeModifier 加入 stupid_express:tiny，潜行后起身再移除。','人物应变矮，源码定义 -0.15。','平民 s028 为 1，s031 和 s035 标记生效却仍为 1，s047 移除后也是 1。酒狐对应 s030 也为 1。','live_R031_control_04',se+'241 assignModifierComponents','分支删除旧的 TINY_MODIFIER 后没有重新添加。','赋予时应用本修饰符的属性增量，补齐移除和互斥切换测试。','管理命令路径双角色复现，未验证随机分配。')
add('P2','star-rail-express','M05 高大 · R031 平民、R271 酒狐','基线 1，使用 changeModifier 加入并移除 stupid_express:tall。平民转会计并清场。','标记移除后倍率应恢复为原有值。','s031 为 1.0763，s047 标记已清、s050 已转职、s064 已清场仍为 1.0763。酒狐 s045、s059 同样残留，后续侏儒以 1.0763 起步。','live_R031_control_05',se+'253 assignModifierComponents','使用永久属性修饰，移除回调 101–108 没有对称移除高大。','在移除事件和局间清理时只删除所属 ID，勿删除其他来源的体型加成。','管理命令路径双角色复现。测试清场不等同正常局末，重登和自然局末待验。')
def save():
    (here/'defects.json').write_text(json.dumps(defects,ensure_ascii=False,indent=2)+'\n')
    lines=['# 实机缺陷与复测','按根因归并。P1 表示身份或核心机制受到明显影响，P2 表示功能、参数或画面与约定不符。以下问题均未改业务源码。']
    for key,level,mod,name,steps,expected,actual,cid,where,cause,fix,status in defects:
        cid=Path(cid).stem
        path,line=where.split(':',1)
        line=line.split()[0]
        lines += [f'## {key} · {level} · {mod} · {name}',f'**复现**　{steps}',f'**预期**　{expected}',f'**实测**　{actual}',f'**定位**　[{where}](../../../{path}#L{line})。{cause}',f'**建议**　{fix}',f'**复测**　{status}',f'[双端采样](pictures/{cid}.jpg) · [配对帧索引](pictures/{cid}.json) · [请求、响应和日志](evidence.zip) 中的 `pair_{cid}/{cid}/`。']
        refs=[]
        for i,pair in enumerate(json.loads((here/'pictures'/(cid+'.json')).read_text()),1):
            for who,frame in zip('AB',pair):
                name='originals/pair/'+frame['file']
                if (here/name).is_file():refs.append(f'[{i}{who} 原帧]({name})')
        if refs:lines.append(' · '.join(refs))
    (here/'issues.md').write_text('\n\n'.join(lines)+'\n')
save()
