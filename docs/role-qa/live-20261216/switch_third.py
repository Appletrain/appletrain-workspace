"""In the isolated QA root only. Stop the finished second pass and attach a fresh observer."""
from pathlib import Path
import subprocess,os,signal,shutil,json,sys,time,fcntl
root=Path.cwd()
assert (root/'pair-v3.jar').is_file() and (root/'actual.json').exists()
qa=root/'Host/agent-qa'
b=root/'B/agent-qa'
lock=(root/'dual.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX)
def wait_until(predicate,seconds):
    for _ in range(seconds):
        if predicate():return
        time.sleep(1)
    raise TimeoutError('transition timeout')
def stop_observer():
    pid=int((b/'observer.pid').read_text())
    p=Path('/proc')/str(pid)
    if p.exists():
        assert (p/'cwd').resolve().parent==b/'.local' and (p/'comm').read_text().strip()=='java'
        os.kill(pid,signal.SIGTERM)
        wait_until(lambda:not p.exists(),30)
def start(cmd,cwd,log,env):
    with (root/log).open('xb') as f:
        return subprocess.Popen(cmd,cwd=cwd,env=dict(os.environ,**env),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
def switch():
    assert not (root/'pair/record').exists()
    if (root/'actual-v2.json').exists():raise RuntimeError('already switched')
    shutil.copyfile('actual.json','actual-v2.json')
    shutil.copyfile(qa/'.local/daemon/game.log','host-v2.log')
    pid=json.loads((qa/'.local/daemon/daemon.json').read_text())['pid']
    assert (Path('/proc')/str(pid)/'cwd').resolve().parent==qa/'.local'
    stop_observer()
    subprocess.run([sys.executable,'runner/client_daemon.py','stop'],cwd=qa,check=True)
    (root/'pair/ready').rename(root/'pair/ready-v2')
    for q in [qa,b]:
        target=q/'qa-harness/build/libs/qa-harness-1.0.0.jar'
        assert not target.is_symlink()
        shutil.copyfile(root/'pair-v3.jar',target)
    host=start([sys.executable,'runner/client_daemon.py','start'],qa,'host-v3-start.log',dict(DISPLAY=':127',QA_DUAL='host'))
    assert host.wait(timeout=300)==0
    wait_until(lambda:(root/'pair/ready').exists(),20)
    obs=start([sys.executable,str(root/'observer.py')],b,'obs-v3.log',dict(DISPLAY=':128'))
    wait_until(lambda:'AuditObserver joined' in (qa/'.local/daemon/game.log').read_text(errors='replace'),180)
    time.sleep(7)
    assert obs.poll() is None
    lock.close()
    print('V3 ready',flush=True)
if __name__=='__main__':switch()
