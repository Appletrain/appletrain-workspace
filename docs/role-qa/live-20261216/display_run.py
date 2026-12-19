"""Drive the active Minecraft windows on the two isolated Xvfb displays only."""
from run_live import *
import ctypes as ct,threading
X=ct.CDLL('libX11.so.6')
xt=ct.CDLL('libXtst.so.6')
X.XOpenDisplay.restype=ct.c_void_p
X.XInternAtom.restype=ct.c_ulong
def fire(side,key):
    display={'Host':127,'B':128}[side]
    proc=Path('/proc')/(root/f'display{display}.pid').read_text().strip()
    assert (proc/'comm').read_text().strip()=='Xvfb' and f':{display}'.encode() in (proc/'cmdline').read_bytes().split(b'\x00')
    d=ct.c_void_p(X.XOpenDisplay(f':{display}'.encode()))
    assert d.value
    try:
        focus=ct.c_ulong()
        X.XGetInputFocus(d,ct.byref(focus),ct.byref(ct.c_int()))
        assert focus.value>1
        atom=ct.c_ulong(X.XInternAtom(d,b'_NET_WM_PID',1))
        val=ct.POINTER(ct.c_ulong)()
        assert X.XGetWindowProperty(d,focus,atom,0,1,0,0,ct.byref(ct.c_ulong()),ct.byref(ct.c_int()),ct.byref(ct.c_ulong()),ct.byref(ct.c_ulong()),ct.byref(val))==0 and val
        pid=val[0]
        vm=Path('/proc')/str(pid)
        assert (vm/'comm').read_text().strip()=='java' and (vm/'cwd').resolve().parent==root/side/'agent-qa/.local'
        if key=='Mouse3':
            event,code=xt.XTestFakeButtonEvent,3
        else:
            event=xt.XTestFakeKeyEvent
            code=X.XKeysymToKeycode(d,{'G':103,'F5':0xffc2}[key])
        for pressed in (1,0):
            assert event(d,code,pressed,0)
            X.XFlush(d)
            time.sleep(.12)
        return pid
    finally:X.XCloseDisplay(d)
def watch(cid,actions,stop):
    path=qa/'reports'/('pair_'+cid)/cid/'requests.jsonl'
    while actions and not stop.wait(.04):
        if not path.exists():continue
        for line in path.read_text().splitlines():
            try:r=json.loads(line)
            except ValueError:continue
            if r['id'] in actions:
                side,key=actions.pop(r['id'])
                assert r['method']=='wait.ticks'
                before=int(time.time()*1000)
                pid=fire(side,key)
                with open('display-inputs.jsonl','a') as f:
                    print(json.dumps(dict(case=cid,step=r['id'],side=side,key=key,begin=before,end=int(time.time()*1000),pid=pid)),file=f)
lock=(root/'dual.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX)
verify()
for name in ['R183_physical','R271_model','R273_human','R254_x12_first','R254_x12_last','R183_mixed']:
    p,=Path('scenarios').glob('*/live_'+name+'.json')
    cid=p.stem
    if (qa/'reports'/('pair_'+cid)/cid/'verdict.json').exists():continue
    stop=threading.Event()
    thread=threading.Thread(target=watch,args=(cid,read(p).get('display_actions',{}),stop))
    thread.start()
    try:execute(p)
    finally:stop.set();thread.join()
