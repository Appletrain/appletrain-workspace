from pathlib import Path
import json,zipfile,collections,hashlib
root=Path(__file__).resolve().parent
z=zipfile.ZipFile(root/'evidence.zip')
assert z.testzip() is None
batches=json.loads((root/'batches.json').read_text())
rows=json.loads(z.read('index.json'))
mods=json.loads((root/'inventory.json').read_text())
for which in ['A','Host','B']:
    hashes=json.loads(z.read(which+'.json'))
    for mod in mods:assert hashes[Path(mod['file']).name]==mod['sha256']
records=[]
for row in rows:
    batch,rid,reg=batches['western_cowboy:vengeance_agent' if row['case']=='camera_R215' else row['role']]
    desc='原始 '+row['status']+'，'+str(row['frames'])+' 帧，'+str(row['inputs'])+' 次输入或交互，清理 '+str(row['clean'])
    if row['clear_cd']:desc+='。重设冷却 '+','.join(row['clear_cd'])
    if row['findings']:desc+='。'+' / '.join(x[1] for x in row['findings'])[:520]
    if row['exceptions']:desc+='。'+' / '.join(row['exceptions'])[:270]
    records.append(dict(id=rid,case=row['case'],status='BLOCKED' if row['status']=='blocked' else 'NEEDS_REVIEW',evidence='evidence.zip 内 '+row['path']+'verdict.json',detail=desc))
(root/'live.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
reviewed=[]
for tag in ['big','small']:
    p='pair_'+tag+'/dual_suika/'
    r=[json.loads(x) for x in z.read(p+'responses.jsonl').splitlines()]
    scales={v['id']:v['result']['data']['scale'] for v in r if 'scale' in v.get('result',{}).get('data',{})}
    assert scales['s018']==1 and scales['s031']==(2 if tag=='big' else 0.67)
    reviewed.extend(f['file'] for pair in json.loads((root/(tag+'-review.json')).read_text()) for f in pair)
    for who in ('host','observer'):
        assert set(f['file'] for f in [json.loads(l) for l in z.read('pair/'+who+'.jsonl').splitlines()])>=set(k for k in reviewed if '_'+who+'_' in k)
    (root/(tag+'-scales.json')).write_text(json.dumps(scales,indent=2))
summary=dict(runs=len(rows),roles_assigned=len({v for r in rows for v in r['assigned']}),cases_by_role=len(set(r['role'] for r in rows)),statuses=dict(collections.Counter(r['status'] for r in rows)),frames=sum(r['frames'] for r in rows),clean=sum(r['clean'] for r in rows),matched=sum(r['matched'] for r in rows),injected=sum(bool(r['clear_cd']) for r in rows),exceptions=sum(any('Outbox key' in e for e in r['exceptions']) for r in rows),survey=sum(r['path'].startswith('survey_') for r in rows),dual_reviewed=len(set(reviewed)),dual_total=sum(sum(1 for l in z.read('pair/'+q+'.jsonl').splitlines() if json.loads(l)['file'].startswith(('big_','small_'))) for q in ('host','observer')),batches=len({batches['western_cowboy:vengeance_agent' if r['case']=='camera_R215' else r['role']][0] for r in rows}),archive_sha256=hashlib.sha256((root/'evidence.zip').read_bytes()).hexdigest())
print(summary)
(root/'progress.json').write_text(json.dumps(summary,indent=2))
(root/'exceptions.json').write_text(json.dumps([dict(path=r['path'],exceptions=r['exceptions']) for r in rows if r['exceptions']],ensure_ascii=False,indent=2))
