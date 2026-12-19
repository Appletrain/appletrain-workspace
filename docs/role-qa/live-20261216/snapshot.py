"""Freeze input hashes locally. Reconcile with actual VM directories and RPC when available."""
from pathlib import Path
import hashlib,json,subprocess,zipfile,collections
here=Path(__file__).resolve().parent
root=here.parents[2]
def save(name,data):
    (here/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def read(p):
    return json.loads(p.read_text())
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
mods=read(root/'workspace.manifest.json')['mods']
jars={}
for p in [*(root/'dist').glob('*.jar'),root/'mods/train-double-kghua/build/libs/western_cowboy-3.5.2.jar',root/'mods/cheese-role-pack/build/libs/CheeseRolePack-1.1.0.jar']:
    with zipfile.ZipFile(p) as z:
        m=json.loads(z.read('fabric.mod.json'))
        assert m['id'] not in jars
        jars[m['id']]=(p,m['version'])
health=read(here/'health.json') if (here/'health.json').exists() else {}
inventory=[]
for m in mods:
    p,v=jars[m['mod_id']]
    base=root/m['dir']
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=base,text=True).strip()
    files=sorted(f for f in (base/'src').rglob('*') if f.is_file() and f.relative_to(base).parts[1] in ['main','client','prelaunch'])
    digest=hashlib.sha256()
    for f in files:
        digest.update((f.relative_to(base).as_posix()+'\0'+sha(f)+'\n').encode())
    inventory.append(dict(id=m['id'],mod_id=m['mod_id'],version=v,manifest=m['version'],build=m.get('build',True),loaded=m['mod_id'] in health['mods'] if health else None,file=str(p.relative_to(root)),sha256=sha(p),commit=git('rev-parse','HEAD'),dirty=bool(git('status','--porcelain')),source_files=len(files),source_sha256=digest.hexdigest(),newer=[str(f.relative_to(base)) for f in files if f.stat().st_mtime>p.stat().st_mtime]))
save('inventory.json',inventory)
save('baseline.json',{p.name:sha(p) for p in [root/'workspace.manifest.json',*here.parent.glob('role-description-tests.*')]})
if health:
    claims=collections.defaultdict(list)
    batches=read(here.parent/'audit-20261216/batches.json')
    for role,(batch,rid,key) in batches.items():
        claims[key].append(rid)
    assert max(collections.Counter(row[0] for row in batches.values()).values())<=10
    save('batches.json',batches)
    save('registry.json',{k:dict(claims=claims[k],registered=k in health['roles']) for k in sorted(set(claims)|set(health['roles']))})
    keys=collections.defaultdict(list)
    for k,v in health['keys'].items():
        if v!='UNKNOWN':keys[v].append(k)
    save('shared-keys.json',{k:v for k,v in keys.items() if len(v)>1})
    print(len(health['mods']),len(health['roles']),set(health['roles'])-claims.keys(),claims.keys()-set(health['roles']))
