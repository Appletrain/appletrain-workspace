"""Run isolated reruns for alias resolution and identity drift in a fresh JVM."""
from pathlib import Path
import subprocess,sys,json,os,contextlib,time
assert Path.cwd().parent.name=='A' and Path.cwd().name=='agent-qa'
base=Path('../..');proc=subprocess.Popen(['Xvfb',':119','-screen','0','1600x900x24','-nolisten','tcp'])
os.environ['DISPLAY']=':119';os.environ['ALSOFT_DRIVERS']='null'
try:
    time.sleep(1)
    assert proc.poll() is None
    for rid in ('R215','R122'):
        target=Path('survey')/('retry_'+rid+'.json')
        c=json.loads((target.parent/(rid+'.json')).read_text());c['case_id']='retry_'+rid
        if rid=='R215':
            assert c['preconditions']['registry_candidate']=='huarolemods:vengeance_agent'
            c['role']='western_cowboy:vengeance_agent'
        for s in c['setup']+c['steps']+c['cleanup']:s['params']['case_id']=c['case_id']
        target.write_text(json.dumps(c,indent=2))
        print(subprocess.call([sys.executable,'-u','runner/run_qa.py','--shared-client','--scenario-file',str(target),'--run-id','survey_retry_'+rid]),flush=True)
finally:
    subprocess.call([sys.executable,'runner/client_daemon.py','stop'])
    if proc.poll() is None:proc.terminate()
    proc.wait()
    subprocess.check_call([sys.executable,'../../collect.py'])
