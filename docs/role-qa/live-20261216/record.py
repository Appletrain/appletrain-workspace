"""Write human-reviewed observations for the Host group. No verdict is inferred from file presence."""
from pathlib import Path
import json
here=Path(__file__).resolve().parent
rows=[]
def review(case,check,claim,action,skill,render,**views):
    name='pictures/'+case
    pairs=json.loads((here/(name+'.json')).read_text())
    for view,entry in views.items():
        status,detail=entry.split(' ',1)
        evidence='evidence.zip 内 pair_'+case+'/'+case+'/responses.jsonl' if view=='function' else name+'.jpg'
        rows.append(dict(case=case,check=check,claim=claim,action=action,skill=skill,render=render,real_input=True,visual_review=True,
                         reviewed_pairs=list(range(1,len(pairs)+1)),frame_index=name+'.json',evidence=evidence,view=view,status=status,detail=detail))
base='mods/star-rail-express/src/main/java/org/agmas/noellesroles/'
al=base+'game/roles/innocence/alchemist/AlchemistPlayerComponent.java'
hud=base+'client/hud/CommonClientHudRenderer.java:1395 registerSons'
review('live_R005_alchemy','R005-05.F01','四个配方按顺序循环，最后回到起始项','连续四次 Shift+G，每次读取 CurrentPotionIndex','starrailexpress:alchemist_switch_potion',al+':109 trySwitchPotion，'+hud,
    function='PASS tick 15449 至 15531 索引 0→1→2→3→0，背包保持为空。',
    first='NEEDS_REVIEW 2A 和 21A 出现右下配方栏，四次切换均在背面视角。',
    front='NEEDS_REVIEW 3A、17A、22A 可见本人正面，触发时未停在该视角。',
    rear='PASS 6A 至 16A 可见潜行、站起和配方文字变化，模型未持续卡在潜行姿势。',
    observer='NEEDS_REVIEW 6B、12B、14B 名牌短暂隐藏，未见配方文字。雨天远景不足以排除微小特效。',
    sync='NEEDS_REVIEW 双方显示的默认皮肤不同，角色是否另有伪装待复核。')
review('live_R005_gather','R005-04.F01','分两段潜行不累计，完整持续潜行获得一份材料','按住 Shift 380 tick，松开后另按 20 tick，再连续按 405 tick','潜行采药',al+':70 serverTick、:97 gatherMaterials，'+hud,
    function='PASS tick 16248、16279 均无材料，16699 出现 1 份。未据此判定首次到账精确到 400 tick。',
    rear='PASS 5A→6A→8A 完成下蹲与起身。12A→13A 起身后出现材料和行动栏反馈。',
    front='NEEDS_REVIEW 3A、15A 有站立模型，未覆盖采集中正面。',
    first='NEEDS_REVIEW 14A 可见材料图标，采集时使用背面镜头。',
    observer='PASS 6B、7B、9B、12B 可见潜行姿态与隐藏的名牌，8B、13B 起身后名牌恢复。',
    sync='PASS 6、7、9、12 对 A 下蹲、B 名牌隐藏，8、13 对起身并复原。仅核对姿态变化。')
for n,cost,outcome in [(2,99,'拒绝，保留金币与原料'),(3,100,'扣款并消耗一份原料，交付一份肾上腺素')]:
    review('live_R005_gather',f'R005-06.F{n:02}','持有一份材料，余额为'+str(cost)+'时制作应'+outcome,'通过正常潜行获取材料，预置余额后按 G','starrailexpress:alchemist_craft',al+':127 tryCraftPotion，'+hud,
           function='PASS '+('tick 16744→16758 余额保留 99，材料仍为 1，制作次数 0。' if n==2 else 'tick 16765→16776 余额 100→0，原料 1→0，肾上腺素 0→1，次数 0→1。'),
           rear='PASS '+('18A 显示红色拒绝提示。' if n==2 else '20A 显示制作提示，物品栏首格改变。'),
           observer='NEEDS_REVIEW 18B、20B 未见本人的交易文字，手部被名牌遮挡。')
