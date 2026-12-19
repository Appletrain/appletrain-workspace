"""Run only in the observer copy of agent-qa."""
import os,sys,tempfile,subprocess,secrets
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'runner'))
from client_daemon import discover_installed,Client,ROOT
assert ROOT.parent.name=='B'
with tempfile.TemporaryDirectory(prefix='game-',dir=ROOT/'.local') as folder:
    game=Path(folder)
    Client.stage_game_dir(game,discover_installed(),ROOT/'qa-harness/build/libs/qa-harness-1.0.0.jar')
    args=Client.build_launch_args(game)
    args[args.index('--username')+1]='AuditObserver'
    args[args.index('--uuid')+1]='00000000-0000-0000-0000-000000000002'
    args.extend(['--quickPlayMultiplayer','127.0.0.1:28571'])
    proc=subprocess.Popen(args,cwd=game,env=dict(os.environ,QA_TOKEN=secrets.token_urlsafe(32),QA_SESSION='dual',QA_DUAL='observer',HOME=str(game),TMPDIR=str(game),XDG_CACHE_HOME=str(game/'cache')))
    (ROOT/'observer.pid').write_text(str(proc.pid))
    sys.exit(proc.wait())
