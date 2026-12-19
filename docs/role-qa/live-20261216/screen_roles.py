"""Generate role-specific discovery probes, without turning timing or screenshots into a skill verdict."""
from pathlib import Path
import os,sys,json,zipfile,re,collections
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'scenarios'))
from generate import Scenario
catalog=json.loads((here/'source/catalog.json').read_text())
registered=set(json.loads((here/'health.json').read_text())['roles'])
skills=collections.defaultdict(list)
for item in json.loads((here/'source/skills.json').read_text()):
    if item['kind']=='RoleSkill':skills[item['rid']].append(item)
out=here/'screening'
out.mkdir(exist_ok=True)
with zipfile.ZipFile(here/'evidence.zip') as z:
    complete={r['role'] for r in json.loads(z.read('index.json')) if r['assigned'] and r['inputs'] and r['clean'] and not r['case'].startswith('probe_') and r['status']!='blocked'}
batches=collections.defaultdict(list)
for rid,role in catalog.items():
    if role['role'] not in registered or role['code'] in complete:continue
    text=(here/'roles'/(rid+'.md')).read_text().split('## 原始说明')[-1].split('## 机制与渲染代码线索')[0]
    actions=[k for k in skills[rid] if k['options'].get('shifted')!='true']
    stealth=[k for k in skills[rid] if k['options'].get('shifted')=='true']
    positive=bool(actions or re.search('按下技能|按G键|按技能键|（主动',text))
    sc=Scenario(rid,'screen')
    sc.cid='probe_'+rid
    sc.case['case_id']=sc.cid
    sc.path=out/role['batch']/(sc.cid+'.json')
    sc.case['missing_evidence']=['screening_only']
    sc.case['component_samples']=[]
    sc.case['audit_plan']=dict(role=role['role'],primary=[k['skill'] for k in actions],shifted=[k['skill'] for k in stealth],purpose='initial role, first/rear/front, no target, inventory and shop discovery')
    for step in sc.case['setup']+sc.case['steps']:step['params']['case_id']=sc.cid
    sc.add('capture.shot',label='initial')
    if rid=='R215':sc.case['role']='western_cowboy:vengeance_agent'
    sc.cam('third_back')
    if stealth:
        sc.tap('SHIFT','G')
    if positive:
        sc.tap('G')
    sc.wait(3)
    sc.add('capture.shot',label='rear')
    sc.cam('third_front')
    if positive:sc.tap('G')
    sc.wait(3)
    sc.add('capture.shot',label='front')
    sc.cam('first')
    sc.add('input.tap',keys=['E'])
    sc.wait(5)
    sc.add('probe.read',fields=['screen','shop','coins','role','role_data','item_counts','slots','mob_effects','cooldowns'])
    sc.add('capture.shot',label='inventory')
    sc.add('ui.open',screen='none')
    sc.wait(2)
    sc.read()
    sc.save()
    batches[role['batch']].append(rid)
assert max(map(len,batches.values()))<=10
print(sum(map(len,batches.values())),len(batches))
(out/'../screen-plan.json').write_text(json.dumps(batches,indent=2))
