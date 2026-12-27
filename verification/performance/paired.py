"""Run one paced GameTest server with embedded players and an optional external render client."""
import argparse
import csv
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
import tempfile
import time

if __package__:
    from . import capture, run, variants, views
else:
    import capture
    import run
    import variants
    import views


def launch(folder, cp, args, players, port, client):
    path = folder / ('client' if client else 'server')
    path.mkdir()
    (path / 'loopback.hosts').write_text(views.HOSTS, encoding='ascii')
    vm = [f'-Dperf.mods={args.expected}', '-Djdk.net.hosts.file=loopback.hosts', f'-Dperf.players={players}',
          f'-Dperf.seconds={args.seconds}', f'-Dperf.warmup={args.warmup}']
    if getattr(args, 'thread_cpu', False):
        vm.append('-Dappletrain.perf.threadCpu=true')
    if not client and getattr(args, 'steady_pace', False):
        vm.append('-Dappletrain.perf.steadyPace=true')
    if port:
        vm.append(f'-Dperf.port={port}')
    if client:
        vm.append('-Dappletrain.perf.client=true')
        if args.hide_hud:
            vm.append('-Dperf.hideHud=true')
        game = ['--username', 'PerfClient', '--width', '960', '--height', '540']
    else:
        vm.extend(['-Dfabric-api.gametest', '-Dfabric-api.gametest.report-file=reports/perf.xml'])
        game = ['nogui']
        (path / 'server.properties').write_text('server-ip=127.0.0.1\nserver-port=0\n', encoding='ascii')
    command = run.java_command(path, cp, client, vm, game, args.jfr, sre=args.workspace / views.SRE)
    (path / 'config/modmenu.json').write_text('{"update_checker":false}', encoding='ascii')
    with (path / 'run.log').open('w', encoding='utf-8') as log:
        return subprocess.Popen(command, cwd=path, stdin=subprocess.DEVNULL,
                                env={**os.environ, 'ALSOFT_DRIVERS': 'null'},
                                stdout=log, stderr=subprocess.STDOUT)


def trial(folder, cp, args, players):
    folder.mkdir()
    port = None
    if not args.server_only:
        with socket.socket() as reservation:
            reservation.bind(('127.0.0.1', 0))
            port = reservation.getsockname()[1]
    processes = {'server': launch(folder, cp, args, players, port, False)}
    deadline = time.monotonic() + 300 + args.warmup + args.seconds
    try:
        while time.monotonic() < deadline:
            for side, proc in processes.items():
                if proc.poll() is not None and (proc.returncode or not (folder / 'server/passed').exists()):
                    raise RuntimeError(f'{side} exited with {proc.returncode}, see {folder / side / "run.log"}')
            if port and 'client' not in processes and (folder / 'server/listening').exists():
                processes['client'] = launch(folder, cp, args, players, port, True)
            if all(proc.returncode is not None for proc in processes.values()):
                break
            time.sleep(.25)
        else:
            raise TimeoutError(f'See logs in {folder}')
    finally:
        for proc in processes.values():
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    run.check_gametest(folder / 'server', 'pairedbenchmark.active')

    def load(side):
        path, = (folder / side / 'appletrain-perf').glob('*.json')
        return capture.read(path)

    server = load('server')
    capture.require(server['seconds'] == args.seconds and server['warmup'] == args.warmup
                    and server['minPlayers'] == server['maxPlayers'] == players, 'Unexpected workload')
    clients = [load('client')] if port else []
    result = capture.summarize(server, clients)
    if getattr(args, 'thread_cpu', False):
        capture.require(all('threadCpu' in row for row in [result['server'], *result['clients']]),
                        'Requested CPU counters not captured')
    if port:
        capture.require(abs(result['clients'][0]['startOffsetMs']) < 1000, 'Windows misaligned by >=1s')
    (folder / 'report.html').write_text(capture.timeline.render(server, clients, result), encoding='utf-8')
    return result


