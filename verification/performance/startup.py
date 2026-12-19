"""Export only timings from complete Core boot pairs, keeping network failures in the sample."""

import argparse
import csv
import json
from pathlib import Path
import re
import statistics

STAGES = ('clientInit', 'titleReady', 'menuInteractive', 'openLocal', 'firstWorldRender', 'entryInteractive')
PEAKS = ('rssPeakMiB', 'afterGcPeakMiB', 'directPeakMiB', 'pauseMaxMs')
FRAMES = re.compile(
    r'\[HabiLoadPerf\] === (GAME_BOOT|WORLD_ENTRY) [^\n]*?frames=(\d+)[^\n]*\n'
    r'\s*FrameGap\(ms\): [^\n]*?P95=([0-9.]+) P99=([0-9.]+) MAX=([0-9.]+)[^\n]*?>=100ms:(\d+)[^\n]*\n'
    r'\s*SelfRender\s*: [^\n]*?avg=([0-9.]+)ms MAX=([0-9.]+)ms')


def frame_summary(prefix, match):
    _, frames, p95, p99, maximum, stalls, avg_ui, max_ui = match
    return {prefix + 'Frames': int(frames), prefix + 'FrameP95Ms': float(p95), prefix + 'FrameP99Ms': float(p99),
            prefix + 'FrameMaxMs': float(maximum), prefix + 'AtLeast100Ms': int(stalls),
            prefix + 'UiAvgMs': float(avg_ui), prefix + 'UiMaxMs': float(max_ui)}


def memory_at_entry(directory, restart, entry_ms, recording):
    result = dict(afterGcPeakAtMs=None, afterGcBeforeEntryPeakMiB=None, afterGcBeforeEntryLastMiB=None,
                  afterGcBeforeEntryAgeMs=None, rssBeforeEntryLastMiB=None, rssBeforeEntryAgeMs=None)
    if recording is None:
        return result
    path = directory / ('restart-memory.csv' if restart else 'perf-memory.csv')
    with path.open(encoding='ascii') as source:
        samples = list(csv.DictReader(source))
    for column, name in (('after_gc_bytes', 'afterGc'), ('rss_bytes', 'rss')):
        values = [(int(s['uptime_ms']), int(s[column]) / 2**20) for s in samples if s[column]]
        peak = recording[name + 'PeakMiB']
        if not values and peak is None:
            continue
        if not values or peak is None or abs(max(v for _, v in values) - peak) > .001:
            raise ValueError(f'Inconsistent {column} in {path}')
        if name == 'afterGc':
            result['afterGcPeakAtMs'] = max(values, key=lambda pair: pair[1])[0]
        before = [(t, v) for t, v in values if t <= entry_ms]
        if before:
            timestamp, value = max(before)
            result[name + 'BeforeEntryLastMiB'] = round(value, 3)
            result[name + 'BeforeEntryAgeMs'] = entry_ms - timestamp
            if name == 'afterGc':
                result['afterGcBeforeEntryPeakMiB'] = round(max(v for _, v in before), 3)
    return result


def read_trial(root, pair, variant, restart, jfr):
    directory = root / f'{variant}-{pair}'
    summary = directory / ('restart.json' if restart else 'summary.json')
    data = json.loads(summary.read_text(encoding='utf-8'))
    if (data['pair'], data['variant'], data['restart']) != (pair, variant, restart):
        raise ValueError(f'Unexpected trial in {summary}')
    stages = {k: data['stagesMs'][k] for k in STAGES}
    if (any(type(ms) is not int or ms <= 0 for ms in stages.values())
            or sorted(stages.values()) != list(stages.values())
            or data['entryMs'] != stages['entryInteractive'] - stages['openLocal'] or data['entryMs'] <= 0):
        raise ValueError(f'Invalid milestones in {summary}')
    log = (directory / ('restart.log' if restart else 'run.log')).read_text(encoding='utf-8', errors='replace')
    frames = FRAMES.findall(log)
    if [m[0] for m in frames] != ['GAME_BOOT', 'WORLD_ENTRY'] or '[HabiReload]' in log:
        raise ValueError(f'Expected one boot and one entry without diagnostic logging in {summary}')
    recording = data['wholeRecording']
    if (recording is not None) != jfr:
        raise ValueError(f'Inconsistent recording mode in {summary}')
    waits = recording['dataSyncMainParkMs'] if jfr else []
    return {'pair': pair, 'core': variant, 'cache': 'warm' if restart else 'fresh', 'jfr': jfr,
            **stages, 'entryMs': data['entryMs'], **frame_summary('boot', frames[0]), **frame_summary('entry', frames[1]),
            'dataSyncParkSamples': len(waits) if jfr else None,
            'dataSyncMainParkMs': round(sum(waits), 3) if waits else None,
            'networkFailure': 'failed to connect to mojang session server' in log,
            **{k: recording[k] if jfr else None for k in PEAKS},
            **memory_at_entry(directory, restart, stages['entryInteractive'], recording)}


def collect(root):
    lock = json.loads((root / 'inputs.json').read_text(encoding='utf-8'))
    if (lock['mode'] != 'client' or not lock['baselineCoreSha256'] or lock['trace'] or lock['scene']
            or lock['music'] or lock['repetitions'] < 1):
        raise ValueError('Expected a startup comparison using --client --baseline-core')
    rows = []
    for pair in range(1, lock['repetitions'] + 1):
        for variant in (('baseline', 'client') if pair % 2 else ('client', 'baseline')):
            for restart in ((False, True) if lock['warm'] else (False,)):
                rows.append(read_trial(root, pair, variant, restart, lock['jfr']))
    return rows


def describe(rows):
    for cache in ('fresh', 'warm'):
        group = [row for row in rows if row['cache'] == cache]
        failed = {row['pair'] for row in group if row['networkFailure']}
        if not group:
            continue
        print(f'{cache} pairs with a DataSync connection error: {sorted(failed)}')
        for exclude in (False, True) if failed else (False,):
            for variant in ('baseline', 'client'):
                trials = [r for r in group if r['core'] == variant and not (exclude and r['pair'] in failed)]
                if not trials:
                    continue
                label = 'matched without connection errors' if exclude else 'all'
                print(f'{variant} {label} (n={len(trials)})')
                for key in ('menuInteractive', 'entryMs', 'bootFrameP99Ms', 'entryFrameP99Ms', 'dataSyncMainParkMs', *PEAKS):
                    values = [r[key] for r in trials if r[key] is not None]
                    if values:
                        print(f'  {key} {statistics.median(values):g} [{min(values):g}, {max(values):g}]')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    root = parser.parse_args().directory
    rows = collect(root)
    with (root / 'startup.csv').open('w', encoding='ascii', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    describe(rows)
