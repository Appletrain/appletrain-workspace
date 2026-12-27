"""Run isolated Appletrain performance probes. All state and raw recordings stay under build/."""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRE = ROOT / 'mods/star-rail-express'
GAME_PROFILE = 'PRODUCTION_V5'
VM_DEFAULTS = ('-Xmx3G', '-Dmax.bg.threads=3')
QUOTAS = {'A': (256, 512), 'B': (128, 512), 'C': (256, 256), 'D': (128, 256)}


def prepare(output, client, *, sre=SRE, source=None, paired=False, sre_only=False, online=False):
    cp = output / ('client.args' if client else 'server.args')
    wrapper = 'gradlew.bat' if os.name == 'nt' else './gradlew'
    with (output / 'prepare.log').open('w', encoding='utf-8') as log:
        subprocess.run([wrapper, 'preparePerformance', '--no-daemon', '-Ponline' if online else '--offline',
                        '--max-workers=1' if source else '--max-workers=4',
                        '--console=plain', '-PlifecycleClientTest' if client else '-PlifecycleGameTest',
                        *([] if sre_only else ['-I', HERE.parent / 'closeout/all.init.gradle']),
                        *(['-PperfPaired', f'-PperfWorkspace={sre.parents[1]}',
                           f'-PperfManifest={output / "mods.json"}'] if paired else []),
                        '-I', HERE / 'perf.init.gradle',
                        *([f'-PperfSource={source}'] if source else []),
                        f'-PperfClasspath={cp}'], cwd=sre, stdout=log, stderr=subprocess.STDOUT, check=True)
    return cp


def digest(path):
    with path.open('rb') as stream:
        sha = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(chunk)
        return sha.hexdigest()


def manifest(output, cp, args):
    paths = cp.read_text(encoding='utf-8').splitlines()[1].strip('"').split(os.pathsep)
    lock = {'system': platform.system(), 'arch': platform.machine(), 'cpuCount': os.cpu_count(),
            'java': subprocess.run(['java', '-version'], text=True, capture_output=True, check=True).stderr.splitlines()[0],
            'profile': 'PRODUCTION_V5', 'heap': '3G',
            'jfr': not (args.no_jfr or args.records or args.probe or args.check_skins), 'trace': args.trace,
            'mode': next((name for name in ('records', 'probe', 'client', 'check_skins') if getattr(args, name)), 'server'),
            'warm': args.warm, 'baselineCoreSha256': digest(args.baseline_core) if args.baseline_core else None,
            'scene': args.scene, 'music': args.music, 'repetitions': args.pairs, 'players': args.players, 'ticks': args.ticks, 'warmup': args.warmup,
            'dist': {jar.name: digest(jar) for jar in sorted((ROOT / 'dist').glob('*.jar'))},
            'runtimeJars': [{'name': jar.name, 'sha256': digest(jar)} for jar in map(Path, paths) if jar.is_file() and jar.suffix == '.jar']}
    (output / 'inputs.json').write_text(json.dumps(lock, indent=2) + '\n', encoding='utf-8')


def java_command(directory, cp, client, vm_args, game_args, recording, preferences=None, restart=False, *,
                 sre=SRE, profile=GAME_PROFILE):
    side = 'client' if client else 'server'
    config = directory / 'config'
    config.mkdir(exist_ok=restart)
    if client and not restart:
        options = 'version:3955\nonboardAccessibility:false\n'
        if (directory / 'resourcepacks/perfNavy').is_dir():
            options += 'resourcePacks:["vanilla","fabric","file/perfNavy"]\n'
        (directory / 'options.txt').write_text(options, encoding='ascii')
    if preferences is not None:
        (config / 'habitrain_core-client.json').write_text(json.dumps(preferences, indent=2) + '\n', encoding='utf-8')
    (config / 'starrailexpress.json').write_text(json.dumps({'balanceProfile': profile}, separators=(',', ':')),
                                                encoding='utf-8')
    (config / 'npcai-server.json').write_text('{"web_bridge":{"enabled":false}}', encoding='utf-8')
    (config / 'voicechat').mkdir(exist_ok=restart)
    (config / 'voicechat/voicechat-server.properties').write_text('bind_address=127.0.0.1\nport=0\n', encoding='ascii')
    command = ['java', '@' + str(cp), *VM_DEFAULTS,
               '-Dfabric.dli.config=' + str(sre / '.gradle/loom-cache/launch.cfg'), '-Dfabric.dli.env=' + side,
               '-Dfabric.dli.main=net.fabricmc.loader.impl.launch.knot.Knot' + side.title(), *vm_args]
    name = 'restart' if restart else 'perf'
    if recording:
        command += [f'-XX:StartFlightRecording=filename={name}.jfr,settings=profile,dumponexit=true']
    return [*command, 'net.fabricmc.devlaunchinjector.Main', *game_args]