def pause_summary(sample, pauses):
    """Join JVM-wide GC pauses to end-to-end intervals. Counts show overlap, not causality."""
    gaps = sample['gapsNs']
    duration = sum(gaps)
    merged = []
    for a, b in sorted(pauses):
        a, b = max(0, a), min(duration, b)
        if a >= b:
            continue
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a, b])
    spans = [b - a for a, b in merged]
    result = dict(pauseIntervals=len(spans), totalMs=sum(spans)/1e6, longestMs=max(spans, default=0)/1e6)
    start = cursor = 0
    slow = []
    for i, gap in enumerate(gaps):
        end = start + gap
        while cursor < len(merged) and merged[cursor][1] <= start:
            cursor += 1
        work = sample['ticksNs'][i] + sample['tailsNs'][i] if sample['ticksNs'] else None
        if gap >= 100_000_000 or (work if work is not None else gap) > 50_000_000:
            overlap = 0
            for a, b in merged[cursor:]:
                if a >= end:
                    break
                overlap += min(end, b) - max(start, a)
            slow.append(dict(index=i, endMs=end/1e6, gapMs=gap/1e6,
                             workMs=work/1e6 if work is not None else None, overlapMs=overlap/1e6))
        start = end
    return dict(**result, slow=slow)


def stacks(folder, classes):
    """Attribute each sample once to its leaf and once to the nearest workspace source frame."""
    for side in ('server', 'client'):
        path = folder / side
        if not path.exists():
            continue
        raw, = (path / 'appletrain-perf').glob('*.json')
        sample = capture.read(raw)
        with (path / 'stacks.tsv').open('w', encoding='utf-8') as stream:
            subprocess.run(['java', run.HERE / 'WindowStacks.java', path / 'perf.jfr', str(sample['epochMs']),
                            str(sum(sample['gapsNs'])), str(sample['threadId']), classes, path / 'pauses.tsv'],
                           check=True, stdout=stream, timeout=180)
        with (path / 'pauses.tsv').open(encoding='utf-8') as stream:
            pauses = [(int(row['startNs']), int(row['endNs'])) for row in csv.DictReader(stream, delimiter='\t')]
        views.write(path / 'pauses.json', pause_summary(sample, pauses))


def class_index(out, mods, workspace):
    index = out / 'classes.txt'
    names = set()
    for mod in mods:
        for root in (workspace / mod['dir'] / 'src').glob('*/java'):
            if root.parent.name in ('main', 'api', 'client', 'roleRules', 'prelaunch', 'prelaunchLate'):
                names.update('.'.join(f.relative_to(root).with_suffix('').parts) for f in root.rglob('*.java'))
    index.write_text('\n'.join(sorted(names)) + '\n', encoding='utf-8')
    return index


