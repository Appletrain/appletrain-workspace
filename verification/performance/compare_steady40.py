"""Rebuild the paired 40-player CSVs from the archived per-tick evidence."""
import argparse
from bisect import bisect_right
import csv
import json
from pathlib import Path

if __package__:
    from . import steady40
else:
    import steady40

online = steady40.online
check = steady40.check
read = online.read_csv
DEFAULT = ('network40', 'fresh40', 'save40', 'paced40', 'repeat40', 'rotate40', 'murder40')


def save_rows(path, data):
    if not data:
        return
    with path.open('w', encoding='utf-8', newline='') as f:
        table = csv.DictWriter(f, fieldnames=list(dict.fromkeys(key for row in data for key in row)), lineterminator='\n')
        table.writeheader()
        table.writerows(data)


def milliseconds(row, key):
    return int(row[key]) / 1e6


def pace(folder, ticks):
    samples = read(folder / 'clock-1.csv')
    times = [int(r['elapsed_ns']) for r in samples]
    expected = len(ticks)
    pos = 6000 - int(samples[0]['server'])
    lag = [milliseconds(r, 'late_ns') for r in samples]
    # Sliding one-second windows (t, t+1s] wholly inside the recording.
    minimum = min(bisect_right(times, t + 10**9) - 1 - i
                  for i, t in enumerate(times) if times[-1] - t >= 10**9)
    return dict(run=folder.name, ticks=expected, elapsed_s=times[-1] / 1e9,
                tps=expected * 1e9 / times[-1], min_in_1s=minimum,
                slowest_20_ms=max(b-a for a,b in zip(times,times[20:])) / 1e6,
                max_gap_ms=max(milliseconds(s,'interval_ns') for s in samples),
                max_late_ms=max(lag), save_ms=milliseconds(ticks[pos],'mspt_ns'),
                save_gap_ms=milliseconds(samples[pos+1],'interval_ns'),save_tick=pos,
                save_lag_ms=lag[pos+1],
                catchup_ticks_5ms=next((i-pos-1 for i in range(pos+1, len(samples)) if lag[i] <= 5), ''),
                next_on_time_tick=next((i for i in range(pos+1, len(samples)) if lag[i] <= 1), ''))


def burst(folder, count):
    chunks = read(folder / 'bursts.csv')
    window = read(folder / 'join-window.csv')
    for n in range(1, count+1):
        batch = [r for r in chunks if int(r['round']) == n]
        join = [milliseconds(r,'engine_ns') for r in batch if r['phase'] == 'join']
        leave, = [milliseconds(r,'engine_ns') for r in batch if r['phase'] == 'leave']
        span = [r for r in window if int(r['round']) == n]
        wall = [milliseconds(r,'wall_to_end_ns') for r in span]
        yield dict(run=folder.name, round=n, join_ticks=len(join), join_peak_ms=max(join),
                   join_over50=sum(t>50 for t in join), exit_ms=leave,
                   window_ticks=len(wall), window_peak_ms=max(wall), window_over50=sum(t>50 for t in wall),
                   window_total_ms=sum(wall), window_cpu_ms=sum(int(r['main_cpu_ns']) for r in span)/1e6,
                   window_alloc_mib=sum(int(r['allocated_bytes']) for r in span)/2**20)


def compare(batch, artifacts, output, cases=DEFAULT, repeat=None):
    output.mkdir(exist_ok=True, parents=True)
    manifest = read(artifacts)
    check(len({r['jar'] for r in manifest}) == len(manifest) == 20, 'Expected exactly 20 mod hashes')
    ids = {mod['mod_id'] for mod in json.loads((online.ROOT / 'workspace.manifest.json').read_text())['mods']
           if mod['status'] == 'active'}
    runs, activity, saves, bursts, pacing, stages = [], [], [], [], [], []
    environment = None
    for case in cases:
        for version in (['after'] if case in ('configuration','receipts40') else ['before','after']):
            runs.append((batch / f'{version}-{case}', version, case))
    if repeat is not None:
        for case in ('save40', 'paced40'):
            if case in cases:
                for version in ['before','after']:
                    runs.append((repeat / f'{version}-{case}-b',version,case))
    for folder, version, case in runs:
        patched = version == 'after'
        raw = json.loads((folder/'inputs.json').read_text())
        loaded = (folder/'loaded.txt').read_text().splitlines()
        check(ids.issubset(loaded) and len(ids) == 20, 'Production mod missing')
        for entry in manifest:
            check(raw['sha256'].pop(entry['jar']) == entry[version+'_sha256'], f'Wrong mod in {folder.name}')
        flags = {f'-Dperf.{key}={str(v).lower()}' for key,v in steady40.settings(case,patched).items()}
        flags.add('-Dperf.verifyFixes=true')
        check(flags == {f for f in raw['flags'] if f.startswith('-Dperf.')}, 'Unexpected scenario flags')
        raw['flags'] = [f for f in raw['flags'] if not f.startswith('-Dperf.')]
        if environment is None:
            environment = raw
        check(environment == raw, f'Changed VM, probe or dependency in {folder.name}')
        rows = steady40.validate(folder, case, patched)
        check(rows == json.loads((folder/'summary.json').read_text()), 'Stored summary mismatch')
        for row in rows:
            activity.append({'run':folder.name, **{k:v for k,v in row.items() if k != 'saveMs'}})
        for stage in read(folder/'stages.csv'):
            stages.append(dict(run=folder.name,**stage))
        if case in ('network40','fresh40','configuration'):
            bursts.extend(burst(folder,len(rows)))
        if case == 'save40':
            ticks = read(folder/'ticks-1.csv')
            for s in read(folder/'saves.csv'):
                t = ticks[int(s['tick'])]
                saves.append(dict(run=folder.name,server=s['server'],tick=s['tick'],
                                  engine_ms=milliseconds(t,'mspt_ns'),main_cpu_ms=milliseconds(t,'cpu_ns'),
                                  world_ms=milliseconds(s,'wall_ns')))
        if case == 'paced40':
            pacing.append(pace(folder,read(folder/'ticks-1.csv')))
    for name, data in (('active',activity),('stages',stages),('saves',saves),('bursts',bursts),('paced',pacing)):
        save_rows(output/(name+'.csv'),data)
    print(len(runs), 'verified cases,', len(activity), 'windows,', sum(r['ticks'] for r in activity),'active ticks')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('batch', type=Path)
    cli.add_argument('artifacts', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--repeat', type=Path, help='Directory with extra paired save40-b and paced40-b runs')
    cli.add_argument('--cases',nargs='+',choices=steady40.SCENARIOS,default=DEFAULT)
    options = cli.parse_args()
    compare(options.batch, options.artifacts, options.output, options.cases, options.repeat)
