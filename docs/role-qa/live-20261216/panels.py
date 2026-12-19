"""Build contact sheets for each batch. Preserve every survey frame and every retry."""
import json,zipfile
from pathlib import Path
from PIL import Image,ImageDraw
from collections import defaultdict
root=Path(__file__).resolve().parent
out=root/'panels'
out.mkdir(exist_ok=True)
with zipfile.ZipFile(root/'evidence.zip') as z:
    rows=json.loads(z.read('index.json'))
    groups=defaultdict(list)
    batches={x[1]:x[0] for x in json.loads((root/'batches.json').read_text()).values()}
    for r in rows:
        if not r['path'].startswith('survey_'):continue
        rid=r['case'].split('_')[1]
        groups[(int(rid[1:])-1)//90,batches[rid],r['case'].endswith('_group')].append(r)
    info={}
    for (idx,b,retry),runs in sorted(groups.items()):
        runs.sort(key=lambda r:r['case'])
        name='abc'[idx]+'-'+b+('-retry' if retry else '')+'.jpg'
        img=Image.new('RGB',(4*288,184*len(runs)))
        g=ImageDraw.Draw(img)
        for i,r in enumerate(runs):
            data=[json.loads(t) for t in z.read(r['path']+'frames.jsonl').splitlines()]
            assert len(data)==4
            info[r['case']]=dict(panel=name,row=i+1,path=r['path'],frames=data)
            for j,f in enumerate(data):
                x,y=j*288,i*184
                with Image.open(root/r['machine']/'agent-qa/reports'/r['path']/f['file']) as frame:
                    img.paste(frame.resize((288,162)),(x,y))
                g.text((x+2,y+164),f"{r['case']} {f['step_id']} {f['view']} t{f['tick']}")
        img.save(out/name,quality=88)
    (out/'index.json').write_text(json.dumps(info,indent=1))
    print(len(groups),len(info))
