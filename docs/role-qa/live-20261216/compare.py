"""Summarize probes from a verified run for review. Never write a verdict."""
import sys,zipfile,json
from pathlib import Path
with zipfile.ZipFile(Path(__file__).parent/'evidence.zip') as z:
    for a in json.loads(z.read('index.json')):
        if not any(a['case'].startswith('live_'+k) for k in sys.argv[1:]):continue
        print(a['case'],a['status'],a['findings'][:1],a['frames'])
        for r in map(json.loads,z.read(a['path']+'responses.jsonl').splitlines()):
            d=r.get('result',{}).get('data',{})
            b=d.get('bot_states',{}).get('AuditObserver',{})
            if 'scale' in d: print(r['id'],r['result']['tick'],d['role'],round(d['scale'],4),b.get('scale'),d.get('modifiers'),d.get('coins'),str(d.get('actionbar') or '')[:42])
