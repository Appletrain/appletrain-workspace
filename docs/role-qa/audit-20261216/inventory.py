from pathlib import Path
from zipfile import ZipFile
import json,hashlib,subprocess,collections
here=Path(__file__).resolve().parent
root=here.parents[2]
def read(name):return json.loads((here/name).read_text())
def save(name,data):(here/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
h=read('health.json')
mods=[]
for m in read('../../../workspace.manifest.json')['mods']:
    paths=list((root/'dist').glob('*.jar'))+[root/'mods/train-double-kghua/build/libs/western_cowboy-3.5.2.jar',root/'mods/cheese-role-pack/build/libs/CheeseRolePack-1.1.0.jar']
    for p in paths:
        with ZipFile(p) as z:meta=json.loads(z.read('fabric.mod.json'))
        if meta['id']!=m['mod_id']:continue
        mods.append(dict(id=m['id'],mod_id=m['mod_id'],version=meta['version'],manifest=m['version'],loaded=meta['id'] in h['mods'],file=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root/m['dir'],text=True).strip(),dirty=bool(subprocess.check_output(['git','status','--porcelain'],cwd=root/m['dir']))))
assert len(mods)==15
save('inventory.json',mods)
batches={v['catalog_id']:[v['batch'],k,v['candidate_id']] for k,v in read('sre/registry.json')['roles'].items()}
batches.update({{'R230':'vanilla_override:shadow_guard','R215':'western_cowboy:vengeance_agent'}.get(k,v[1]):[v[0],k,v[1]] for k,v in read('addons/batches.json').items()})
assert len(batches)==276
save('batches.json',batches)
registered=collections.defaultdict(list)
for role,(batch,rid,key) in batches.items():registered[key].append(rid)
assert not set(h['roles'])-registered.keys()
save('registry.json',{k:dict(claims=v,registered=k in h['roles']) for k,v in sorted(registered.items())})
keys=collections.defaultdict(list)
for k,v in h['keys'].items():
    if v!='UNKNOWN':keys[v].append(k)
save('shared-keys.json',{k:v for k,v in keys.items() if len(v)>1})
