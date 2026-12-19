"""Offline evidence integrity checks. Does not infer gameplay success."""
from pathlib import Path
from hashlib import sha256
import json,re,collections,zipfile,xml.etree.ElementTree as ET
root=Path(__file__).resolve().parent
def load(p):return json.loads((root/p).read_bytes())
def digest(p):return sha256((root/p).read_bytes()).hexdigest()
m=load('metrics.json')
assert digest('audit.xlsx')==m['workbook_sha256'] and digest('evidence.zip')==m['archive_sha256']
assert m['runs']==446 and m['archived_scenarios']==m['scenarios']==104 and m['archived_survey_plans']==m['survey_plans']==210
assert m['batches_with_runs']==35 and len(list((root/'roles').glob('R*.md')))==276
assert max(collections.Counter(v[0] for v in load('batches.json').values()).values())<=10
assert all(p.relative_to(root).as_posix().isascii() and ' ' not in p.name for p in root.rglob('*'))
links=0
for p in root.rglob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        name,_,line=target.partition('#')
        t=(p.parent/name).resolve()
        assert t.exists(),(p,target)
        if re.fullmatch('L[0-9]+',line):
            assert len(t.read_bytes().splitlines())>=int(line[1:]),target
        links+=1
xlsxlinks=0
with zipfile.ZipFile(root/'audit.xlsx') as z:
    assert z.testzip() is None
    for n in z.namelist():
        if n.endswith(('.xml','.rels')):
            tree=ET.fromstring(z.read(n))
            if n.endswith('.rels'):
                for a in tree:
                    if a.get('TargetMode')=='External':
                        assert (root/a.get('Target')).is_file(),a.attrib
                        xlsxlinks+=1
counts=collections.Counter()
ticks=[]
gaps=[]
with zipfile.ZipFile(root/'evidence.zip') as z:
    assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
    for name in ['actual.json','actual-v1.json','actual-v2.json','solo_actual.json','completed.jsonl','actions.jsonl','display-inputs.jsonl','health.json','closure.json']:
        assert z.read(name)==(root/name).read_bytes(),name
    for name in ['actual.json','actual-v1.json','actual-v2.json','solo_actual.json']:
        d=load(name)
        for pack in ([d] if name.startswith('solo') else d.values()):
            for j in load('inventory.json'):
                v=pack[j['mod_id']]
                assert v['version']==j['version'] and v['sha256']==j['sha256'] and j['mod_id'] in load('health.json')['mods']
    files={row[66:] for row in z.read('media.sha256').decode().splitlines() if re.fullmatch('[a-f0-9]{64}  .+',row)}
    originals=list((root/'originals/pair').iterdir())
    manifest={line[66:]:line[:64] for line in z.read('media.sha256').decode().splitlines()}
    assert len(originals)==26 and all(digest(p)==manifest['pair/'+p.name] for p in originals)
    registered=set()
    ix=json.loads(z.read('index.json'))
    assert len(ix)==m['runs']
    def rows(s):return [json.loads(x) for x in z.read(s).splitlines()]
    for r in ix:
        f=r['path']
        for key in ['game.log','scenario.json','verdict.json','state_timeline.jsonl','requests.jsonl','responses.jsonl']:
            assert f+key in z.namelist()
        v=json.loads(z.read(f+'verdict.json'))
        assert not v['mock'] and not v['simulated_packages'] and v['clean']
        assert v['scenario_sha256']==sha256(json.dumps(json.loads(z.read(f+'scenario.json')),sort_keys=True).encode()).hexdigest()
        frames=rows(f+'frames.jsonl') if f+'frames.jsonl' in z.namelist() else []
        assert len(frames)==r['frames']+r['gaps']
        for a in frames:
            if 'file' in a:
                registered.add(r['machine']+'/agent-qa/reports/'+f+a['file'])
                counts['runner']+=1
            else:gaps.append(a)
        if r['host']:
            both=[{a['file']:a for a in rows(f+k+'.jsonl')} for k in ('host','observer')]
            for group in both:registered.update('pair/'+x for x in group)
            for a,b in load('pictures/'+r['case']+'.json'):
                assert a==both[0][a['file']] and b==both[1][b['file']]
                ticks.append(abs(a['game_tick']-b['game_tick']))
            counts['dual']+=1
    assert registered==files and len(files)==23049
    for row in load('panels/index.json').values():
        assert rows(row['path']+'frames.jsonl')==row['frames'] and (root/'panels'/row['panel']).is_file()
    for path in root.glob('matrix/*.jsonl'):
        for row in map(json.loads,path.read_text().splitlines()):
            counts['checks']+=1
            for r in row['records'].values():
                if r.get('evidence','').startswith('evidence.zip 内 '):
                    assert r['evidence'].partition(' 内 ')[2] in z.namelist(),r['check']
    for defect in load('defects.json'):
        cid=Path(defect[7]).stem
        assert any(i['case']==cid for i in ix)
    assert counts['checks']==m['candidates']
    assert m['reviewed_frames']==m['sampled_frames'] and m['preview_cases']==len(m['reviewed_cases'])
    assert m['survey_reviewed_frames']==1044
    assert all(q['exited'] for q in load('closure.json').values()) and len(load('closure.json'))==6
    stats=dict(counts=counts,hashes=len(files),workbook_links=xlsxlinks,markdown_links=links,pairs=len(ticks),
       median_tick_gap=sorted(ticks)[len(ticks)//2],max_tick_gap=max(ticks),over_five_ticks=sum(t>5 for t in ticks),
       captures_without_frames=[i['case'] for i in ix if not i['frames']],recording_gaps=gaps,
       archive=digest('evidence.zip'),workbook=digest('audit.xlsx'))
    (root/'verification.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
    print(counts,len(files),len(ticks),max(ticks),xlsxlinks,links)
