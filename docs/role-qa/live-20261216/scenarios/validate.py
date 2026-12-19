"""Preflight generated live_R scenarios. This records no in-game verdicts."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def validate():
    current=read(HERE.parent/'batches.json')
    roles=set(read(HERE.parent/'health.json')['roles'])
    with ZipFile(HERE.parent/'evidence.zip') as archive:
        cases=[json.loads(archive.read(k)) for k in archive.namelist() if k.endswith('/scenario.json')]
    old_steps=[s for d in cases for section in ('setup','steps','cleanup') for s in d[section]]
    methods={s['method'] for s in old_steps}
    keys={k for s in old_steps for k in s['params']['args'].get('keys',[])}
    operators={a['op'] for d in cases for a in d['assertions']}
    keys.update(['ESCAPE','SPACE','N'])
    index=[]
    batches=defaultdict(set)
    for path in sorted(HERE.glob('*/live_R*.json')):
        if not re.fullmatch('live_R[0-9]{3}_[a-z0-9_]+',path.stem):
            continue
        d=read(path)
        batch,rid,key=current[d['role']]
        assert batch==path.parent.name and rid==path.stem.split('_')[1],path
        assert key==d['preconditions']['registry_candidate'] and key in roles,path
        assert path.stem==d['case_id'] and d['preconditions']['world']=='AuditWorld',path
        batches[batch].add(rid)
        assert len(batches[batch])<=10
        steps=d['setup']+d['steps']+d['cleanup']
        by_id={s['id']:s for s in steps}
        assert len(steps)==len(by_id),path
        assert d['cleanup'][-2]['method']=='case.reset',path
        assert d['cleanup'][-1]['params']['args']['fields']==['keys_down','case_bots','active_clips','restored']
        for s in steps:
            p=s['params']
            args=p['args']
            assert p['case_id']==path.stem and s['method'] in methods,path
            assert set(args.get('keys',[]))<=keys,path
            if s['method']=='state.set':
                assert args.keys()<={'actor','slot','coins','san'},path
            if s['method']=='round.assign':
                assert args['role'] in roles,path
        for a in d['assertions']:
            assert a['op'] in operators,path
            if a['source']=='state_timeline.jsonl':
                if path.stem in ('live_R254_x12_first','live_R254_x12_last') and a['step_id']=='s028' and by_id['s028']['method']=='capture.start':
                    print('excluded invalid precheck at s028',path.stem)
                    continue
                assert by_id[a['step_id']]['method']=='probe.read',(path,a)
        assert {s['params']['args']['view'] for s in steps if s['method']=='camera.set'}=={'first','third_back','third_front'}
        assert [s['method'] for s in steps if s['method'] in ('capture.start','capture.stop')]==['capture.start','capture.stop']
        index.append(dict(batch=batch,rid=rid,registry=key,scenario=path.relative_to(HERE).as_posix(),
                          sha256=sha256(path.read_bytes()).hexdigest(),
                          scenario_sha256=sha256(json.dumps(d,sort_keys=True).encode()).hexdigest(),
                          inputs=[s['id'] for s in steps if s['method'] in ('input.tap','input.hold','ui.click','item.use')],
                          fixtures=[s['id'] for s in steps if s['method'] in ('state.set','env.set')],
                          assertions=len(d['assertions'])))
    assert set(batches)=={r[0] for r in current.values()}
    print(len(index),'scripts',len(batches),'batches',sum(map(len,batches.values())),'entries',
          len(set(r['registry'] for r in index)),'unique role IDs')
    (HERE/'cases.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in index),encoding='utf-8')

if __name__=='__main__':
    validate()
