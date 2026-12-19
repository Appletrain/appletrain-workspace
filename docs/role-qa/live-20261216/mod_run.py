"""Run on the workstation after the first V3 cast, using the runtime modifier registry."""
from retry import *
import zipfile
with zipfile.ZipFile(here/'evidence.zip') as z:
    f='live_R271_modifier_04_near'
    x=next(row for row in map(json.loads,z.read('pair_'+f+'/'+f+'/responses.jsonl').splitlines()) if row['id']=='s016')
    registered=x['result']['data']['registered_modifiers']
keys={k.split(':')[1]:k for k in registered}
assert len(keys)==len(registered)
mapping={}
for row in map(json.loads,(here/'matrix/modifiers.jsonl').read_text().splitlines()):
    m=int(row['id'][1:])
    mapping[m]=keys.get(row['role'].split(':')[1])
print({m:v for m,v in mapping.items() if not v},set(registered)-set(mapping.values()))
(here/'modifier-ids.json').write_text(json.dumps({f'M{k:02}':v for k,v in mapping.items()},indent=2))
def prepare(name):
    sc=Scenario('R031',name,[('QaEast',[12,-60,1],CIV),('QaWest',[-12,-60,1],KILL)])
    actor(sc)
    sc.shots('before')
    sc.clip()
    sc.case['qa_modifiers']={}
    return sc
def change(sc,m,op):
    sc.add('round.skip_safe',qa_modifier=mapping[m],operation=op)
    sc.case['qa_modifiers'][sc.step]=f'M{m:02}'
    sc.wait(9)
    sc.read()
def done(sc):
    sc.shots('after')
    sc.save()
for group in range(7):
    selected=[i for i in range(group*10+1,group*10+11) if mapping[i] and i not in (4,5,9,39,60)]
    sc=prepare(f'mods_{group+1}')
    for n,m in enumerate(selected):
        change(sc,m,'add')
        sc.cam('third_back')
        sc.add('input.hold',keys=['SHIFT']+(['W'] if m==43 else []),ticks=10)
        sc.read()
        sc.cam('third_front')
        sc.tap('SPACE')
        sc.wait(8)
        sc.cam('first')
        change(sc,m,'remove')
        if n==0:sc.end_clip()
    done(sc)
sc=prepare('mod_timed')
sc.cam('first')
sc.read()
for m in [7,11,32,35]:change(sc,m,'add')
sc.tap('E')
sc.add('ui.open',screen='none')
sc.end_clip()
for t in (540,600,600,100):
    sc.wait(t)
    sc.read()
sc.tap('E')
sc.add('ui.open',screen='none')
for m in [7,11,32,35]:change(sc,m,'remove')
done(sc)
