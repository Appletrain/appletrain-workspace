"""Run on the QA machine. Export JSON transcripts, scrubbed log excerpts and paired frames."""
from pathlib import Path
import os,json,hashlib,collections,zipfile,re,sys
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parent
os.chdir(root)
def load(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
    return [json.loads(t) for t in p.read_bytes().splitlines(keepends=True) if t.endswith(b'\n')] if p.exists() else []
def clean(p):
    text=p.read_text(errors='replace')
    return '\n'.join(t.replace(str(root),'QA').replace(str(root.parent),'QA_HOME') for t in text.splitlines() if not re.search('bearer|token|secret|password|auth|sessionid|https?://|[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+',t,re.I))
pair=Path('pair')
records=[]
pictures=Path('pictures');pictures.mkdir(exist_ok=True)
samples={w:collections.defaultdict(list) for w in ('host','observer')}
for who in samples:
    for r in rows(pair/(who+'.jsonl')):
        samples[who][r['file'].rsplit('_',2)[0]].append(r)
def preview(cid,host,other,requests):
    if not host or not other:return []
    idx=pictures/(cid+'.json')
    if idx.exists() and idx.with_suffix('.jpg').exists():return load(idx)
    h=[r for r in host if r['case_id']==cid and re.fullmatch('s[0-9]+',r['step_id'])]
    if not h:return []
    selected=set()
    for q in requests:
        method=q['method']
        n=int(q['id'][1:])
        if method in ('input.tap','item.use','ui.click','input.hold','capture.shot','probe.read'):
            near=min(range(len(h)),key=lambda i:abs(int(h[i]['step_id'][1:])-n))
            if method in ('input.tap','item.use','ui.click','input.hold'):selected.update((max(near-1,0),near,min(near+1,len(h)-1),min(near+2,len(h)-1)))
            else:selected.add(near)
    selected.update([0,len(h)-1])
    selected=sorted(selected)
    if len(selected)>24:selected=[selected[round(i*(len(selected)-1)/23)] for i in range(24)]
    result=[]
    img=Image.new('RGB',(1280,198*((len(selected)+1)//2)))
    draw=ImageDraw.Draw(img)
    for i,k in enumerate(selected):
        a=h[k]
        b=min(other,key=lambda x:(abs(x['game_tick']-a['game_tick']),abs(x['time_ms']-a['time_ms'])))
        result.append([a,b])
        for j,r in enumerate((a,b)):
            x=(i%2*2+j)*320;y=i//2*198
            with Image.open(pair/r['file']) as frame:
                img.paste(frame.resize((320,180)),(x,y))
            draw.text((x+3,y+181),f"{i+1} {'AB'[j]} {a['step_id']} {r['view']} t{r['game_tick']} {r['time_ms']%1000000}")
    img.save(idx.with_suffix('.jpg'),quality=90)
    idx.write_text(json.dumps(result))
    return result
with zipfile.ZipFile('pending.zip','w',zipfile.ZIP_DEFLATED) as z:
    for machine in ('Host','Solo'):
        for file in sorted(Path(machine+'/agent-qa/reports').glob('*/*/verdict.json')):
            folder=file.parent
            run=folder.parent.name
            v=load(file)
            cid=folder.name
            recipe=Path('recipes')/run/(cid+'.json')
            if not recipe.exists():continue
            assert not v['mock'] and not v['simulated_packages'] and v['case_id']==cid
            case=load(recipe)
            assert hashlib.sha256(json.dumps(case,sort_keys=True).encode()).hexdigest()==v['scenario_sha256']
            prefix=run+'/'+cid+'/'
            req=rows(folder/'requests.jsonl');resp=rows(folder/'responses.jsonl')
            frames=rows(folder/'frames.jsonl')
            gaps=[x for x in frames if 'file' not in x]
            assert all('reason' in x for x in gaps)
            frames=[x for x in frames if 'file' in x]
            assert all((folder/x['file']).is_file() for x in frames)
            ok={s['id']:s['result']['data'] for s in resp if 'result' in s}
            assigned=[q['params']['args']['role'] for q in req if q['method']=='round.assign' and q['params']['args']['actor']=='self' and q['id'] in ok]
            triggers=[q['id'] for q in req if q['method'] in ['input.tap','input.hold','ui.click','item.use'] and q['id'] in ok]
            states=[q['id'] for q in req if q['method'] in ['state.set','env.set']]
            errors=sorted(set(str(e)[:160] for r in ok.values() for e in r.get('exceptions',[])))
            assert all(r['id']==s['id'] for r,s in zip(req,resp)) and len(req)==len(resp)
            z.write(recipe,prefix+'scenario.json')
            for item in ('verdict.json','requests.jsonl','responses.jsonl','state_timeline.jsonl','frames.jsonl','clips.jsonl','audio_events.jsonl'):
                if (folder/item).is_file():z.write(folder/item,prefix+item)
            if (folder/'game.log').exists():z.writestr(prefix+'game.log',clean(folder/'game.log'))
            a,b=[samples[w][cid] for w in samples]
            for w in samples:
                assert all((pair/r['file']).is_file() for r in samples[w][cid])
                if samples[w][cid]:z.writestr(prefix+w+'.jsonl',''.join(json.dumps(r)+'\n' for r in samples[w][cid]))
            if 'pictures' in sys.argv:preview(cid,a,b,req)
            records.append(dict(path=prefix,case=cid,role=v['role'],machine=machine,status=v['status'],clean=v['clean'],findings=v['findings'],frames=len(frames),gaps=len(gaps),host=len(a),observer=len(b),inputs=triggers,assigned=assigned,fixtures=states,exceptions=errors,requests=len(req)))
    for name in ['actual.json','actual-v1.json','actual-v2.json','actions.jsonl','health.json','completed.jsonl','solo_actual.json','environment.json','display-inputs.jsonl','closure.json','media.sha256']:
        if Path(name).exists():z.write(name)
    z.writestr('index.json',json.dumps(records,ensure_ascii=False,indent=2))
Path('pending.zip').replace('evidence.zip')
print(len(records),collections.Counter(r['status'] for r in records))
