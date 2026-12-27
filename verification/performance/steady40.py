"""Paired server tick, connection and storage checks for the 40-player bundle."""
from pathlib import Path
import argparse
import statistics
import tempfile
import time

if __package__:
    from . import online
else:
    import online

SCENARIOS = {
    'save40': dict(saves=True, ticks=18000),
    'repeat40': dict(rounds=8, warmup=100, ticks=300),
    'rotate40': dict(rounds=8, warmup=100, ticks=300, rotate=True),
    'network40': dict(networkLeave=True, rounds=8, warmup=100, ticks=300),
    'fresh40': dict(networkLeave=True, rounds=8, warmup=100, ticks=300, rotate=True),
    'paced40': dict(paced=True, moving=True, warmup=5600, ticks=600),
    'receipts40': dict(integrity=True, saves=True, ticks=18000),
    'configuration': dict(configTest=True, networkLeave=True, rounds=2, warmup=100, ticks=300),
    'murder40': dict(moving=True, murder=True, rounds=2),
    'fixed40': dict(rounds=2),
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def settings(case, patched):
    spec = SCENARIOS[case].copy()
    if patched and spec.get('networkLeave'):
        spec['admission'] = True
    if case == 'configuration' and not patched:
        raise ValueError("Only the candidate contains the admission task")
    return spec


def number(row, key):
    try:
        return int(row[key])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid or missing {key}: {row}") from exc


def validate_admission(folder, rounds, patched, stages):
    bursts = online.read_csv(folder / 'bursts.csv')
    samples = online.read_csv(folder / 'join-window.csv')
    # OnlineProbe schedules start in the join callback. Queued admissions run earlier
    # in the server tick, leaving eight post-join samples instead of the baseline's nine.
    joins, players, length = (20, 2, 28) if patched else (1, 40, 10)
    check(len(bursts) == rounds * (joins + 1), 'Incomplete or extra bursts')
    check(len(samples) == rounds * length, 'Incomplete or extra join-window samples')
    previous_leave = 0
    for i in range(rounds):
        n = i + 1
        batch = bursts[i * (joins + 1):n * (joins + 1)]
        window = samples[i * length:n * length]
        check(all(number(r, 'round') == n for r in batch + window), f'Unexpected admission round {n}')
        first = number(window[0], 'server_tick')
        check(previous_leave < first, f'Overlapping admission rounds at {n}')
        for offset, row in enumerate(window):
            check(number(row, 'server_tick') == first + offset, f'Join-window tick sequence in round {n}')
            check(min(number(row, k) for k in ('engine_ns', 'wall_to_end_ns', 'main_cpu_ns')) > 0
                  and number(row, 'allocated_bytes') >= 0, f'Invalid join-window counters in round {n}')
        for offset, row in enumerate(batch[:-1]):
            check(row.get('phase') == 'join' and number(row, 'players') == players,
                  f'Wrong admission batch in round {n}')
            check(number(row, 'server_tick') == first + offset
                  and number(row, 'engine_ns') == number(window[offset], 'engine_ns'),
                  f'Admission tick or engine time mismatch in round {n}')
        if patched:
            # Only the queued path records individual batches. Its join stage is their exact sum.
            for key in ('wall_ns', 'cpu_ns', 'allocated_bytes'):
                counts = [number(r, key) for r in batch[:-1]]
                check(min(counts) >= (0 if key == 'allocated_bytes' else 1)
                      and sum(counts) == number(stages[4 * i], key), f'Join stage {key} mismatch in round {n}')
        leave = batch[-1]
        previous_leave = number(leave, 'server_tick')
        check(leave.get('phase') == 'leave' and number(leave, 'players') == 40
              and previous_leave >= first + length and number(leave, 'engine_ns') > 0,
              f'Invalid closed connection batch in round {n}')


def validate_clock(samples, ticks):
    check(len(samples) == ticks + 1, 'Incomplete paced clock')
    first = number(samples[0], 'server')
    check(first < 6000 < number(samples[-1], 'server'), 'Paced window does not cover the save')
    previous = 0
    for i, row in enumerate(samples):
        check(number(row, 'tick') == i and number(row, 'server') == first + i, 'Clock sequence')
        elapsed = number(row, 'elapsed_ns')
        interval = number(row, 'interval_ns')
        check(elapsed >= 49_990_000 * i and (interval == 0 if i == 0 else interval == elapsed - previous > 0)
              and number(row, 'late_ns') == max(0, elapsed - 50_000_000 * i), f'Invalid pacing at tick {i}')
        previous = elapsed


def validate(folder, case, patched):
    spec = settings(case, patched)
    rows = online.summarize(folder, case, spec)
    stages = online.read_csv(folder / 'stages.csv')
    rounds = spec.get('rounds', 1)
    check(len(rows) == rounds and len(stages) == 4 * rounds, 'Incomplete or extra rounds or stages')
    for n, r in enumerate(rows, 1):
        check(r['round'] == n and r['players'] == 40 and r['reachable'] == 0, 'Round, player count or reachability')
        check([(number(s, 'round'), s.get('stage')) for s in stages[4 * (n-1):4 * n]]
              == [(n, name) for name in ('join', 'start', 'settle', 'leave')], f'Wrong stage sequence in round {n}')
    if spec.get('networkLeave'):
        validate_admission(folder, rounds, patched, stages)
    if spec.get('integrity'):
        check((folder / 'receipts.csv').read_text().splitlines() == ['1,40', '2,40', '3,40'], 'Missing save receipts')
    if spec.get('paced'):
        validate_clock(online.read_csv(folder / 'clock-1.csv'), spec['ticks'])
    return rows


def run_case(folder, case, patched, dist, probe):
    print(time.strftime('%H:%M:%S'), folder.name, 'start', flush=True)
    folder.mkdir()
    spec = settings(case, patched)
    flags = [f'-Dperf.{k}={str(v).lower()}' for k,v in spec.items()]
    online.launch(folder, dist, probe, [*flags, '-Dperf.verifyFixes=true'])
    rows = validate(folder, case, patched)
    online.views.write(folder / 'summary.json', rows)
    def values(k):
        return [r[k] for r in rows]
    print(folder.name, 'main CPU',round(statistics.mean(values('mainCpuMsPerTick')),3),
          'p99',round(statistics.median(values('p99Ms')),3),'max',round(max(values('maxMs')),2),
          'over50',sum(values('over50')),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', required=True, type=Path)
    parser.add_argument('--after', required=True, type=Path)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--repeat', action='store_true', help='Repeat save40 and paced40 in reverse order')
    parser.add_argument('--cases', choices=SCENARIOS, nargs='+',default=['configuration','save40','network40','fresh40','paced40','receipts40'])
    args = parser.parse_args()
    if len(args.cases) != len(set(args.cases)):
        parser.error('Duplicate cases')
    dist = [path.resolve(strict=True) for path in (args.before, args.after)]
    for folder in dist:
        online.artifacts(folder)
    (online.ROOT/'build').mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(dir=online.ROOT/'build', prefix='steady-'))
    print(output, flush=True)
    probe = online.fixture(output,args.offline)
    for case in args.cases:
        for patched in ([True] if case in ('configuration','receipts40') else [False,True]):
            run_case(output / (('after-' if patched else 'before-')+case),case,patched,dist[patched],probe)
    if args.repeat:
        for case in ('save40','paced40'):
            if case in args.cases:
                for patched in (True,False):
                    name = ('after-' if patched else 'before-') + case + '-b'
                    run_case(output / name, case, patched, dist[patched], probe)


if __name__ == '__main__':
    main()
