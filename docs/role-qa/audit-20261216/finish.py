"""Observe the private survey queue and close only its own display and client."""
import os,signal,subprocess,time,sys
from pathlib import Path
qa=Path.cwd(); root=qa.parents[1]
assert qa.name=='agent-qa' and qa.parent.name=='A' and root.name.startswith('audit-')
pid=int(sys.argv[1]); proc=Path('/proc')/str(pid)
while proc.exists() and (proc/'cwd').resolve()==qa:
    time.sleep(20)
    if not (root/'checkpoint.zip').exists() or time.time()-(root/'checkpoint.zip').stat().st_mtime>240:
        if subprocess.call([sys.executable,str(root/'collect.py')])==0:
            (root/'evidence.zip').replace(root/'checkpoint.zip')
subprocess.run([sys.executable,'runner/client_daemon.py','stop'],check=True)
display=int((root/'display.pid').read_text()); info=Path('/proc')/str(display)
if info.exists() and (info/'comm').read_text().strip()=='Xvfb' and b':117' in (info/'cmdline').read_bytes().split(bytes([0])):
    os.kill(display,signal.SIGTERM)
subprocess.run([sys.executable,str(root/'collect.py')],check=True)
print('done',flush=True)
