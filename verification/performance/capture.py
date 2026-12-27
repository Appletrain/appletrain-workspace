"""Validate one matched QA window or compare repeat batches. No external dependencies."""
import argparse
import json
import math
from pathlib import Path
import statistics
import uuid

if __package__:
    from . import timeline
else:
    import timeline


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def distribution(values):
    ordered = sorted(values)
    n = len(ordered)
    return dict(samples=n, meanMs=statistics.mean(ordered) / 1e6,
                **{f'p{p}Ms': ordered[math.ceil(n * p / 100) - 1] / 1e6 for p in (50, 95, 99)},
                maxMs=ordered[-1] / 1e6, over50ms=sum(x > 50_000_000 for x in ordered),
                atLeast100ms=sum(x >= 100_000_000 for x in ordered))


def integer(value, minimum=0):
    return type(value) is int and minimum <= value <= 2**63 - 1


def thread_costs(data, ordered_by):
    """Use the same slow events for wall and CPU time. Their independent percentiles cannot be subtracted."""
    cpu, span = data.get('cpuNs'), data.get('spanNs')
    require(isinstance(cpu, list) and isinstance(span, list) and len(cpu) == len(span) == len(ordered_by)
            and all(integer(t) for t in cpu) and any(cpu) and all(integer(t, 1) for t in span),
            'Invalid thread CPU clock or interval')
    if data['side'] == 'client':
        require(span == data['gapsNs'], 'Frame clock mismatch')
    order = sorted(range(len(cpu)), key=ordered_by.__getitem__, reverse=True)
    result = dict(cpu=distribution(cpu), measuredSpan=distribution(span))
    for percent in (1, 5):
        slow = order[:math.ceil(len(cpu)*percent/100)]
        wall = sum(span[i] for i in slow)
        active = sum(cpu[i] for i in slow)
        result[f'slowest{percent}Pct'] = dict(samples=len(slow), meanWallMs=wall/1e6/len(slow),
                                              meanCpuMs=active/1e6/len(slow), cpuShare=active/wall)
    return result


def metrics(data, side):
    require(type(data['schema']) is int and data['schema'] == 1 and data['side'] == side
            and integer(data['threadId'], 1), 'Unexpected capture type or thread')
    require(str(uuid.UUID(data['run'])) == data['run'], 'Invalid run ID')
    seconds = data['seconds']
    require(integer(seconds, 5) and seconds <= 300 and integer(data['warmup'], 1)
            and data['warmup'] <= 120 and integer(data['epochMs'], 1), 'Invalid sampling window')
    gaps, ticks = data['gapsNs'], data['ticksNs']
    require(isinstance(gaps, list) and isinstance(ticks, list) and gaps
            and len(gaps) <= (seconds + 1) * (200 if side == 'server' else 1000)
            and all(integer(n, 1) for n in gaps) and all(integer(n, 1) for n in ticks),
            'Invalid interval')
    elapsed = sum(gaps)
    require(elapsed - gaps[-1] < seconds * 10**9 <= elapsed, 'Truncated or extended window')
    require(len(ticks) == (len(gaps) if side == 'server' else 0), 'Missing or extra ticks')
    require(all(integer(data[k]) for k in ('minPlayers', 'maxPlayers', 'clients'))
            and data['minPlayers'] <= data['maxPlayers'], 'Invalid roster')
    if side == 'client':
        require(data['minPlayers'] == data['maxPlayers'] == data['clients'] == 0, 'Invalid client roster')
    tails = data['tailsNs']
    require(isinstance(tails, list) and len(tails) == len(ticks) and all(integer(n) for n in tails),
            'Invalid END_SERVER_TICK intervals')
    before, after = data['before'], data['after']

    def delta(key):
        a, b = before[key], after[key]
        require(integer(a, -1) and integer(b, -1) and (a == b == -1 or 0 <= a <= b),
                f'Invalid {key} counter')
        return b - a if a >= 0 else None

    allocated = delta('bytes')
    require(integer(before['heap']) and integer(after['heap']), 'Invalid heap reading')
    result = dict(gaps=distribution(gaps), seconds=elapsed / 1e9,
                  mainBytesPerSample=None if allocated is None else allocated / len(gaps),
                  gcCount=delta('gcCount'), gcCollectionMs=delta('gcMs'),
                  heapStartMiB=before['heap'] / 2**20, heapEndMiB=after['heap'] / 2**20)
    if ticks:
        result.update(mspt=distribution(ticks), endCallbacks=distribution(tails),
                      work=distribution([a+b for a, b in zip(ticks, tails)]),
                      tps=len(ticks) * 1e9 / elapsed,
                      players=[data['minPlayers'], data['maxPlayers']])
    else:
        result.update(fps=len(gaps) * 1e9 / elapsed)
    if 'cpuNs' in data or 'spanNs' in data:
        result['threadCpu'] = thread_costs(data, [a+b for a, b in zip(ticks, tails)] if ticks else gaps)
    return result


