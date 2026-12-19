"""Exclusive control of both clients. B acknowledges every request in actions.jsonl."""
from run_live import *
import threading
def watch(cid,actions,stop):
    path=qa/'reports'/('pair_'+cid)/cid/'requests.jsonl'
    while actions and not stop.wait(.04):
        if not path.exists():continue
        for line in path.read_text().splitlines():
            try:r=json.loads(line)
            except ValueError:continue
            if r['id'] in actions:
                cmd=actions.pop(r['id'])
                assert r['method']=='wait.ticks' and not (pair/'action').exists()
                (pair/'pending').write_text(cmd)
                (pair/'pending').rename(pair/'action')
lock=(root/'dual.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX)
verify()
for name in sys.argv[1:]:
    p,=Path('scenarios').glob('*/live_'+name+'.json')
    cid=p.stem
    if (qa/'reports'/('pair_'+cid)/cid/'verdict.json').exists():continue
    stop=threading.Event()
    assert not (pair/'action').exists()
    thread=threading.Thread(target=watch,args=(cid,read(p).get('other_actions',{}),stop))
    thread.start()
    try:execute(p)
    finally:stop.set();thread.join()
    assert not (pair/'action').exists()
    if (pair/'actions.jsonl').exists():shutil.copyfile(pair/'actions.jsonl',root/'actions.jsonl')
