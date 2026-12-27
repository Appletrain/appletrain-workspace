"""Run a single isolated GameTest against remapped release JARs without starting a public server."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __package__:
    from . import run, views
else:
    import run, views
sys.path.insert(0, str(ROOT))
from verification.closeout import production


def artifacts(dist):
    expected = {m['mod_id'] for m in json.loads((ROOT / 'workspace.manifest.json').read_text())['mods']
                if m['status'] == 'active'}
    jars = sorted(dist.glob('*.jar'))
    ids = []
    for path in jars:
        with ZipFile(path) as jar:
            ids.append(json.loads(jar.read('fabric.mod.json'))['id'])
    if set(ids) != expected or len(ids) != len(expected):
        raise ValueError(f'Expected {len(expected)} unique workspace mods. Check {dist}')
    return jars, expected


def fixture(out, offline):
    cmd = ['gradlew.bat' if os.name == 'nt' else './gradlew', 'remapOnlineFixture', '--no-daemon',
           '--max-workers=3', '-PlifecycleGameTest', '-I', HERE / 'online/probe.init.gradle',
           f"-PonlineSource={HERE / 'online'}", f'-PonlineOut={out}']
    if offline:
        cmd.append('--offline')
    with (out / 'prepare.log').open('w') as log:
        subprocess.run(cmd, cwd=run.SRE, stdout=log, stderr=subprocess.STDOUT, check=True)
    return out / 'online-probe.jar'


def launch(folder, dist, probe, flags):
    jars, expected = artifacts(dist)
    deps = production.server_dependencies()
    deps.append(production.dependency('net.fabricmc.fabric-api', 'fabric-gametest-api-v1', '2.0.5+6fc22b9919'))
    mods = folder / 'mods'
    mods.mkdir()
    for path in [*deps, *jars, probe]:
        shutil.copyfile(path, mods / path.name)
    config = folder / 'config'
    (config / 'voicechat').mkdir(parents=True)
    (config / 'voicechat/voicechat-server.properties').write_text('bind_address=127.0.0.1\nport=0\n')
    (config / 'starrailexpress.json').write_text(json.dumps({'balanceProfile': run.GAME_PROFILE}))
    (config / 'npcai-server.json').write_text('{"web_bridge":{"enabled":false}}')
    (folder / 'loopback.hosts').write_text(views.HOSTS, encoding='ascii')
    cp = production.classpath(folder)
    vm = [*run.VM_DEFAULTS, *views.SERVER_FLAGS, '-XX:+UseG1GC', '-Xlog:gc*:file=gc.log', *flags]
    views.write(folder / 'inputs.json', {'flags': vm, 'java': subprocess.check_output(['java', '--version'],
                text=True).splitlines()[0], 'sha256': {j.name: run.digest(j) for j in mods.glob('*.jar')}})
    with (folder / 'run.log').open('w') as log:
        subprocess.run(['java', *vm, '-cp', cp, 'net.fabricmc.loader.impl.launch.knot.KnotServer', 'nogui'],
                       cwd=folder, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
    loaded = (folder / 'loaded.txt').read_text().splitlines()
    if not expected.issubset(loaded):
        raise ValueError(f'Missing server mods: {expected.difference(loaded)}')
    return expected


# One new JVM and world per case. Consecutive rounds intentionally share server state.
CASES = {
    'fixed20': dict(players=20, rounds=2),
    'fixed40': dict(rounds=2),
    'move40': dict(moving=True, rounds=2),
    'murder40': dict(moving=True, murder=True, rounds=2),
    'hurricane40': dict(murder=True, storm=True, ticks=600),
    'stormFixed': dict(storm=True, ticks=2000),
    'repeat40': dict(rounds=8, warmup=100, ticks=300),
    'rotate40': dict(rounds=8, rotate=True, warmup=100, ticks=300),
    'spikes40': dict(spikes=True, ticks=600),
    'otaku40': dict(otaku=True, rounds=4, ticks=2000, warmup=600),
    'save40': dict(saves=True, ticks=18000),
    'profile40': dict(murder=True, moving=True, ticks=12000, jfr=True),
}


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def tick_metrics(rows, ticks, players, murder, storm):
    if len(rows) != ticks or [r['tick'] for r in rows] != list(range(ticks)):
        raise ValueError('Tick sequence incomplete')
    for r in rows:
        if (min(r['mspt_ns'], r['cpu_ns'], r['heap_bytes']) <= 0
                or min(r['server_bytes'], r['jvm_bytes'], r['particles']) < 0
                or r['particles'] > r['packets'] or not 0 < r['roles'] <= players
                or (not murder and r['roles'] != players)):
            raise ValueError(f"Invalid counter or roster at {r['tick']}")
    if storm and not any(r['particles'] for r in rows):
        raise ValueError('Storm missing')
    ms = sorted(r['mspt_ns'] / 1e6 for r in rows)

    def avg(key):
        return statistics.mean(r[key] for r in rows)

    return dict(ticks=ticks, meanMs=statistics.mean(ms), p50Ms=statistics.median(ms),
                p95Ms=ms[math.ceil(ticks * .95) - 1], p99Ms=ms[math.ceil(ticks * .99) - 1],
                maxMs=ms[-1], over50=sum(t > 50 for t in ms),
                worstTick=max(rows, key=lambda r: r['mspt_ns'])['tick'],
                mainCpuMsPerTick=avg('cpu_ns') / 1e6, mainKiBPerTick=avg('server_bytes') / 1024,
                jvmKiBPerTick=avg('jvm_bytes') / 1024, packetsPerTick=avg('packets'),
                particlesPerTick=avg('particles'), peakSampledHeapMiB=max(r['heap_bytes'] for r in rows) / 2**20,
                minRoles=min(r['roles'] for r in rows))


def summarize(folder, case, spec=None):
    run.check_gametest(folder, 'onlineprobe.session')
    if spec is None:
        spec = CASES[case]
    players, ticks, rounds = (spec.get(k, default) for k, default in [('players', 40), ('ticks', 6000), ('rounds', 1)])
    murder = spec.get('murder', False)
    windows = read_csv(folder / 'windows.csv')
    memory = read_csv(folder / 'memory.csv')
    phases = ['active', 'end', 'empty'] + (['delayed'] if murder else [])
    expected = [(0, 'initial', 0)] + [(i, phase, players if phase in ('active', 'end') else 0)
                                    for i in range(1, rounds + 1) for phase in phases]
    if len(windows) != rounds or [(int(r['round']), r['phase'], int(r['online'])) for r in memory] != expected:
        raise ValueError('Incomplete rounds or failed disconnect')
    results = []
    for n, w in enumerate(windows, 1):
        if int(w['round']) != n or min(int(w[k]) for k in ('wall_ns', 'process_cpu_ns')) <= 0:
            raise ValueError('Window mismatch')
        if murder and (int(w['visual_bytes']) <= 0 or int(w['player_streams']) != players):
            raise ValueError('Missing replay streams')
        if (w['visual_full'] == 'true') != (0 <= int(w['first_full_tick']) <= ticks):
            raise ValueError('Inconsistent replay limit')
        rows = [{k: int(v) for k, v in r.items()} for r in read_csv(folder / f'ticks-{n}.csv')]
        stats = tick_metrics(rows, ticks, players, murder, spec.get('storm', False))
        stats.update(case=case, round=n, players=players, warmup=spec.get('warmup', 1200),
                     wallSeconds=int(w['wall_ns']) / 1e9, processCpuMsPerTick=int(w['process_cpu_ns']) / ticks / 1e6,
                     collections=int(w['gcs']), collectionMs=int(w['gc_ms']),
                     visualBytes=int(w['visual_bytes']), particleBytes=int(w['particle_bytes']),
                     firstFullTick=int(w['first_full_tick']))
        for r in memory:
            if int(r['round']) == n:
                stats[r['phase'] + 'HeapMiB'] = int(r['used_bytes']) / 2**20
                if r['phase'] == 'empty':
                    stats.update({k: int(r[k]) for k in ('retired', 'reachable', 'names', 'jetpack', 'network')})
        if spec.get('otaku'):
            roles = [r['role'] for r in read_csv(folder / 'roles.csv') if int(r['round']) == n]
            if len(roles) != players or roles.count('cheeserolepack:otaku') != int(n in (2, 3)):
                raise ValueError('Wrong Otaku roster')
        if spec.get('saves'):
            saves = read_csv(folder / 'saves.csv')
            if [int(r['server']) for r in saves] != [6000, 12000, 18000]:
                raise ValueError('Missing automatic saves')
            for r in saves:
                pos = int(r['tick'])
                if not 0 <= pos < ticks or not 0 < int(r['wall_ns']) <= rows[pos]['mspt_ns']:
                    raise ValueError('Save not aligned with engine clock')
            stats['saveMs'] = [int(r['wall_ns']) / 1e6 for r in saves]
        results.append(stats)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'dist', help='Directory with all workspace release JARs')
    parser.add_argument('--verify-fixes', action='store_true', help='Check optimized server behavior and real save receipts')
    parser.add_argument('--modern', type=int, choices=range(41), metavar='0..40',
                        help='Number of clients supporting the compact hurricane payload (default 40 with --verify-fixes)')
    parser.add_argument('--cases', choices=CASES, nargs='+', default=['fixed40'])
    parser.add_argument('--offline', action='store_true', help='Build test JAR with offline Gradle caches')
    args = parser.parse_args()
    if args.modern is not None and not args.verify_fixes:
        parser.error('--modern requires --verify-fixes')
    if len(args.cases) != len(set(args.cases)):
        parser.error('Duplicate cases')
    dist = args.dist.resolve(strict=True)
    artifacts(dist)
    (ROOT / 'build').mkdir(exist_ok=True)
    batch = Path(tempfile.mkdtemp(dir=ROOT / 'build', prefix='online-'))
    print(batch, flush=True)
    probe = fixture(batch, args.offline)
    for case in args.cases:
        print(case, flush=True)
        folder = batch / case
        folder.mkdir()
        flags = [f'-Dperf.{k}={str(v).lower()}' for k, v in CASES[case].items()]
        if args.verify_fixes:
            flags.append('-Dperf.verifyFixes=true')
            if args.modern is not None and CASES[case].get('storm'):
                flags.append(f'-Dperf.modern={args.modern}')
        launch(folder, dist, probe, flags)
        result = summarize(folder, case)
        views.write(folder / 'summary.json', result)
        print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