def run_java(directory, cp, client, vm_args, game_args, recording, preferences=None, restart=False, *,
             sre=SRE, profile=GAME_PROFILE):
    command = java_command(directory, cp, client, vm_args, game_args, recording, preferences, restart,
                           sre=sre, profile=profile)
    name = 'restart' if restart else 'perf'
    with (directory / ('restart.log' if restart else 'run.log')).open('w', encoding='utf-8') as log:
        subprocess.run(command, cwd=directory, env={**os.environ, 'ALSOFT_DRIVERS': 'null'},
                       stdout=log, stderr=subprocess.STDOUT, timeout=1200, check=True)
    if not recording:
        return None
    result = subprocess.run(['java', HERE / 'JfrSummary.java', directory / f'{name}.jfr', directory / f'{name}-memory.csv'],
                            cwd=directory, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def check_gametest(directory, expected='skinscanbenchmark.activewindow'):
    cases = ET.parse(directory / 'reports/perf.xml').findall('.//testcase')
    if len(cases) != 1 or any(cases[0].find(status) is not None for status in ('failure', 'error', 'skipped')):
        raise ValueError(f'Expected one successful GameTest in {directory.name}')
    if cases[0].get('name') != expected:
        raise ValueError('Unexpected GameTest')


def tick_summary(directory, samples, *, expected='skinscanbenchmark.activewindow'):
    check_gametest(directory, expected)
    with (directory / 'ticks.csv').open(encoding='ascii') as source:
        rows = list(csv.DictReader(source))
    if len(rows) != samples:
        raise ValueError('Incomplete tick window')
    times = sorted(int(row['mspt_ns']) for row in rows)
    intervals = [int(row['elapsed_ns']) for row in rows]
    if min(intervals) <= 0 or any(int(row[k]) < 0 for row in rows for k in ('server_bytes', 'jvm_bytes')):
        raise ValueError('Non-monotonic clock or allocation counter')
    elapsed = sum(intervals) / 1e9
    server = sum(int(row['server_bytes']) for row in rows)
    total = sum(int(row['jvm_bytes']) for row in rows)
    if elapsed <= 0 or times[0] <= 0 or server <= 0 or total < server:
        raise ValueError('Invalid timer or allocation counters')
    return {'samples': samples, 'wallSeconds': round(elapsed, 3), 'over50ms': sum(t > 50_000_000 for t in times),
            'maxMs': times[-1] / 1e6, 'p95Ms': times[math.ceil(samples * .95) - 1] / 1e6,
            'p99Ms': times[math.ceil(samples * .99) - 1] / 1e6, 'serverThreadBytesPerTick': round(server / samples, 1),
            'jvmBytesPerTick': round(total / samples, 1), 'jvmMiBPerSecond': round(total / elapsed / 2**20, 3)}


def benchmark(output, cp, args):
    for players in args.players:
        for pair in range(1, args.pairs + 1):
            for mode in (['legacy', 'indexed'] if pair % 2 else ['indexed', 'legacy']):
                directory = output / f'{players}-{pair}-{mode}'
                directory.mkdir()
                print(f'Running {directory.name}', flush=True)
                vm = ['-Dfabric-api.gametest', '-Dfabric-api.gametest.report-file=reports/perf.xml',
                      f'-Dperf.players={players}', f'-Dperf.warmup={args.warmup}', f'-Dperf.ticks={args.ticks}',
                      '-Dhabitrain.perf.skin.legacy=' + str(mode == 'legacy').lower()]
                if args.trace:
                    vm.append('-Dhabitrain.perf.skin=true')
                recording = run_java(directory, cp, False, vm, ['nogui'], not args.no_jfr)
                result = {'players': players, 'mode': mode, 'pair': pair, 'warmup': args.warmup,
                          'window': tick_summary(directory, args.ticks), 'wholeRecording': recording}
                save(directory, result)


def save(directory, result, restart=False):
    path = directory / ('restart.json' if restart else 'summary.json')
    path.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result), flush=True)


