"""Verify all runner and paired media on the private QA machine before sealing the archive."""
from pathlib import Path
import hashlib,json,zipfile,os,collections
root=Path(__file__).resolve().parent
os.chdir(root)
seen=set()
stats=collections.Counter()
with zipfile.ZipFile('evidence.zip') as z,open('media.sha256','w') as f:
    for r in json.loads(z.read('index.json')):
        for key in ('frames','host','observer'):
            p=r['path']+key+'.jsonl'
            if not r[key]:continue
            count=0
            for row in map(json.loads,z.read(p).splitlines()):
                if 'file' not in row:continue
                parent=Path(r['machine'])/'agent-qa/reports'/r['path'] if key=='frames' else Path('pair')
                path=parent/row['file']
                assert path.resolve().is_relative_to(root) and not path.is_symlink()
                data=path.read_bytes()
                assert data.startswith((b'\x89PNG',b'\xff\xd8')) and len(data)>1000,path
                if path not in seen:
                    print(hashlib.sha256(data).hexdigest(),str(path),sep='  ',file=f)
                    seen.add(path)
                    stats[key]+=1
                    stats['bytes']+=len(data)
                count+=1
            assert count==r[key]
print(stats)