review('live_R013_blank','R013-04.F01','空白便签不能贴上目标，不扣款或消耗','余额为 50，面向两格处 QaPeer 使用未写字的普通便签','随身专访标记',base+'mixin/roles/awesome_binglus/NoteMixin.java:30 onInteractLivingEntity，未写字分支 41–45',
    function='PASS tick 17138→17153 余额 50、便签 4，随后操作仍为 4。仅判拒绝扣费与消耗。',
    first='NEEDS_REVIEW 8A 到 13A 便签在手，空白物品使用后无新贴附可辨。目标背部近景需单独复核。',
    rear='NEEDS_REVIEW 17A、18A 可见空白编辑框。目标与本人同轴，无法判断附着位置。',
    front='BLOCKED 4A、14A、20A 近处陪测模型遮挡记者本人。',
    observer='BLOCKED B 与两位玩家同轴，无法区分前后两人的手部。')
def save():
    (here/'reviews.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
paths='mods/paths-role/src/main/java/org/agmas/pathsrole/'
wall=paths+'client/BarrierRenderer.java:39 render、:68 renderCylinder'
for n,cost,verdict,text in [(1,99,'PASS','余额保持 99，结界和冷却保持 0。'),(2,100,'FAIL','100→0，结界剩 233 tick，冷却剩 1193 tick。'),(3,200,'FAIL','200→100，结界剩 231 tick，冷却剩 1191 tick。')]:
    extra={}
    if n==1:
        extra.update(rear='PASS 6–10A 无红色边界，拒绝提示仍在。',observer='PASS 6–10B 未出现边界。')
    else:
        phases='8–11' if n==2 else '9–13'
        extra.update(first='PASS 视角切回第一人称后仍能看到半透明红色边界。',
            rear='PASS '+phases+' 对背面采样中本人可辨，周围出现红墙。',front='PASS 本人正面可见，后方红色边界在到期后消失。',
            observer='PASS '+phases+' 对 B 能看到红墙和局部红色粒子，后续边界消失。',
            sync='PASS 双方均由无墙变为有墙，再恢复到无墙。半径与逐 tick 延迟待查。')
    review('live_R241_cost'+str(cost),'R241-38.F1'+str(n),'余额 '+str(cost)+'，'+('按图鉴不应成功' if n<3 else '按图鉴应扣除 200 金币'),'设置余额后按 G，核对 s030、s033、s045','pathsrole:reimu_barrier',wall,
           function=verdict+' '+text,**extra)
review('live_R239_timer','R239-03.F11','成功触发 100 tick 后冷却归零','标记两格目标，再通过头像触发，等待至少 100 tick 重新读取','头像引爆',paths+'network/PacketHandler.java:266 handleKiraDetonate',
       function='FAIL s045 已剩 179 tick，s048 经过 112 tick 后还剩 70，s059 归零。',
       first='NEEDS_REVIEW 10–15A 背包覆盖目标，无法确定粒子开始帧。',
       observer='NEEDS_REVIEW 14–16B 前景目标消失并倒地，未看清独立粒子。',
       rear='NEEDS_REVIEW 19A 可见触发后的角色背影，动作瞬间处于背包界面。',front='NEEDS_REVIEW 18A 可见本人，触发中未处于该视角。')
free=base+'client/YouluFreeCamClient.java:36 enter、:56 tick、:74 setFixedOverride'
for mode in ['mouse','escape']:
    mouse=mode=='mouse'
    review('live_R183_'+mode,'R183-04.F1'+('1' if mouse else '2'),'退出游离相机且不产生冷却','空手进入技能，'+('按住使用键 8 tick 再等 8 tick，随后用 Esc 作对照' if mouse else '直接按 Esc 再关闭菜单'),'starrailexpress:youlu_freecam',free,
        function='FAIL s028 和 s042 均为 1，右键后仍在魂游。s046 Esc 后为 0，冷却为 0。仅判标准游戏使用键路径。' if mouse else 'PASS s028 为 1，s042 进入暂停界面时为 0，s046 关闭后仍为 0，冷却为 0。',
        front='FAIL '+('9A' if mouse else '11A')+' 视野被灰色脸部填满。',
        rear='FAIL '+('10A' if mouse else '12A')+' 从背面观察也只有面部贴图。',
        first='PASS 第一人称有灰度场景，Esc 打开菜单后恢复彩色，关闭后仍正常。',
        observer='PASS B 看到 A 站在原地，场景始终为彩色。',review='FAIL 第一人称与 F5 对照，复现镜头在本体头内。')
review('live_R183_physical','R183-04.F13','使用窗口按键启动魂游','通过 XTest 在 A 窗口送入 G、右键、F5，核对游戏输入是否生效','starrailexpress:youlu_freecam',free,
       function='BLOCKED s030 未进入魂游。G 有四项绑定，测试窗口收到事件不代表能力触发。',review='NEEDS_REVIEW 7–13A 未进入灰度，窗口 F5 未得到可验证的镜头变化。后续右键不能据此裁决。')
review('live_R183_mixed','R183-04.F14','图鉴和游戏中取消魂游的操作一致','用游戏按键启动并检查状态，窗口鼠标右键后再按 Esc','starrailexpress:youlu_freecam',free,
       function='FAIL s031 已激活且提示 ESC 取消。s032 窗口右键后 s033、s039 仍为 1。s042 Esc 后为 0。图鉴和游戏提示冲突，不能单凭 XTest 认定底层事件已被消费。',
       first='PASS 8A 正常彩色，9–16A 灰度，17–18A 菜单和场景恢复彩色。',observer='PASS 9–16B 本体仍在场，B 不显示灰度。',review='NEEDS_REVIEW 右键后仍为灰度。三个窗口 F5 未进入可核验的魂游正背镜头。')
fox='mods/xiaoyu/src/main/java/net/xiaoyu/addon/client/JiuhuFoxRenderSupport.java:127 render、:150 姿态复制'
review('live_R271_model','R271-S.F11','本人狐狸模型加载并在换职后清除','潜行，跳起，打开背包，回到场景后改为平民','酒狐外形',fox,
       function='NEEDS_REVIEW s037 角色为酒狐，s052 变平民。改职仅作清理前置，未测投喂。',rear='PASS 6–9A 金色长发及尾部可见，22A 变回橙发默认模型。',front='PASS 5A、10–13A、17A 可见耳朵与脸，21A 已恢复默认模型。',first='NEEDS_REVIEW 4A、19A 可见前方与手部，无法核实头骨各部分遮罩。',observer='NEEDS_REVIEW 5–18B 远处 A 接近默认皮肤，需要近距离对照。',sync='NEEDS_REVIEW 同一时段 A 与 B 所见头部配色和轮廓不同，需核对阵营可见性。')
yao='mods/xiaoyu/src/main/java/net/xiaoyu/addon/mixin/client/AnimalDisguiseRenderMixin.java:59 xiaoyu$renderAsAnimal'
review('live_R273_human','R273-03.F11','头像指向真实平民，变形施加限制，到期恢复','选择 AuditObserver，记录限制，再等 405 tick','妖姬变形',yao,
       function='PASS s035 提示变猪，目标禁用剩 408，s041 余 325，s053 三项全清。仅判状态和到期清理。',first='PASS 6A 人形，9–14A 出现粉色猪形，18A 恢复人形。',front='NEEDS_REVIEW 15A 和 19A 可见本人正面，未观察到专用施法动作。',rear='NEEDS_REVIEW 16A 视线与目标重叠。',target='BLOCKED 9–16B 始终处于第一人称，21B 背面已是清场，需目标主动切镜头。',observer='NEEDS_REVIEW B 是被变形者，未覆盖无关第三人。',review='NEEDS_REVIEW A 侧替换与恢复可见，未凭 B 第一人称判断目标自身外观。')
bing='mods/bing/src/main/java/com/bjs/rolepack/role/BingSuikaRole.java:346 restore、:488 handleSkillBig'
for suffix,step in [('first','s032'),('last','s029')]:
    review('live_R254_x12_'+suffix,'X12.K0'+('1' if suffix=='first' else '2'),'本人和蚁人先后施放后复核尺寸','B 使用窗口 G','两种变大',bing,
       function='BLOCKED '+step+' B 送入 G，未证实蚁人触发。A 到 s056 始终为 2，s069 清场为 1。s028 为捕获起点，基准应取 s016。未约定大形态自行到时恢复。',observer='NEEDS_REVIEW 5B 到 9B A 放大，21B 仍高大。未见可区分的叠加。',sync='BLOCKED B 的自身倍率为 1 符合蚁人不作用自己的设定，仍缺 A 受其影响的证据。',review='NEEDS_REVIEW 前后对照显示 A 变大并持续，单从画面无法区分加成来源。')
review('live_R244_employee_near','R244-05.F11','员工在场时本人显示伪装职业且普通输入使用该职业','B 为安德森员工，A 以机器人入局，开背包后按 G','潜伏伪装','mods/qihai/src/main/java/io/qihai/role/AndersonLurkingDisguiseHandler.java:475 applyDisguiseAfterAssign',
  function='PASS s012 已是 habitrain_core:mike，s016 员工在场，s045 获得代码修改余额不足 400 的提示。另两次伪装为监视者和会计。未验证激活及接替指挥。',first='PASS 9–10A 屏幕出现 Mike 报幕，7A 之前仍可见普通场景。',observer='NEEDS_REVIEW 9–18B 可见正常人形，未见发光边框。缺阳性发光对照。',front='BLOCKED 11A 前景员工遮住镜头。',rear='NEEDS_REVIEW 12–13A 身体局部受报幕覆盖。',review='NEEDS_REVIEW B 未见 A 的身份报幕，无法排除其他信息渠道。')
review('live_R273_target_cam','R273-03.F12','被变形的 B 自身正背面与施法者所见动物一致','A 点击 B 的头像，B 切背面、正面、第一人称并按 E','妖姬变形',yao,
   function='PASS s033 变猪，B 输入 E 后第 13–14 对未弹背包，仅核对这次变形期间按键。',first='PASS 7A 人形，9–14A 猪，18A 恢复人形。',target='PASS 10B、11B 的视角元数据分别为背面、正面，均出现猪模型。12B 切回第一人称时仍见自身猪形，是否为视角过渡待核。',sync='PASS 10、11 对 A 与 B 均为粉色猪模型。',observer='NEEDS_REVIEW B 属于技能目标，缺第三名无关玩家。',review='NEEDS_REVIEW 13B 后第一人称无遮挡。A 继承了 M05 的 1.0763 倍率，此处未判尺寸。')
for order in ['ab','ba']:
    ab=order=='ab'
    review('live_R254_stack_'+order,'X12.F0'+('1' if ab else '2'),'双方增益同时生效期间，交换顺序记录两人的倍率','A 萃香、B 蚁人，'+('A 先按 G，B 后按' if ab else 'B 先按 G，A 后按')+'，再将 A 转为平民','萃香与蚁人',bing,
           function='NEEDS_REVIEW '+('s028→s031→s033 为 1→2→2.35，s045 仍 2.35。' if ab else 's028→s030→s033 为 1→1.35→2，s045 仍 2。')+'B 始终为 1，换职 s057 回到 1。叠加规则未约定，次序影响结果已复现。',
           observer='PASS 5B 正常，10–17B 放大，19B 转职后恢复普通高度。仅判大形态存在和清理。',rear='NEEDS_REVIEW 13A、17A 可见本人背面，透视不足以判断倍率。',front='NEEDS_REVIEW 12A、16A 有本人正面，未按屏幕高度推断叠加。',sync='NEEDS_REVIEW 两端均显示大形态，叠加数值需结合客户端实体倍率。',review='NEEDS_REVIEW 对照已看，两种次序后 B 所见大小有差异。')
se='mods/star-rail-express/src/main/java/pro/fazeclan/river/stupid_express/constants/SEModifiers.java:227 assignModifierComponents'
for m,detail,obs in [
('04','s016、s030、s045 均为 1，s030 含 tiny。','9–11B 蹲起时身体高度变化，起身无持久缩小。'),
('05','s016 为 1，s030 为 1.0763，s045 标记为空仍为 1.0763，s059 清场未恢复。','第 9–11 对蹲起正常，7.63% 余量不能靠缩略图确认。'),
('39','s016 携带上轮的 1.0763，s030 为 0.721121，s045 回到 1.0763。符合相对乘以 0.67。','8–14B 模型缩小，15B 恢复。13A 有前景遮挡。'),
('60','整体倍率继承 1.0763。肢体放大与整体倍率应分开。','10–11B 上身宽度变化伴随下蹲，无法确定单个部件的变化。'),
('09','s030 有 jeb_，s055 已移除。整体倍率继承 1.0763。','7–14B 变成橙发，15–17B 又变成红黑衣服，18B 恢复。9–11A 狐狸被普通模型替换，18A 狐狸恢复。')]:
    review('live_R271_modifier_'+m+'_near','M'+m+'.F11','酒狐在修饰符加入和移除后正确更新模型','在独立世界用 changeModifier 加入并移除，期间潜行并切换三个视角','酒狐与 M'+m,fox+'，'+se,
       function='NEEDS_REVIEW 管理命令布置，未验证自然抽取。'+detail,observer='NEEDS_REVIEW '+obs,front='BLOCKED 5A、13A 前景 B 过近，遮住正面主体。',rear='NEEDS_REVIEW '+('6A 狐狸，9–11A 普通人形，18A 狐狸恢复。' if m=='09' else '6A、9–11A 可见狐尾与耳部，未单独测量骨骼比例。'),review='NEEDS_REVIEW '+obs)
ms=json.loads((here/'modifier-source.json').read_text())
for m,status,vis in [
 ('04','FAIL s028=1，s031 与 s035 有 tiny 却仍为 1，s047 移除后为 1。','5、6 对与 13、14 对相同，B 未见站立模型矮化。'),
 ('05','FAIL s031 已有 tall 并增至 1.0763，s047 标记为空，s050 转会计，s064 清场，均未回到 1。','5B 与 12B 对比略有增高，16–18B 仍无明显回落。'),
 ('39','PASS s028=1，s031 与 s035 为 0.67，s047 与 s050 已恢复 1。仅判断此路径的尺寸，未测一格通行。','7–13B 明显矮化，14B 后恢复。'),
 ('60','NEEDS_REVIEW s031 有 gigantism，整体倍率仍为 1。缺指定肢体缩放读数。','8–13B 手臂疑似变宽，分辨率不足以测量。')]:
    key='M'+m
    review('live_R031_control_'+m,key+'.F12','平民以正常尺寸进入，获得'+ms[key]['name']+'后改变外观，移除后恢复','changeModifier 加入，按 Shift，移除并改职会计',ms[key]['name'],ms[key]['source'],
       function=status,observer=('PASS ' if m=='39' else 'NEEDS_REVIEW ')+vis,review='NEEDS_REVIEW '+vis,
       rear='NEEDS_REVIEW 背影和蹲起可见，镜头追随本人，未依靠该视角量化比例。',front='NEEDS_REVIEW 5A 正常人形，持续期能看到正面，未量化肢体尺寸。')
review('live_R254_cleanup','X12.F03','叠有其他来源的体型修饰时，巨大化与转职后的实际倍率','上一组高大标记已移除但属性仍在，A 使用 G，然后转平民','萃香变大',bing,
       function='NEEDS_REVIEW s028=1.0763，s031=2，s043 和 s057 已回到 1。未保留历史残值。',observer='PASS 8–11B 模型变高大，12–16B 恢复。',review='NEEDS_REVIEW 画面符合倍率变化，起始值异常来自先前的 M05。')
for i in range(1,4):
    c=f'C0{i}'
    hint=json.loads((here/'source/review.json').read_text())[c][0]
    review('live_R271_wardrobe',c+'.F01','在测试账号进入外观选择并确认装备状态','N 打开外观入口，再用 E 核实可操作项','外观前置',hint,
           function='BLOCKED s030、s031 为语音引导页，s037 为局内受限背包。没有可核验的已解锁装扮，未操作解锁或付款。',first='BLOCKED 7–10A 为引导界面，12–13A 只有受限背包。',review='NEEDS_REVIEW 5A、15A 可见狐耳，6A、16A 可见尾部。B 在局中是普通玩家视角，未确认佩戴任何指定帽饰。')
save()
