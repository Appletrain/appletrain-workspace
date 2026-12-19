"""Rerun existing fixtures against a separate copy of AuditWorld, same 35-batch mapping."""
from pathlib import Path
import os,sys,json,hashlib,collections,subprocess,shutil,fcntl,zipfile
root=Path(__file__).resolve().parent
qa=root/'Solo/agent-qa'
os.chdir(qa)
lock=(root/'solo.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
batches=read(root/'batches.json')
game,=(qa/'.local').glob('game-*')
actual={}
for p in (game/'mods').glob('*.jar'):
    with zipfile.ZipFile(p) as z:
        if 'fabric.mod.json' not in z.namelist():continue
        info=json.loads(z.read('fabric.mod.json'))
    assert info['id'] not in actual
    actual[info['id']]=dict(version=info['version'],file=p.name,sha256=sha(p))
for m in read(root/'inventory.json'):
    value=actual[m['mod_id']]
    assert (value['version'],value['sha256'])==(m['version'],m['sha256'])
(root/'solo_actual.json').write_text(json.dumps(actual,indent=2))
bucket=collections.defaultdict(list)
for base in sys.argv[1:] or ['scenarios_extra','scenarios']:
    for path in sorted(Path(base).rglob('*.json')):
        c=read(path)
        batch,rid,key=batches[c['role']]
        bucket[batch].append(path)
first=['paths-role-01','xiaoyu-01','tulpa-addon-01','habi-role-port-01','bing-01']
for batch in sorted(bucket,key=lambda v:first.index(v) if v in first else 10):
    if shutil.disk_usage('.').free<4*1024**3:sys.exit('low disk')
    assert len({read(p)['role'] for p in bucket[batch]})<=10
    run=('survey_' if sys.argv[1:]==['../../screening'] else 'solo_')+batch
    folder=root/'recipes'/run
    folder.mkdir(exist_ok=True,parents=True)
    args=[sys.executable,'-u','runner/run_qa.py','--shared-client','--continue-on-fail','--run-id',run]
    for p in bucket[batch]:
        case=read(p);name=case['case_id']
        script=folder/(name+'.json')
        if script.exists():assert sha(script)==sha(p)
        else:shutil.copy2(p,script)
        args+=['--scenario-file',str(script)]
    if (qa/'reports'/run/'verdict.json').exists():continue
    if (qa/'reports'/run).exists():args[args.index('--run-id')]='--resume'
    print(run,subprocess.call(args),flush=True)
