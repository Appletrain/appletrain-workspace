"""Run in the private dual-client root. Each script gets its own immutable run."""
from pathlib import Path
import subprocess,sys,time,os,json,hashlib,zipfile,shutil,fcntl
root=Path(__file__).resolve().parent
qa=root/'Host/agent-qa'
pair=root/'pair'
os.chdir(root)
def save(p,obj):
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2))
def read(p):
    return json.loads(p.read_text())
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
    assert (pair/'ready').read_text()=='AuditWorld'
    mods=read(root/'inventory.json')
    checks={}
    for client in ['Host','B']:
        agent=root/client/'agent-qa'
        game,=(agent/'.local').glob('game-*')
        hashes={}
        for p in (game/'mods').glob('*.jar'):
            with zipfile.ZipFile(p) as z:
                if 'fabric.mod.json' not in z.namelist():continue
                j=json.loads(z.read('fabric.mod.json'))
            assert j['id'] not in hashes
            hashes[j['id']]=dict(version=j['version'],sha256=sha(p),file=p.name)
        for m in mods:
            actual=hashes[m['mod_id']]
            assert (actual['version'],actual['sha256'])==(m['version'],m['sha256']),m['id']
        checks[client]=hashes
    assert checks['Host']==checks['B']
    save(root/'actual.json',checks)
    save(qa/'reports/m1/sync-dry-run.json',dict(rows=[dict(id=m['mod_id'],sources=[dict(sha256=m['sha256'])]) for m in mods]))
    flag=pair/'record'
    assert not flag.exists()
    try:
        flag.write_text('probe')
        time.sleep(2)
        for who in ('host','observer'):
            r=json.loads((pair/(who+'.jsonl')).read_text().splitlines()[-1])
            print(who,r['players'],r['game_tick'],flush=True)
            assert r['file'].startswith('probe_') and 'AuditObserver' in r['players'] and len(r['players'])>=2
    finally:flag.unlink(missing_ok=True)
def execute(p):
    case=read(p)
    cid=case['case_id']
    run='pair_'+cid
    out=qa/'reports'/run
    if (out/cid/'verdict.json').exists():return
    if shutil.disk_usage(root).free<3400*1024**2:raise RuntimeError('space')
    print(time.strftime('%T'),p.parent.name,cid,flush=True)
    saved=root/'recipes'/run
    saved.mkdir(parents=True,exist_ok=True)
    script=saved/(cid+'.json')
    if script.exists():assert sha(script)==sha(p)
    else:shutil.copy2(p,script)
    flag=pair/'record'
    try:
        flag.write_text(cid)
        time.sleep(.45)
        rc=subprocess.call([sys.executable,'runner/run_qa.py','--shared-client','--scenario-file',str(script),'--resume' if out.exists() else '--run-id',run],cwd=qa)
        time.sleep(.65)
    finally:flag.unlink(missing_ok=True)
    v=read(out/cid/'verdict.json')
    assert not v['mock'] and not v['simulated_packages']
    print(rc,v['status'],v['clean'],v['findings'][:3],flush=True)
    with (root/'completed.jsonl').open('a') as f:
        print(json.dumps(dict(case=cid,batch=p.parent.name,rc=rc,clean=v['clean'],status=v['status'],hash=v['scenario_sha256'])),file=f)
    if not v['clean']:raise RuntimeError('inspect cleanup')
    if not (pair/'observer.jsonl').read_text().splitlines()[-1].find(cid+'_observer_')>=0:raise RuntimeError('observer lost')
if __name__=='__main__':
    lock=(root/'dual.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    verify()
    for pattern in sys.argv[1:]:
        for p in sorted((root/'scenarios').glob('*/'+pattern+'.json')):
            execute(p)
