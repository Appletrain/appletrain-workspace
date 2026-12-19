"""Recheck only individually reviewed active rounds of batch C, using saved local transcripts."""
from pathlib import Path
import json,zipfile,hashlib
base=Path(__file__).resolve().parent
z=zipfile.ZipFile(base/'evidence.zip')
cases={x['case']:x for x in json.loads(z.read('index.json'))}
skills=json.loads((base/'source/skills.json').read_text())
index=json.loads((base/'source/index.json').read_text())
out=[]
def case(i):
    global rid,cid,member,req,res,body,a,b,c,render,skill
    rid=f'R{i:03d}'
    cid='probe_'+rid+('_group' if i in (194,196,226,245,246,248,249) else '')
    x=cases[cid]
    member=x['path']+'responses.jsonl'
    body=z.read(member)
    req={v['id']:v for v in map(json.loads,z.read(x['path']+'requests.jsonl').splitlines())}
    res={v['id']:v['result'] for v in map(json.loads,body.splitlines()) if 'result' in v}
    a,b,c=(res[k]['data'] for k in ['s008','s013','s019'])
    assert all(v["role"]==json.loads((base/"source/catalog.json").read_text())[rid]["role"] and v['round_phase']=='ACTIVE' and 'self' in v['alive'] for v in (a,b,c)), (i, x['role'],a['role'],a['alive'],a['round_phase'])
    s=next((r for r in skills if r['rid']==rid and (i!=243 or 'summon' in r['skill'])),None)
    skill=s['skill'] if s else ''
    render=' / '.join([s['source']]+s['handler']) if s else ' / '.join(t for t in index[rid] if '机制' in t)
def check(n,claim,detail,repeat=False,status='PASS'):
    k=f'{rid}-{n:02d}'
    seq=['s008','s011','s013']+(['s017','s019'] if repeat else [])
    for step in seq:
        if step in ('s011','s017'):
            assert req[step]['method']=='input.tap' and req[step]['params']['args']=={'keys':['G']}
    assert k+'.01' in (base/'roles'/(rid+'.md')).read_text()
    code=k+'.F'+str(41+sum(o['check'].startswith(k+'.F') for o in out))
    out.append(dict(check=code,case=cid,view='function',claim=claim,detail=cid+' · '+detail,
        action='s008 读状态，s011 按 G，s013 复读'+('，s017 再按 G，s019 复读' if repeat else ''),
        steps=seq,ticks=[res[s]['tick'] for s in seq],evidence='evidence.zip 内 '+member,
        transcript_sha256=hashlib.sha256(body).hexdigest(),real_input=True,visual_review=False,
        reviewed_probe=True,status=status,skill=skill,render=render))
def cd(r):return r['cooldowns']['role']
def effect(r,name,amp):
    return next(e['duration'] for e in r['mob_effects'] if e['id']==name and e['amplifier']==amp)
for i,n,claim,message in [
 (181,6,'能量 0 不能进行消耗 40 的突袭','需要 40 SAN'),
 (185,5,'未选存活取材目标时不能缝制替身','选择一名存活的取材目标'),
 (189,4,'未找到 6 格内有效目标时拒绝代码修改','未找到有效目标'),
 (194,5,'没有存活魅惑玩家时不能馈赠','没有存活的魅惑玩家'),
 (196,4,'半径 5 格内无人时不进入传染冷却','周围5格内没有可影响的玩家'),
 (209,2,'未瞄准 3 格内玩家时不触发吞噬冷却','没有可吞噬的目标'),
 (210,5,'未瞄准 3 格内目标时拒绝初拥','没有有效目标'),
 (221,2,'没有 3 格内可见目标时不启动标记冷却','当前没有标记目标'),
 (223,1,'无可更换目标时即使余额足够也不应扣费','没有可重选的目标'),
 (226,1,'持有空白契约时未签署不能显示有效订单','没有有效契约'),
 (234,6,'未瞄准地雷时拒绝遥控引爆','准星没有对准地雷'),
 (243,11,'无四级员工卡时拒绝召唤猎鹰','需要持有至少 4 级员工卡')]:
    case(i)
    assert message in b['actionbar'] and cd(a)==cd(b)==0
    d='行动栏为“'+b['actionbar'].replace('§c','').replace('§7','').replace('§d','')+'”，角色冷却仍为 0。'
    if i==223:
        assert a['coins']==b['coins']==100
        d+='余额保持 100。'
    if i in (189,196,209,210,221):
        import math
        nearest=min(math.dist(p,b['position']) for name,p in b['positions'].items() if name!='self')
        assert nearest>6
        d+=f'最近其他玩家 {nearest:g} 格。'
    if i==181:
        assert a['position']==b['position']
        d+='坐标不变。'
    if i==243:assert not a['item_counts']
    check(n,claim,d)
for i,n,name in [(217,1,'开灯'),(245,4,'猎鹰协议'),(246,6,'剑载核心'),(248,7,'高效骇入'),(249,6,'雷暴封锁'),(255,3,'制酒')]:
    case(i)
    expect={217:1200,255:1800}.get(i,2400)
    assert cd(a)==0 and expect-20<cd(b)<=expect and 0<cd(c)<cd(b) and '技能冷却中' in c['actionbar']
    check(n,name+'成功后立即重按应被冷却拒绝',f'角色冷却 0→{cd(b)}→{cd(c)} tick；重按反馈“{c["actionbar"]}”，未重置。只判冷却中拒绝。',True)
    if i in (245,246):
        assert effect(b,'minecraft:speed',0)>0 and not a['mob_effects']
        check(4 if i==245 else 7,name+'启动时获得速度 I','施放前无药水状态，s013 新增 speed，amplifier=0、余 39 tick。未按单次效果剩余值推算技能总时长。')
    if i==249:
        assert effect(b,'minecraft:slowness',1)==91 and not a['mob_effects']
        check(7,'雷暴封锁蓄力开始时获得缓慢','施放前无效果，s013 缓慢 II 余 91 tick。未评定蓄力完成。')
    if i==217:
        assert effect(b,'minecraft:night_vision',0)==593 and not a['mob_effects']
        check(2,'激活时本人获得夜视','无初始效果，s013 夜视余 593 tick；灯具提示为 0 盏，未由此判断开灯。')
    if i==255:
        assert not a['item_counts'] and b['item_counts']==c['item_counts']=={'noellesroles:dream_wine':1}
        check(3,'G 酿出一瓶酒且冷却重按不会增加','物品计数从空变为 dream_wine ×1，再按后仍为 1。',True)
case(264)
assert '开始录制' in b['actionbar'] and '录制完成' in c['actionbar']
check(3,'第二次 G 能提前结束录制进入待回放状态','s013 提示开始录制并允许提前结束，s019 提示录制完成，可按 G 开始回放。未判轨迹内容。',True)
case(265)
assert b['position'][2]>0 and '快速滑行冷却中' in c['actionbar']
check(4,'起步朝向前方且冷却内不能再次起步',f'Z 从 0 到 {b["position"][2]:.3f}，重按提示“{c["actionbar"]}”。仅核方向与拒绝，不将惯性滑行总位移等同瞬时突进。',True)
p=base/'judged-c.jsonl'
p.with_suffix('.tmp').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in out))
p.with_suffix('.tmp').replace(p)
print(len(out))
