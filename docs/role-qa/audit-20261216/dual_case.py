"""Run from Host/agent-qa using the paired observer. No cooldown injection."""
import json,subprocess,sys,time
from pathlib import Path
shared=Path('../../pair')
assert Path.cwd().parent.name=='Host' and (shared/'ready').exists()
case=json.loads(Path('scenarios/b_js/suika.json').read_text())
case['case_id']='dual_suika'
case['bots']=[]
case['setup']=[s for s in case['setup'] if s['method'] not in ['bot.spawn','bot.look']]
case['steps']=[]
case['bindings']=[]
case['windows']=[]
case['assertions']=[]
case['cleanup']=case['cleanup'][1:]
def add(method,**kw):
    case['steps'].append(dict(jsonrpc='2.0',id='s%03d'%(len(case['steps'])+9),method=method,params=dict(run_id='dual',case_id='dual_suika',timeout_ms=30000,args=kw)))
def shots(label):
    for view in ('first','third_back','third_front'):
        add('camera.set',view=view,yaw=0,pitch=0)
        add('wait.ticks',ticks=6)
        add('capture.shot',label=label+'_'+view)
    add('probe.read',fields=['scale','role','position','cooldowns','bounding_box'])
for view,keys,tag in [('third_back',['G'],'big'),('third_front',['SHIFT','G'],'small')]:
    case['steps']=[]
    shots('before')
    add('camera.set',view=view,yaw=0,pitch=0)
    add('input.tap',keys=keys)
    add('wait.ticks',ticks=5)
    shots('active')
    add('input.tap',keys=keys)
    add('wait.ticks',ticks=8)
    add('probe.read',fields=['scale','cooldowns'])
    if tag=='small':add('wait.ticks',ticks=205)
    shots('late')
    for step in case['setup']+case['cleanup']:step['params']['case_id']=case['case_id']
    dest=shared/(tag+'.json');dest.write_text(json.dumps(case,ensure_ascii=False,indent=2))
    flag=shared/'record';flag.write_text(tag)
    try:
        time.sleep(2)
        subprocess.run([sys.executable,'runner/run_qa.py','--shared-client','--scenario-file',str(dest),'--run-id','pair_'+tag])
        time.sleep(1)
    finally:flag.unlink(missing_ok=True)
