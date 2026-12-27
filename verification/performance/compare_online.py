"""Validate complete online GameTest cases and pair them with the archived baseline."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import statistics
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from verification.performance import online

CHANGED = {'starrailexpress', 'habitrain_core', 'habitrain_lottery', 'western_cowboy',
           'cheeserolepack', 'qihai', 'timegap'}
METRICS = ('mainCpuMsPerTick', 'processCpuMsPerTick', 'jvmKiBPerTick', 'mainKiBPerTick',
           'p99Ms', 'p95Ms', 'meanMs', 'maxMs', 'over50', 'collections', 'collectionMs',
           'emptyHeapMiB', 'delayedHeapMiB', 'peakSampledHeapMiB', 'names', 'jetpack', 'network',
           'retired', 'reachable', 'packetsPerTick', 'particlesPerTick', 'visualBytes',
           'particleBytes', 'firstFullTick')
PHASES = ('join', 'start', 'settle', 'leave', 'saveTwice')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def zip_rows(z, case, name):
    return list(csv.DictReader(io.StringIO(z.read(f'{case}/{name}.csv').decode('utf-8'))))


def verify_dist(z, candidate):
    jars, ids = online.artifacts(candidate)
    require(len(jars) == 20, 'Expected 20 workspace JARs')
    versions = {path.name: sha(path) for path in jars}
    before = json.loads(z.read('fixed40/inputs.json'))['sha256']
    changes = set()
    for path in jars:
        require(path.name in before, f'No baseline digest for {path.name}')
        if before[path.name] != versions[path.name]:
            with ZipFile(path) as jar:
                changes.add(json.loads(jar.read('fabric.mod.json'))['id'])
    print('dist:', len(jars), 'JARs, changes:', ', '.join(sorted(changes)))
    require(changes == CHANGED, f'Expected seven changes. Missing {CHANGED-changes}, extra {changes-CHANGED}')
    return versions, ids, {key: before[key] for key in versions}


def verify_case(folder, case, z, dist, ids, original):
    # Inspect files actually copied for this JVM, independently of the launch-time manifest.
    manifest = json.loads((folder / 'inputs.json').read_text())
    old = json.loads(z.read(f'{case}/inputs.json'))
    for name, digest in dist.items():
        require(old['sha256'].get(name) == original[name], f'{case}: inconsistent baseline {name}')
        require(manifest['sha256'].get(name) == digest == sha(folder / 'mods' / name),
                f'{case}: loaded JAR SHA mismatch for {name}')
    require(ids.issubset((folder / 'loaded.txt').read_text().splitlines()), f'{case}: missing loaded mod')
    require(ids.issubset(z.read(f'{case}/loaded.txt').decode().splitlines()), f'{case}: missing baseline mod')
    require((folder / 'loopback.hosts').read_text() == online.views.HOSTS, f'{case}: hosts')
    require(json.loads((folder / 'config/starrailexpress.json').read_text())['balanceProfile'] == 'PRODUCTION_V5',
            f'{case}: wrong production profile')
    require(manifest['java'] == old['java'], f'{case}: changed JVM version')
    def external(row):
        return {name: checksum for name, checksum in row['sha256'].items()
                if name not in dist and name != 'online-probe.jar'}
    require(external(manifest) == external(old), f'{case}: different shared dependencies')
    for name, checksum in manifest['sha256'].items():
        if name not in dist:
            require(sha(folder / 'mods' / name) == checksum, f'{case}: changed fixture/dependency {name}')

    def flags(row):
        # Some archived cases specify the default 1200-tick warmup explicitly.
        return sorted(s for s in row['flags'] if s not in ('-Dperf.warmup=1200', '-Dperf.verifyFixes=true'))
    require('-Dperf.verifyFixes=true' in manifest['flags'] and flags(old) == flags(manifest),
            f'{case}: missing verification or noncomparable flags: {manifest["flags"]}')
    old_tests = ET.fromstring(z.read(f'{case}/reports/perf.xml')).findall('.//testcase')
    require(len(old_tests) == 1 and old_tests[0].get('name') == 'onlineprobe.session'
            and all(old_tests[0].find(e) is None for e in ('failure','error','skipped')),
            f'{case}: invalid baseline XML')
    rows = online.summarize(folder, case)  # Includes XML validation, tick sequence, memory phases and save alignment.
    require(rows == json.loads((folder / 'summary.json').read_text()), f'{case}: inconsistent summary.json')
    if online.CASES[case].get('storm'):
        dust = online.read_csv(folder / 'dust.csv')
        ticks = rows[0]['ticks']
        require([int(r['recipient']) for r in dust] == list(range(rows[0]['players']))
                and all(r['compact'] == 'true' and int(r['deliveries']) == ticks
                        and int(r['dust']) == 120*ticks for r in dust), f'{case}: invalid hurricane deliveries')
    if online.CASES[case].get('spikes'):
        count = rows[0]['players']
        saves = online.read_csv(folder / 'pair-saves.csv')
        require(len(saves) == 3 and all(int(r['saved']) == 2 and int(r['untouched']) == count - 2
                                        for r in saves), 'Invalid pair save receipts')
        for name in ('knife', 'knife-owned', 'knife-private'):
            sounds = online.read_csv(folder / (name + '.csv'))
            expected = [1 if name != 'knife-private' or n in (3, 4) else 0 for n in range(1, count + 1)]
            require([int(r['recipient']) for r in sounds] == list(range(1, count + 1)) and
                    [int(r['chain_sounds']) for r in sounds] == expected, f'{name}: invalid sound audience')
    return rows


def stages_by_round(stages, n):
    current = [s for s in stages if int(s['round']) == n]
    for key in ('wall_ns', 'cpu_ns', 'allocated_bytes'):
        require(all(int(s[key]) >= 0 for s in current), f'Invalid {key} stage count')
    result = {}
    for phase in PHASES:
        same = [s for s in current if s['stage'] == phase]
        if not same and phase == 'saveTwice':
            continue
        require(len(same) == (3 if phase == 'saveTwice' else 1), f'Missing or duplicate {phase} in round {n}')
        for key, unit, scale in [('wall_ns','Ms',1e6), ('cpu_ns','CpuMs',1e6), ('allocated_bytes','KiB',1024)]:
            result[phase + unit] = statistics.median(int(s[key]) / scale for s in same)
    return result


def matched(before, after, pre_stages, post_stages):
    same = ('case', 'round', 'players', 'ticks', 'warmup')
    row = {k: after[k] for k in same}
    require(row == {k: before[k] for k in same}, f'Unmatched window {row}')
    a = stages_by_round(pre_stages, row['round'])
    b = stages_by_round(post_stages, row['round'])
    require(a.keys() == b.keys(), f'Unmatched stages {row}')
    for key in (*METRICS, *a):
        old = before.get(key, a.get(key))
        new = after.get(key, b.get(key))
        require((old is None) == (new is None), f'{row}: inconsistent metric {key}')
        row[key + '_before'] = old
        row[key + '_after'] = new
        row[key + '_delta'] = (new-old) if old is not None and key != 'firstFullTick' else None
        row[key + '_pct'] = 100*(new-old)/old if old and old > 0 and key != 'firstFullTick' else None
    return row


def aligned_saves(folder, case):
    result = []
    if online.CASES[case].get('saves'):
        ticks = online.read_csv(folder / 'ticks-1.csv')
        for r in online.read_csv(folder / 'saves.csv'):
            engine = ticks[int(r['tick'])]
            require(engine['tick'] == r['tick'] and r['round'] == '1', f'{case}: save clock mismatch')
            result.append(dict(case=case, round=r['round'], server=r['server'], tick=r['tick'],
                               mspt_ns=engine['mspt_ns'], cpu_ns=engine['cpu_ns'],
                               save_wall_ns=r['wall_ns'], save_cpu_ns=r['cpu_ns']))
    return result


def show(case, pairs):
    # Use medians of per-window metrics, sums for GC, and the final empty-server checkpoint for caches.
    def pair(metric, op=statistics.median):
        return ' -> '.join(f"{op([r[metric+'_'+side] for r in pairs]):.3f}" for side in ('before','after'))
    print(f'{case} ({len(pairs)} rounds), per-window medians: CPU ms/t {pair("mainCpuMsPerTick")}, '
          f'process ms/t {pair("processCpuMsPerTick")}, JVM KiB/t {pair("jvmKiBPerTick")}, '
          f'p99 ms {pair("p99Ms")}, GC totals {pair("collections",sum)} times, {pair("collectionMs",sum)} ms')
    print('  final empty:', ', '.join(f'{key} {pair(key, lambda seq: seq[-1])}'
          for key in ('emptyHeapMiB','names','jetpack','network','reachable')))
    print('  stage ms:', ', '.join(f'{s} {pair(s+"Ms")}' for s in PHASES if s+'Ms_before' in pairs[0]))
    if case in ('repeat40','rotate40'):
        print('  rounds 2-8 stage ms:', ', '.join(f'{s} {pair(s+"Ms",lambda a: statistics.median(a[1:]))}'
              for s in PHASES[:4]))


def table(path, rows, fields=()):
    keys = list(dict.fromkeys([*fields, *(k for row in rows for k in row if k != 'saveMs')]))
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, keys, lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v,6) if isinstance(v,float) else v for k,v in row.items() if k in keys})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch', type=Path, help='Full local GameTest output from online.py')
    p.add_argument('--dist', required=True, type=Path, help='Twenty candidate workspace JARs')
    p.add_argument('--baseline', required=True, type=Path, help='Archived online40-evidence.zip')
    p.add_argument('--out', type=Path, help='Output directory (default: comparison under batch)')
    p.add_argument('--check-only', action='store_true', help='Do not write CSV files')
    p.add_argument('--complete', action='store_true', help='Reject any missing scenario')
    args = p.parse_args()
    out = args.out or args.batch / "comparison"
    windows, stages, memory, compare, saves, pending = [], [], [], [], [], []
    with ZipFile(args.baseline) as z:
        dist, ids, original = verify_dist(z, args.dist)
        for case in online.CASES:
            folder = args.batch / case
            if not (folder / 'summary.json').is_file():
                pending.append(case)
                continue
            after = verify_case(folder, case, z, dist, ids, original)
            before = json.loads(z.read(f'{case}/summary.json'))
            by_round = {r['round']: r for r in before}
            require(len(before) == len(by_round) == len(after), f'{case}: unequal window count')
            pre = zip_rows(z,case,'stages')
            post = online.read_csv(folder / 'stages.csv')
            require([(s['round'],s['stage']) for s in pre] == [(s['round'],s['stage']) for s in post],
                    f'{case}: mismatched stage sequence')
            pairs = [matched(by_round[r['round']], r, pre, post) for r in after]
            windows.extend(after)
            stages.extend(dict(case=case, **r) for r in post)
            memory.extend(dict(case=case, **r) for r in online.read_csv(folder / 'memory.csv'))
            compare.extend(pairs)
            saves.extend(aligned_saves(folder,case))
            show(case, pairs)
    print(len(online.CASES)-len(pending), 'cases,',len(windows), 'windows,',sum(r['ticks'] for r in windows),
          'ticks,',sum(r['ticks'] for r in windows if r['players']==40),'40-player ticks')
    if pending:
        print('Pending:', ', '.join(pending))
        require(not args.complete, 'Not all scenarios have completed')
    if windows and not args.check_only:
        out.mkdir(parents=True, exist_ok=True)
        table(out/'after-windows.csv',windows,('case','round'))
        table(out/'after-stages.csv',stages)
        table(out/'after-memory.csv',memory)
        table(out/'compare.csv',compare)
        table(out/'after-saves.csv',saves,('case','round','server','tick','mspt_ns','cpu_ns','save_wall_ns','save_cpu_ns'))
        print('Wrote',out)


if __name__ == '__main__':
    main()