def scenes(directory, group):
    config = json.loads((directory / 'config/habitrain_core-client.json').read_text(encoding='utf-8'))
    cfg = config['scenePerformance']
    if (cfg['memoryCacheQuotaMiB'], cfg['meshCacheQuotaMiB']) != QUOTAS[group]:
        raise ValueError('Unexpected scene quotas')
    with (directory / 'scenes.csv').open(encoding='ascii') as source:
        visits = [{k: float(v) if k.endswith('_ms') else int(v) for k, v in row.items()} for row in csv.DictReader(source)]
    if [v['visit'] for v in visits] != list(range(1, 8)):
        raise ValueError('Expected six scenes and a revisit')
    for visit in visits:
        if visit['frames'] < 20 or not 0 <= visit['decode_hits'] <= 3 or any(
                not math.isfinite(visit[k]) or visit[k] <= 0 for k in (
                    'load_ms', 'decoded_bytes', 'mesh_estimate_bytes', 'uploaded_bytes', 'frame_p99_ms')):
            raise ValueError('Missing scene load, mesh upload or frame data')
    return {'group': group, 'visits': visits,
            'decodedPeakMiB': max(v['decoded_bytes'] for v in visits) / 2**20,
            'meshEstimatePeakMiB': max(v['mesh_estimate_bytes'] for v in visits) / 2**20,
            'firstSixMedianMs': statistics.median(v['load_ms'] for v in visits[:6])}


def baseline_classpath(cp, baseline):
    lines = cp.read_text(encoding='utf-8').splitlines()
    paths = lines[1].strip('"').split(os.pathsep)
    matches = [i for i, path in enumerate(paths) if Path(path).name.startswith('habitrain_core-')
               and Path(path).name.endswith('-dev.jar')]
    replacement = baseline.resolve(strict=True).as_posix()
    if len(matches) != 1 or Path(paths[matches[0]]).name != baseline.name or any(
            c in replacement for c in ['"', '\n', '\r', os.pathsep]):
        raise ValueError('Expected a same-version Core dev JAR from the baseline workspace')
    paths[matches[0]] = replacement
    result = cp.with_name('baseline.args')
    result.write_text('-classpath\n"' + os.pathsep.join(paths) + '"\n', encoding='utf-8')
    return result


def music_pack(directory, stream):
    root = directory / 'resourcepacks/perfNavy'
    assets = root / 'assets/vanilla_override'
    assets.mkdir(parents=True)
    meta = {'pack': {'pack_format': 34, 'description': 'Red Navy playback test'}}
    sounds = {'red_navy': {'replace': True, 'sounds': [{'name': 'vanilla_override:red_navy', 'stream': stream}]}}
    (root / 'pack.mcmeta').write_text(json.dumps(meta), encoding='utf-8')
    (assets / 'sounds.json').write_text(json.dumps(sounds), encoding='utf-8')


