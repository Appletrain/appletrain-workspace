"""Build second-pass cases with a human client occupying the specified role in the test world."""
from pathlib import Path
import json,sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'scenarios'))
from generate import Scenario
CIV='starrailexpress:civilian'
KILL='starrailexpress:killer'
def actor(sc,role=CIV):
    sc.add('round.assign',actor='AuditObserver',role=role)
    sc.add('round.skip_safe')
    sc.wait(6)
    sc.read()
    sc.check('bot_states.AuditObserver.role',role)
    sc.check('bot_states.AuditObserver.game_mode','adventure')
    sc.check('round_phase','ACTIVE')
def remake(old,tag='redo',role=CIV,near=False,replace=False):
    orig,=(here/'scenarios').glob('*/live_'+old+'.json')
    c=json.loads(orig.read_text())
    rid=old.split('_')[0]
    spec=[(b['actor'],b['pos'],CIV) for b in c['bots'] if not replace]
    spec+=[('QaEast',[15,-60,3],CIV),('QaWest',[-15,-60,3],CIV)]
    sc=Scenario(rid,tag+('_near' if near else ''),spec)
    actor(sc,role)
    byid={}
    for s in c['steps']:
        if s['id'] in [a['id'] for a in c['setup']]:continue
        method=s['method'];args=s['params']['args']
        if replace and method=='bot.move':continue
        if method.startswith('capture.') and 'clip_id' in args:args['clip_id']=sc.cid
        sc.add(method,**args)
        byid[s['id']]=sc.step
    for a in c['assertions']:
        if a.get('step_id') not in byid:continue
        a['step_id']=byid[a['step_id']]
        if replace:a['field']=a['field'].replace('QaPeer','AuditObserver')
        sc.case['assertions'].append(a)
    sc.save()
for original in ['R027_candle','R040_egg','R132_cancel','R240_fly','R247_still','R254_big','R052_brew','R201_boundary']:
    remake(original)
remake('R132_cancel','ally',KILL)
remake('R190_mime','target',near=True,replace=True)
remake('R187_still','target',near=True,replace=True)
sc=Scenario('R276','target_near',[('QaEast',[9,-60,0],CIV),('QaWest',[-9,-60,0],CIV)])
actor(sc)
sc.shots('before')
sc.clip()
sc.read()
sc.check('entity_flags.invisible',True)
sc.cam('first')
sc.tap('G')
sc.wait(30)
sc.read()
sc.check('role_data.tulpa_comp.BoundPlayer',True,'exists')
sc.check('entity_flags.invisible',True)
sc.shots('bound')
sc.end_clip()
sc.wait(42)
sc.read()
sc.check('entity_flags.invisible',True)
sc.shots('late')
sc.save()
for money in (99,100,200):
    sc=Scenario('R241','cost'+str(money),[('QaOne',[24.5,-60,0],CIV),('QaTwo',[35,-60,0],CIV),('QaThree',[-35.5,-60,0],CIV)])
    actor(sc)
    sc.shots('before')
    sc.clip()
    sc.add('state.set',actor='self',coins=money)
    sc.read()
    sc.check('coins',money)
    sc.tap('G')
    sc.check('coins',money if money<200 else 0)
    key='role_data.sparse_slots.slots.pathsrole:reimu_player.sync.BarrierActive'
    sc.check(key,0,'eq' if money<200 else 'gt')
    sc.shots('during')
    sc.end_clip()
    sc.wait(245 if money>=100 else 6)
    sc.read()
    sc.check(key,0)
    sc.shots('late')
    sc.save()
sc=Scenario('R239','timer',[('QaPeer',[0,-60,2],CIV),('QaEast',[9,-60,0],CIV),('QaWest',[-9,-60,0],CIV)])
actor(sc)
sc.shots('before')
sc.cam('first')
sc.add('state.set',actor='self',slot=8,coins=200)
sc.wait(4)
sc.read()
sc.add('item.use',hand='main',target='QaPeer')
sc.wait(5)
sc.read()
sc.clip()
sc.add('ui.open',screen='inventory')
sc.wait(5)
for button in (0,1):
    sc.add('ui.click',button=button)
    sc.case['bindings'].append(dict(step_id=sc.step,argument='target_uuid',from_actor='QaPeer',field='uuid',require_live_value=True))
    sc.wait(4)
    sc.add('capture.shot',label='face'+str(button))
sc.add('ui.open',screen='none')
sc.read()
key='role_data.sparse_slots.slots.pathsrole:kira_player.sync.DetonateCooldown'
sc.check(key,100,'le')
sc.check('bot_states.QaPeer.alive',False)
sc.end_clip()
sc.wait(100)
sc.read()
sc.check(key,0)
sc.shots('five_seconds')
sc.wait(105)
sc.read()
sc.check(key,0)
sc.shots('ten_seconds')
sc.save()
