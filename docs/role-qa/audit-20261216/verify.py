"""Reconcile runtime identities, observed camera records and evidence links."""
from pathlib import Path
import json,zipfile,collections,hashlib
from xml.etree import ElementTree as ET
p=Path(__file__).resolve().parent
z=zipfile.ZipFile(p/'evidence.zip');rows=json.loads(z.read('index.json'))
ids=set(json.loads((p/'health.json').read_text())['roles'])
meta=json.loads((p/'batches.json').read_text())
assert len(rows)==len(json.loads((p/'live.json').read_text()))
smoke=[];special=[];frames=collections.Counter();blocked=[];missing=[];observed=set();seen=set();assigned=set()
for row in rows:
    path=row['path'];batch,rid,key=meta['western_cowboy:vengeance_agent' if row['case']=='camera_R215' else row['role']];scenario=json.loads(z.read(path+'scenario.json'))
    assert hashlib.sha256(json.dumps(scenario,sort_keys=True).encode()).hexdigest()==json.loads(z.read(path+'verdict.json'))['scenario_sha256']
    if path.startswith('survey_'):
        smoke.append(row);key=scenario['preconditions']['registry_candidate'];rid=row['case'][-4:]
        assert key in ids
        replies=[json.loads(line) for line in z.read(path+'responses.jsonl').splitlines()] if path+'responses.jsonl' in z.namelist() else []
        observed_key=next((r.get('result',{}).get('data',{}).get('role') for r in replies if r['id']=='s009'),None)
        if key in row['assigned'] and key==observed_key:assigned.add(key)
        shots=[json.loads(l) for l in z.read(path+'frames.jsonl').splitlines()] if path+'frames.jsonl' in z.namelist() else []
        views=set(r['view'] for r in shots);frames.update(views)
        if {'first','third_front','third_back'}<=views and key==observed_key and key in row['assigned']:seen.add(key)
        if key!=observed_key or key not in row['assigned'] or len(views)<3:missing.append([rid,key,row['findings'][-1:]])
    else:
        special.append(row)
        if key in row['assigned'] and row['status']!='blocked':observed.add(key)
    if row['status']=='blocked':blocked.append([row['case'],row['findings'][-1:]])
print('special',len(special),'survey',len(smoke),'assigned',len(assigned),'views',len(seen),'special IDs',len(observed),'uncovered',len(ids-seen),'missing',missing[:3]);print('blocked',len(blocked))
links=0
for f in p.rglob('*.md'):
    for t in f.read_text().split('](')[1:]:
        t=t.split(')')[0].split('#')[0]
        if t.startswith('http'):continue
        assert (f.parent/t).exists(),(f,t)
        links+=1
w=zipfile.ZipFile(p/'audit.xlsx');assert w.testzip() is None and len(ET.fromstring(w.read('xl/workbook.xml')).findall('.//{*}sheet'))==18
out=dict(links=links,workbook_sheets=18,registered=len(ids),survey=len(smoke),survey_assigned=len(assigned),three_views=len(seen),no_three_views=sorted(ids-seen),missing=missing,blocked=blocked,special=len(special),special_ids=sorted(observed),special_status=dict(collections.Counter(r['status'] for r in special)),survey_status=dict(collections.Counter(r['status'] for r in smoke)),survey_views=dict(frames))
(p/'verification.json').write_text(json.dumps(out,indent=2,ensure_ascii=False))
