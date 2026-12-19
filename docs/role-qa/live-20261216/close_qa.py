"""Stop only clients owned by this isolated audit. Fail closed if a PID or working directory changed."""
from pathlib import Path
import os,sys,json,signal,fcntl,time,shutil,subprocess
root=Path(__file__).resolve().parent
os.chdir(root)
assert Path('inventory.json').is_file() and Path('actual-v2.json').is_file()
log=Path('closure.json')
result=json.loads(log.read_text()) if log.exists() else {}
def record(key,pid):
    result[key]=dict(pid=pid,exited=True,time=time.strftime('%Y-%m-%dT%H:%M:%S%z'))
    log.write_text(json.dumps(result,indent=2))
def owned(pid,exe):
    proc=Path('/proc')/str(pid)
    assert pid>1 and proc.stat().st_uid==os.getuid() and (proc/'comm').read_text().strip()==exe
    return proc
def wait(proc):
    for i in range(120):
        if not proc.exists() or (proc/'stat').read_text().split()[2]=='Z':return
        time.sleep(.4)
    raise TimeoutError(proc)
def stop(side):
    if side in result:return
    agent=root/side/'agent-qa'
    state=agent/'.local/daemon'
    pid=int((agent/'observer.pid').read_text()) if side=='B' else json.loads((state/'daemon.json').read_text())['pid']
    proc=owned(pid,'java')
    game=(proc/'cwd').resolve()
    assert game.parent==agent/'.local' and game.name.startswith('game-')
    if side=='B':os.kill(pid,signal.SIGTERM)
    else:
        shutil.copyfile(state/'game.log',side.lower()+'-client.log')
        subprocess.run([sys.executable,'runner/client_daemon.py','stop'],cwd=agent,check=True)
    wait(proc)
    record(side,pid)
def end_display(n):
    key=f'display{n}'
    if key in result:return
    pid=int(Path(key+'.pid').read_text())
    proc=owned(pid,'Xvfb')
    assert f':{n}'.encode() in (proc/'cmdline').read_bytes().split(b'\0')
    os.kill(pid,signal.SIGTERM)
    wait(proc)
    record(key,pid)
def lock(name):
    f=open(name+'.lock','a')
    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    return f
solo=lock('solo')
stop('Solo')
end_display(129)
if 'solo' not in sys.argv:
    dual=lock('dual')
    assert not Path('pair/record').exists() and not Path('pair/action').exists()
    stop('B')
    stop('Host')
    end_display(128)
    end_display(127)
print(result)
