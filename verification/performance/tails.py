"""Join main-thread JFR samples to the slowest events in one or more paired.py --jfr batches."""
import argparse
from bisect import bisect_right
from itertools import accumulate
import json
import math
from pathlib import Path
import subprocess
import tempfile

if __package__:
    from . import capture
else:
    import capture


def attribute(raw, samples):
    """Tick work ends at the measured tick end. Exclude the GameTest wait between work spans."""
    ends = list(accumulate(raw['gapsNs']))
    work = ([a + b for a, b in zip(raw['ticksNs'], raw['tailsNs'])]
            if raw['side'] == 'server' else raw['gapsNs'])
    order = sorted(range(len(work)), key=work.__getitem__, reverse=True)
    result = {}
    for pct in (1, 5):
        slow = set(order[:math.ceil(len(work) * pct / 100)])
        hits = set()
        counts = {}
        for time, kind, bucket in samples:
            index = bisect_right(ends, time)
            if time < 0 or index not in slow or time < ends[index] - work[index]:
                continue
            hits.add(index)
            group = counts.setdefault(kind, {})
            group[bucket] = group.get(bucket, 0) + 1
        result[str(pct)] = dict(events=len(slow), sampledEvents=len(hits), samples=counts)
    return result


def analyze(batches):
    jobs, windows = [], {}
    for batch in batches:
        scenarios = sorted(batch.glob('*-*/summary.json'))
        capture.require(scenarios, f'No paired captures in {batch}')
        for path in scenarios:
            folder = path.parent
            row = capture.read(path)
            for side in ('server', 'client') if row['clients'] else ('server',):
                raw_file, = (folder / side / 'appletrain-perf').glob('*.json')
                raw = capture.read(raw_file)
                expected = row['server'] if side == 'server' else row['clients'][0]
                capture.require(raw['run'] == row['run'] and capture.metrics(raw, side) == {
                    k: v for k, v in expected.items() if k != 'startOffsetMs'}, f'Capture mismatch in {folder}')
                key = raw['run'] + '/' + side
                capture.require(key not in windows, 'Duplicate run')
                recording = folder / side / 'perf.jfr'
                capture.require(recording.is_file() and not any(c in str(recording) for c in '\n\r'),
                                f'Missing or invalid JFR path for {key}')
                windows[key] = (raw, [])
                jobs.append(f"{key}\t{raw['threadId']}\t{raw['epochMs']}\t{sum(raw['gapsNs'])}\t{recording}\n")
    with tempfile.TemporaryDirectory() as tmp:
        manifest = Path(tmp) / 'recordings.tsv'
        manifest.write_text(''.join(jobs), encoding='utf-8')
        data = subprocess.check_output(['java', '-Xmx768m', Path(__file__).with_name('TailStacks.java'), manifest],
                                       text=True)
    for line in data.splitlines():
        key, time, kind, bucket = line.split('\t')
        windows[key][1].append((int(time), kind, bucket))
    return {key: attribute(*window) for key, window in windows.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batches', type=Path, nargs='+')
    print(json.dumps(analyze(parser.parse_args().batches), sort_keys=True, indent=2))
