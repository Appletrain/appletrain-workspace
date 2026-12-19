"""Repeat inconclusive screening with two additional participants. No asserted skill outcome."""
from pathlib import Path
import os,fcntl,sys,subprocess,json,shutil,time
from collections import defaultdict
base=Path(__file__).resolve().parent
qa=base/'Host/agent-qa'
os.chdir(qa)
lock=(base/'dual.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX)
def load(p):return json.loads(p.read_text())
def step(method,i,**args):
    return dict(id='a%03d'%i,jsonrpc='2.0',method=method,params=dict(case_id=cid,run_id='survey',timeout_ms=30000,args=args))
mapping=load(base/'batches.json')
lookup={v[1]:v[0] for v in mapping.values()}
done=set()
while True:
    todo=defaultdict(list)
    for v in sorted((base/'Solo/agent-qa/reports').glob('survey_*/*/verdict.json')):
        if v in done:continue
        row=load(v)
        rid=row['case_id'].split('_')[1]
        if row['status']!='pass':todo[lookup[rid]].append(rid)
        done.add(v)
    for batch,ids in todo.items():
        assert len(ids)<=10
        for rid in ids:
            run='survey_retry_'+rid
            cid='probe_'+rid+'_group'
            if Path('reports',run,cid,'verdict.json').exists():continue
            if shutil.disk_usage('.').free<3500*1024**2:sys.exit('low disk')
            c=load(base/'screening'/batch/('probe_'+rid+'.json'))
            c['case_id']=cid
            a=[dict(actor='QaWest',pos=[-12,-60,2]),dict(actor='QaEast',pos=[12,-60,2])]
            c['bots']=a
            c['setup'][3:3]=[step('bot.spawn',i,**spec) for i,spec in enumerate(a)]
            c['setup'][6:6]=[step('round.assign',2,actor='QaWest',role='starrailexpress:killer'),step('round.assign',3,actor='AuditObserver',role='starrailexpress:civilian')]
            for s in c['setup']+c['steps']+c['cleanup']:s['params']['case_id']=cid
            if rid=='R122':
                c['setup'][5:5]=[step('round.assign',4,actor='QaEast',role='starrailexpress:killer')]
            path=base/'recipes'/run/(cid+'.json')
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(c,ensure_ascii=False,indent=2))
            print(batch,rid,flush=True)
            rc=subprocess.call([sys.executable,'runner/run_qa.py','--shared-client','--scenario-file',str(path),'--run-id',run])
            v=load(Path('reports',run,cid,'verdict.json'))
            if not v['clean']:sys.exit('inspect cleanup')
    if not (Path('/proc')/(base/'screen.pid').read_text().strip()/'cwd').resolve()==base/'Solo/agent-qa':
        break
    time.sleep(12)