def inputs(workspace, sre_only, built_versions):
    """Select exact development artifacts and verify internal IDs, even with explicit version drift."""
    mods, drift = [], {}
    for mod in capture.read(workspace / 'workspace.manifest.json')['mods']:
        if mod['status'] != 'active' or (sre_only and mod['layer'] != 1):
            continue
        root = workspace / mod['dir']
        props = (root / 'gradle.properties').read_text(encoding='utf-8-sig')
        version, = re.findall(r'(?m)^mod_version[ \t]*=[ \t]*(\S+)', props)
        if version != mod['version']:
            drift[mod['id']] = [mod['version'], version]
            capture.require(built_versions, f"Version mismatch {mod['id']}: {mod['version']} vs {version}. "
                            "Check the checkout or explicitly use --built-versions for QA.")
        if mod['layer'] > 1:
            jars = list((root / 'build/devlibs').glob(f'*-{version}-dev.jar'))
            capture.require(len(jars) == 1, f"Build the workspace first. Expected one {mod['id']} {version} dev JAR")
            capture.require(views.mod_identity(jars[0]) == (mod['mod_id'], version),
                            f"Wrong mod or version: {jars[0].name}")
        mods.append(dict(mod, version=version))
    capture.require(mods and any(m['dir'] == views.SRE.as_posix() for m in mods), 'Missing SRE')
    return mods, drift


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=run.ROOT)
    parser.add_argument('--built-versions', action='store_true', help='QA only: allow explicit Gradle/manifest drift')
    parser.add_argument('--players', type=int, nargs='+', default=[20, 40])
    parser.add_argument('--warmup', type=int, default=30)
    parser.add_argument('--seconds', type=int, default=60)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--server-only', action='store_true')
    parser.add_argument('--hide-hud', action='store_true', help='Client diagnostic control, like F1')
    parser.add_argument('--sre-only', action='store_true', help='Isolate L1 without other workspace mods')
    parser.add_argument('--online', action='store_true', help='Allow Gradle to resolve missing dependencies')
    parser.add_argument('--jfr', action='store_true')
    parser.add_argument('--thread-cpu', action='store_true', help='Measure CPU time of each frame and server tick')
    parser.add_argument('--steady-pace', action='store_true', help='Recheck the GameTest deadline after early wakeups')
    parser.add_argument('--freeze-inputs', action='store_true', help='Preserve the three inputs under snapshot/')
    parser.add_argument('--reference', type=Path, help='Use a trusted snapshot from --freeze-inputs')
    parser.add_argument('--variant', choices=variants.VARIANTS, help='Which current change to keep, or control')
    args = parser.parse_args()
    if bool(args.reference) != bool(args.variant) or (args.sre_only and (args.reference or args.freeze_inputs)):
        parser.error('Use --reference and --variant together. Snapshots require the full workspace.')
    if args.server_only and args.hide_hud:
        parser.error('--hide-hud requires a client')
    if not (1 <= args.warmup <= 120 and 5 <= args.seconds <= 300 and 1 <= args.repeats <= 30
            and all(4 <= n <= 40 for n in args.players) and len(set(args.players)) == len(args.players)):
        parser.error('Use unique sizes 4..40, warmup 1..120, seconds 5..300, repeats 1..30')
    args.workspace = args.workspace.resolve(strict=True)
    sre = args.workspace / views.SRE
    mods, drift = inputs(args.workspace, args.sre_only, args.built_versions)
    args.expected = ','.join(f"{m['mod_id']}={m['version']}" for m in mods)
    if drift:
        print(f'QA version overrides [manifest, built]: {drift}', flush=True)
    (run.ROOT / 'build').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='paired-', dir=run.ROOT / 'build'))
    print(out.relative_to(run.ROOT), flush=True)
    views.write(out / 'mods.json', dict(mods=[{k: m[k] for k in ('id', 'mod_id', 'layer', 'dir', 'status', 'version')}
                                               for m in mods]))
    cp = run.prepare(out, True, sre=sre, source=run.HERE / 'paired', paired=True,
                     sre_only=args.sre_only, online=args.online)
    fixture = dict(players=args.players, warmup=args.warmup, seconds=args.seconds, repeats=args.repeats,
                   linked=not args.server_only, hideHud=args.hide_hud, sreOnly=args.sre_only,
                   jfr=args.jfr, threadCpu=args.thread_cpu, steadyPace=args.steady_pace,
                   profile=run.GAME_PROFILE, modules=[m['mod_id'] for m in mods],
                   os=platform.system(), arch=platform.machine(), vm=run.VM_DEFAULTS,
                   java=subprocess.check_output(['java', '--version'], text=True).splitlines()[0],
                   workload=views.tree_hash(run.HERE / 'paired'), probe=views.tree_hash(run.HERE / 'live/src'))
    resources = sre / 'build/resources/main'
    if args.reference:
        cp = variants.select(cp, resources, args.reference.resolve(strict=True), args.variant, out / 'selected.args')
    lock = variants.fingerprint(variants.classpath(cp), resources)
    views.write(out / 'inputs.json', dict(fixture=fixture, versionOverrides=drift, variant=args.variant, **lock))
    if args.freeze_inputs:
        variants.freeze(cp, lock, out / 'snapshot')
    runs = []
    for i in range(args.repeats):
        for size in (reversed(args.players) if i % 2 else args.players):
            folder = out / f'{size}-{i+1}'
            print(f'Running {folder.name}', flush=True)
            row = trial(folder, cp, args, size)
            run.save(folder, row)
            runs.append(row)
    views.write(out / 'summary.json', dict(fixture=fixture, runs=runs))
    if args.jfr:
        classes = class_index(out, mods, args.workspace)
        for folder in sorted(out.glob('*-*/summary.json')):
            stacks(folder.parent, classes)


if __name__ == '__main__':
    main()
