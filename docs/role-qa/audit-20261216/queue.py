"""Run existing agent-qa scenarios by worksheet batch. Launch inside the isolated agent-qa directory."""
from pathlib import Path
import json,sys,subprocess,collections,os,time
root=Path.cwd()
assert root.name=='agent-qa'
meta=json.loads(Path(__file__).with_name('batches.json').read_text())
extra=collections.defaultdict(list)
for p in sorted(Path('scenarios_extra').rglob('*.json')):
    c=json.loads(p.read_text()); extra[meta[c['role']][0]].append(p)
for batch,scenarios in extra.items():
    run='extra_'+batch
    if (root/'reports'/run/'verdict.json').exists(): continue
    args=[sys.executable,'-u','runner/run_qa.py','--shared-client','--continue-on-fail','--resume' if (root/'reports'/run).exists() else '--run-id',run]
    for p in scenarios:args+=['--scenario-file',str(p)]
    print(run,subprocess.call(args),flush=True)