def client_probe(output, cp, args):
    preferences = json.loads(args.client_config.read_text(encoding='utf-8-sig')) if args.client_config else {}
    if args.scene:
        memory, mesh = QUOTAS[args.scene]
        preferences.setdefault('scenePerformance', {}).update(memoryCacheQuotaMiB=memory, meshCacheQuotaMiB=mesh)
    variants = [('client', cp)]
    if args.baseline_core:
        variants.insert(0, ('baseline', baseline_classpath(cp, args.baseline_core)))
    for i in range(args.pairs):
        for variant, classpath in (reversed(variants) if i % 2 else variants):
            directory = output / f'{variant}-{i + 1}'
            directory.mkdir()
            for restart in ([False, True] if args.warm else [False]):
                print(f'Running {directory.name} restart={restart}', flush=True)
                vm = ['-Dhabitrain.perf.reload=true'] if args.trace else []
                if args.scene:
                    vm.append('-Dperf.scenes=true')
                if args.music:
                    music_pack(directory, args.music == 'stream')
                    vm.append('-Dperf.music=' + args.music)
                if restart:
                    vm.append('-Dperf.restart=true')
                recording = run_java(directory, classpath, True, vm,
                                     ['--username', 'ClientProbe', '--width', '1280', '--height', '720'],
                                     not args.no_jfr, preferences or None, restart)
                stages_path = directory / ('restart.csv' if restart else 'stages.csv')
                with stages_path.open(encoding='ascii') as source:
                    stages = {row['stage']: int(row['uptime_ms']) for row in csv.DictReader(source)}
                if not (0 < stages['clientInit'] < stages['titleReady'] <= stages['menuInteractive']
                        <= stages['openLocal'] < stages['firstWorldRender'] <= stages['entryInteractive']):
                    raise ValueError('Invalid client milestone order')
                summary = {'variant': variant, 'pair': i + 1, 'restart': restart, 'stagesMs': stages,
                           'entryMs': stages['entryInteractive'] - stages['openLocal'], 'wholeRecording': recording}
                if args.scene:
                    summary['scene'] = scenes(directory, args.scene)
                if args.music:
                    with (directory / 'music.csv').open(encoding='ascii') as source:
                        events = [row['event'] for row in csv.DictReader(source)]
                    if (events.count('active') != 10 or events.count('stopped') != 9 or events.count('reloaded') != 1
                            or events[-1] != 'disconnected'):
                        raise ValueError('Incomplete Red Navy playback coverage')
                    summary['music'] = args.music
                save(directory, summary, restart)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--client', action='store_true', help='Graphical boot and integrated world instead of server tests')
    mode.add_argument('--check-skins', action='store_true', help='Test disconnect, profile load failure and mail compensation')
    mode.add_argument('--records', action='store_true', help='Measure repair with empty, intact and truncated synthetic indices')
    mode.add_argument('--probe', action='store_true', help='Check DataSync call sites and run an isolated HTTP timeout simulation')
    parser.add_argument('--baseline-core', type=Path, help='Alternate a saved Core dev JAR with the current one')
    parser.add_argument('--warm', action='store_true', help='Restart each client in its directory with a fresh flat world')
    parser.add_argument('--client-config', type=Path, help='Read-only source of client preferences for isolated trials')
    parser.add_argument('--music', choices=['buffered', 'stream'], help='Red Navy playback in an isolated resource pack')
    parser.add_argument('--scene', choices='ABCD', help='Apply the performance-plan scene quotas in the test copy')
    parser.add_argument('--players', type=int, nargs='+', default=[20, 40], choices=[20, 40])
    parser.add_argument('--pairs', type=int, default=3)
    parser.add_argument('--warmup', type=int, default=600)
    parser.add_argument('--ticks', type=int, default=6000)
    parser.add_argument('--trace', action='store_true', help='Diagnostic logging, changes timing')
    parser.add_argument('--no-jfr', action='store_true')
    args = parser.parse_args()
    if args.pairs < 1 or args.warmup < 1 or args.ticks < 1 or args.warmup + args.ticks > 7500:
        parser.error('Invalid pair count or sample window')
    if len(set(args.players)) != len(args.players):
        parser.error('Specify each player count once')
    if args.warm and args.scene:
        parser.error('Run scene rotations separately from warm boot trials')
    if args.music and (args.scene or args.warm or args.baseline_core):
        parser.error('Use a separate run for music')
    if args.baseline_core and (args.trace or args.scene):
        parser.error('Compare Core boot times without diagnostic logging or scene rotations')
    if not args.client and (args.client_config or args.scene or args.baseline_core or args.warm or args.music):
        parser.error('Client preferences require --client')
    (ROOT / 'build').mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix='performance-', dir=ROOT / 'build'))
    print(output.relative_to(ROOT), flush=True)
    cp = prepare(output, args.client)
    manifest(output, cp, args)
    if args.check_skins:
        vm = ['-Dfabric-api.gametest', '-Dfabric-api.gametest.report-file=reports/perf.xml', '-Dperf.checkSkins=true']
        run_java(output, cp, False, vm, ['nogui'], False)
        check_gametest(output)
        if '[SkinLifecycle] role, rollback, disconnect, reconnect, corrupt profile passed' not in (
                output / 'run.log').read_text(encoding='utf-8', errors='replace'):
            raise ValueError('Missing skin lifecycle assertions')
        save(output, {'skinLifecycle': 'passed'})
    elif args.records or args.probe:
        source = 'RecordRepair.java' if args.records else 'ProbeTimeout.java'
        subprocess.run(['java', '@' + str(cp), '-Xmx3G', HERE / source], cwd=output, timeout=120, check=True)
    elif args.client:
        client_probe(output, cp, args)
    else:
        benchmark(output, cp, args)


if __name__ == '__main__':
    main()
