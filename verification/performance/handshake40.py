"""Compare 40 simultaneous configuration responses and next-tick ACKs over four login cycles."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

if __package__:
    from . import online
else:
    import online


def fixture(out, offline):
    command = ['gradlew.bat' if os.name == 'nt' else './gradlew', 'remapOnlineFixture', '--no-daemon',
               '--max-workers=3', '-PlifecycleGameTest', '-I', online.HERE / 'online/probe.init.gradle',
               f"-PonlineSource={online.HERE / 'handshake'}", f'-PonlineOut={out}']
    if offline:
        command.append('--offline')
    with (out / 'prepare.log').open('w') as log:
        subprocess.run(command, cwd=online.run.SRE, stdout=log, stderr=subprocess.STDOUT, check=True)
    return out / 'online-probe.jar'


def summarize(folder, patched):
    online.run.check_gametest(folder, 'handshakeprobe.handshake')
    rows = online.read_csv(folder / 'handshake.csv')
    batch = 2 if patched else 40
    ticks = 40 // batch
    length = ticks + 5  # prepare, packs, ACKs, two full ticks at 40, leave
    if len(rows) != 4 * length:
        raise ValueError(f'Unexpected handshake length in {folder}')
    result = []
    last = -1
    for n in range(1, 5):
        window = rows[(n-1)*length:n*length]
        first = int(window[0]['server_tick'])
        phases = ['prepare', 'packs'] + ['join'] * ticks + ['hold', 'hold', 'leave']
        for i, row in enumerate(window):
            exiting = i == length - 1
            expected = dict(round=n, server_tick=first+i, known_packs=40 if i == 1 else 0,
                            finish=batch if 1 <= i <= ticks else 0, ack=batch if 2 <= i <= ticks+1 else 0,
                            online=0 if exiting else min(40, max(i-1, 0)*batch),
                            connections=0 if exiting else 40, verified=40 if exiting else 0)
            if (first <= last or row['phase'] != phases[i] or int(row['engine_ns']) <= 0
                    or any(int(row[k]) != v for k, v in expected.items())):
                raise ValueError(f'Unexpected handshake counters in {folder.name}, round {n}, offset {i}: {row}')
        last = first + length - 1
        ms = [int(row['engine_ns']) / 1e6 for row in window]
        ack = ms[2:2+ticks]
        result.append(dict(round=n, firstServerTick=first, ackTicks=ticks, maxAckPerTick=batch,
                           prepareMs=ms[0], knownPacksMs=ms[1], peakAckTickMs=max(ack),
                           totalAckTickMs=sum(ack), peakThroughJoinMs=max(ms[:2+ticks]),
                           over50ThroughJoin=sum(t > 50 for t in ms[:2+ticks]), leaveMs=ms[-1],
                           verified=int(window[-1]['verified'])))
    return result


def run_case(folder, dist, probe, patched):
    folder.mkdir()
    online.launch(folder, dist, probe, [])
    result = summarize(folder, patched)
    online.views.write(folder / 'summary.json', result)
    print(folder.name, json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', required=True, type=Path)
    parser.add_argument('--after', required=True, type=Path)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    before, after = args.before.resolve(strict=True), args.after.resolve(strict=True)
    for dist in (before, after):
        online.artifacts(dist)
    build = online.ROOT / 'build'
    build.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=build, prefix='handshake-'))
    print(out, flush=True)
    probe = fixture(out, args.offline)
    run_case(out / 'before', before, probe, False)
    run_case(out / 'after', after, probe, True)


if __name__ == '__main__':
    main()