def summarize(server, clients):
    result = dict(run=server['run'], server=metrics(server, 'server'), clients=[])
    require(len(clients) == server['clients'], 'Expected one capture per subscribed client')
    for index, client in enumerate(clients):
        require(client not in clients[:index], 'Duplicate client capture')
        require(all(client[k] == server[k] for k in ('run', 'seconds', 'warmup')), 'Unmatched windows')
        row = metrics(client, 'client')
        row['startOffsetMs'] = client['epochMs'] - server['epochMs']
        result['clients'].append(row)
    return result


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def compare(old, new):
    """Compare repeated runs of the same automatic fixture, never mix client modes."""
    require(old['fixture'] == new['fixture'], 'Different workloads or runtimes')
    fixture = old['fixture']
    paths = ['server.work.p95Ms', 'server.work.p99Ms', 'server.gaps.p99Ms', 'server.mainBytesPerSample']
    if fixture['linked']:
        paths += ['client.gaps.p95Ms', 'client.gaps.p99Ms', 'client.mainBytesPerSample']

    def measurements(batch):
        samples = {}
        ids = set()
        for row in batch['runs']:
            size, maximum = row['server']['players']
            require(size == maximum and size in fixture['players'] and row['run'] not in ids
                    and len(row['clients']) == int(fixture['linked']), 'Roster mismatch or duplicate')
            ids.add(row['run'])
            group = samples.setdefault(size, {path: [] for path in paths})
            for path in paths:
                keys = path.split('.')
                value = row['server'] if keys[0] == 'server' else row['clients'][0]
                for k in keys[1:]:
                    value = value[k]
                require(type(value) in (float, int) and value > 0 and math.isfinite(value), 'Missing metric')
                group[path].append(value)
        require(set(samples) == set(fixture['players']) and
                all(len(v) == fixture['repeats'] for group in samples.values() for v in group.values()),
                'Incomplete batch')
        return samples

    baseline, trial = measurements(old), measurements(new)
    require({row['run'] for row in old['runs']}.isdisjoint(row['run'] for row in new['runs']),
            'Do not reuse runs across batches')
    result = {}
    for size, metrics_by_path in baseline.items():
        result[size] = {}
        for path, values in metrics_by_path.items():
            current = trial[size][path]
            a, b = statistics.median(values), statistics.median(current)
            result[size][path] = dict(baseline=a, current=b, deltaPct=(b/a - 1) * 100,
                                      baselineRange=[min(values), max(values)],
                                      currentRange=[min(current), max(current)],
                                      investigate=b > a * 1.05)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path, help='Server JSON first, then client JSON(s)')
    parser.add_argument('--compare', action='store_true', help='Supply two automatic summary.json files')
    parser.add_argument('--html', type=Path, help='Write a new standalone report from raw captures')
    args = parser.parse_args()
    if args.html and args.compare:
        parser.error('HTML requires raw capture files')
    if len({path.resolve() for path in args.files}) != len(args.files):
        parser.error('Duplicate input')
    if args.compare and len(args.files) != 2:
        parser.error('Expected baseline and candidate')
    rows = [read(p) for p in args.files]
    result = compare(*rows) if args.compare else summarize(rows[0], rows[1:])
    if args.html:
        page = timeline.render(rows[0], rows[1:], result)
        with args.html.open('x', encoding='utf-8') as stream:
            stream.write(page)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
