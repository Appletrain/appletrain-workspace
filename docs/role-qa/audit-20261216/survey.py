"""Basic camera and role smoke test only. Run in the private copy of agent-qa after other runs."""
import json,subprocess,sys,collections,copy,shutil
from pathlib import Path
meta=json.loads(Path(__file__).with_name('batches.json').read_text())
health=json.loads(Path(__file__).with_name('health.json').read_text())
assert Path.cwd().name=='agent-qa'
scenarios=Path('survey');scenarios.mkdir(exist_ok=True)
sample=json.loads(Path('scenarios/b_js/suika.json').read_text())
batches=collections.defaultdict(list)
for role,(batch,rid,key) in meta.items():
    if key not in health['roles']:continue
    case=copy.deepcopy(sample);case['role']=role;case['case_id']='camera_'+rid
    case['bots']=[];case['bindings']=[];case['windows']=[]
    pre=case['preconditions'];pre.update(registry_candidate=key,dependency_status={},available=[],installed=[],required_fixtures=[],verify_keybindings=[],status='camera_only')
    case['setup']=[s for s in case['setup'] if s['method'] not in ('bot.spawn','bot.look')]
    for s in case['setup']:
        if s['method']=='round.assign':s['params']['args']['role']=key
    case['steps']=[];case['cleanup']=case['cleanup'][1:]
    def add(method,**kw):
        case['steps'].append(dict(jsonrpc='2.0',id='s%03d'%(len(case['steps'])+9),method=method,params=dict(run_id='survey',case_id=case['case_id'],timeout_ms=30000,args=kw)))
    add('probe.read',fields=['role','scale','position','cooldowns'])
    for view in ['first','third_back','third_front']:
        add('camera.set',view=view,yaw=0,pitch=0)
        add('wait.ticks',ticks=2)
        add('capture.shot',label=view)
    for step in case['setup']+case['cleanup']:step['params']['case_id']=case['case_id']
    case['assertions']=[dict(source='state_timeline.jsonl',step_id='s009',field='role',op='eq',expected=key)]
    case['missing_evidence']=['camera_only'];case['component_samples']=[]
    target=scenarios/(rid+'.json');target.write_text(json.dumps(case,indent=2));batches[batch].append(target)
for batch,files in batches.items():
    run='survey_'+batch
    if (Path('reports')/run/'verdict.json').exists():continue
    if shutil.disk_usage('.').free<3*1024**3:sys.exit('low disk space')
    assert len(files)<=10
    args=[sys.executable,'-u','runner/run_qa.py','--shared-client','--continue-on-fail','--resume' if (Path('reports')/run).exists() else '--run-id',run]
    for path in files:args+=['--scenario-file',str(path)]
    print(run,subprocess.call(args),flush=True)
