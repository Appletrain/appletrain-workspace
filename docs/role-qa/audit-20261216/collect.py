"""Build a compact local evidence bundle, retaining original media and logs on the QA machine."""
from pathlib import Path
import json,hashlib,collections,zipfile
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parent
records=[]
scenarios={}
for folder in ('scenarios','scenarios_extra','survey'):
    for p in (root/'A/agent-qa'/folder).rglob('*.json'):
        s=json.loads(p.read_text());scenarios[s['case_id']]=p
for p in (root/'pair').glob('*.json'):scenarios[p.stem]=p
with zipfile.ZipFile(root/'evidence.zip','w',zipfile.ZIP_DEFLATED) as z:
    for name in ('Host','A'):
        client=root/name/'agent-qa'
        for f in sorted((client/'reports').glob('*/*/verdict.json')):
            p=f.parent
            if not p.parent.name.startswith(('real_','pair_','extra_','survey_')):continue
            v=json.loads(f.read_text());assert v['mock']==False and not v['simulated_packages']
            prefix=p.parent.name+'/'+p.name+'/'
            rows=lambda key:[json.loads(l) for l in (p/key).read_text().splitlines()] if (p/key).exists() else []
            req=rows('requests.jsonl');resp=rows('responses.jsonl');frames=rows('frames.jsonl')
            assert all((p/r['file']).is_file() for r in frames)
            ok={r['id']:r['result']['data'] for r in resp if 'result' in r}
            assigned=[r['params']['args']['role'] for r in req if r['method']=='round.assign' and r['params']['args']['actor']=='self' and r['id'] in ok]
            injected=[r['id'] for r in req if r['method']=='state.set' and r['params']['args'].get('clear_cd')]
            errors=sorted(set(str(e)[:150] for r in ok.values() for e in r.get('exceptions',[])))
            scenario=scenarios.get(p.parent.name[5:] if name=='Host' else v['case_id'])
            if scenario:assert hashlib.sha256(json.dumps(json.loads(scenario.read_text()),sort_keys=True).encode()).hexdigest()==v['scenario_sha256']
            info=dict(path=prefix,role=v['role'],case=v['case_id'],status=v['status'],assigned=assigned,clean=v['clean'],frames=len(frames),clear_cd=injected,requests=len(req),matched=[r['id'] for r in req]==[r['id'] for r in resp],exceptions=errors,findings=v['findings'],inputs=sum(r['method'] in ('input.tap','input.hold','ui.click','item.use') and r['id'] in ok for r in req),scenario=bool(scenario))
            records.append(info)
            for key in ('verdict.json','requests.jsonl','responses.jsonl','frames.jsonl','state_timeline.jsonl'):
                if (p/key).is_file():z.write(p/key,prefix+key)
            if scenario:z.write(scenario,prefix+'scenario.json')
    for name in ('host','observer'):z.write(root/'pair'/(name+'.jsonl'),'pair/'+name+'.jsonl')
    for file in ('A/agent-qa/runtime/mods','Host/agent-qa/runtime/mods','B/agent-qa/runtime/mods'):
        z.writestr(file.split('/')[0]+'.json',json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/file).glob('*.jar')}))
    z.writestr('index.json',json.dumps(records,ensure_ascii=False,indent=2))
print(len(records),collections.Counter(r['status'] for r in records),len({r['role'] for r in records if r['assigned']}))
for tag in ['big','small']:
    rows=[[json.loads(l) for l in (root/'pair'/(who+'.jsonl')).read_text().splitlines() if tag+'_' in l] for who in ('host','observer')]
    dest=Image.new('RGB',(1280,196*6));draw=ImageDraw.Draw(dest)
    near=[r for r in rows[0] if r['case_id']=='dual_suika' and r['run_id']=='pair_'+tag and r['step_id']>='s009' and r['step_id']<'s069']
    if not near:continue
    keyframes=[]
    for step in [14,18,20,21,22,24,27,30,34,36,40,44]:
        row=min(near,key=lambda x:abs(int(x['step_id'][1:])-step));b=min(rows[1],key=lambda x:abs(x['game_tick']-row['game_tick']))
        keyframes.append((row,b))
    for n,pair in enumerate(keyframes):
        for j,r in enumerate(pair):
            x=(n%2*2+j)*320;y=n//2*196
            dest.paste(Image.open(root/'pair'/r['file']).resize((320,180)),(x,y));draw.text((x,y+180),r['file']+' '+str(r['game_tick'])+' '+pair[0]['step_id'])
    dest.save(root/(tag+'.jpg'),quality=95)
    (root/(tag+'-review.json')).write_text(json.dumps(keyframes,indent=2))
