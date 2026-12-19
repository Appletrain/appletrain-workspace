"""Join catalog labels, current source and server-acknowledged command fixtures."""
import json,zipfile,collections
from pathlib import Path
base=Path(__file__).resolve().parent
def extract():
    spec=json.loads((base/'modifier-source.json').read_text())
    ids=json.loads((base/'modifier-ids.json').read_text())
    assert {k:v['id'] for k,v in spec.items()}==ids
    mapping={v:k for k,v in ids.items() if v}
    ops=collections.defaultdict(list)
    with zipfile.ZipFile(base/'evidence.zip') as z:
        for r in json.loads(z.read('index.json')):
            if not r['case'].startswith('live_'):continue
            for q,a in zip(*[map(json.loads,z.read(r['path']+k+'.jsonl').splitlines()) for k in ('requests','responses')]):
                args=q['params']['args']
                if 'qa_modifier' not in args:continue
                key=args['qa_modifier']
                assert a['id']==q['id'] and 'result' in a
                v=a['result']['data']
                assert (key in v['modifiers'])==(args['operation']=='add')
                ops[mapping[key]].append(dict(case=r['case'],step=q['id'],tick=a['result']['tick'],operation=args['operation'],evidence=r['path']+'responses.jsonl'))
    assert set(ops)==set(mapping.values())
    for m in spec:
        spec[m]['probes']=ops[m]
        assert sum(r['operation']=='add' for r in ops[m])*2==len(ops[m])
    return spec
if __name__=='__main__':
    rows=extract()
    print(len(rows),sum(bool(r['probes']) for r in rows.values()),sum(len(r['probes']) for r in rows.values()))
    (base/'modifier-runs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
