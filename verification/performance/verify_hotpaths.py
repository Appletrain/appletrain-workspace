"""Check moon duel state, HUD pixels and training ground isolation outside timed benchmarks."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

if __package__:
    from . import capture, paired, run, views
else:
    import capture
    import paired
    import run
    import views


def validate(result, *, record_baseline=False, baseline=None):
    hud, isolation = result['hud'], result['isolation']
    capture.require(result['duel']['isolatedReads'] == 100, 'Missing moon duel checks')
    capture.require(result['duel']['measuredReads'] == 2000 and result['duel']['allocatedBytes'] >= 0,
                    'Missing moon duel allocation measurement')
    capture.require(hud['pixelMatches'] == 36 and len(hud['sha256']) == 64
                    and hud['immediateFlushes'] > 0 and hud['managedFlushes'] > 0, 'Missing HUD checks')
    if not record_baseline or 'meshSubmissions' in hud:
        capture.require(hud.get('meshSubmissions', 0) > 0, 'Missing mesh submissions')
    capture.require(isolation['emptyReads'] == 100000 and isolation['allocatedBytes'] >= 0, 'Missing idle checks')
    if not record_baseline or 'exit' in result:
        exit_check = result.get('exit', {})
        capture.require(exit_check.get('cleared') == 2 and exit_check['idleTicks'] == 2000
                        and exit_check['allocatedBytes'] >= 0, 'Missing exit cleanup checks')
    if record_baseline:
        return
    capture.require(hud['managedFlushes'] < hud['immediateFlushes'], 'Expected fewer HUD flushes')
    # Allow fixed management overhead but reject any per-query queue allocation.
    capture.require(isolation['allocatedBytes'] < isolation['emptyReads'], 'Idle actor lookup is allocating')
    capture.require(result['exit']['allocatedBytes'] < result['exit']['idleTicks'], 'Idle exit cleanup is allocating')
    if baseline is not None:
        validate(baseline, record_baseline=True)
        capture.require(result['duel']['allocatedBytes'] < baseline['duel']['allocatedBytes'], 'No duel savings')
        capture.require(hud['sha256'] == baseline['hud']['sha256'], 'HUD pixels differ from baseline')
        if 'meshSubmissions' in baseline['hud']:
            capture.require(hud['meshSubmissions'] < baseline['hud']['meshSubmissions'], 'No mesh reduction')
        if 'roster' in baseline:
            capture.require(result['roster']['sha256'] == baseline['roster']['sha256'], 'Role list changed')
        capture.require(hud['managedFlushes'] < baseline['hud']['managedFlushes'], 'No HUD flush reduction')
        capture.require(isolation['allocatedBytes'] < baseline['isolation']['allocatedBytes'], 'No idle savings')


def validate_revision(previous, current):
    """Compare a refinement with the already batched version (idle allocation is already zero)."""
    validate(previous, record_baseline=True)
    validate(current)
    for key in ('hud', 'roster'):
        capture.require(previous[key]['sha256'] == current[key]['sha256'], f'{key} output changed')
    capture.require(current['hud']['managedFlushes'] <= previous['hud']['managedFlushes']
                    and current['hud']['meshSubmissions'] < previous['hud']['meshSubmissions'],
                    'Expected fewer mesh submissions without extra flushes')
    for key in ('duel', 'exit'):
        capture.require(current[key]['allocatedBytes'] < previous[key]['allocatedBytes'], f'No {key} savings')
    capture.require(current['roster']['reads'] == previous['roster']['reads'] == 100, 'Incomplete roster check')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=run.ROOT)
    parser.add_argument('--built-versions', action='store_true')
    parser.add_argument('--online', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--record-baseline', action='store_true', help='Check original behavior without savings gates')
    mode.add_argument('--compare', type=Path, help='Compare to an original build checks.json on this device')
    mode.add_argument('--previous', type=Path, help='Compare to the first optimized build with mesh counters')
    args = parser.parse_args()
    baseline = capture.read(args.compare) if args.compare else None
    args.workspace = args.workspace.resolve(strict=True)
    mods, drift = paired.inputs(args.workspace, False, args.built_versions)
    args.expected = ','.join(f"{m['mod_id']}={m['version']}" for m in mods)
    args.server_only = args.hide_hud = args.jfr = False
    # Moon duel is first synchronized after safe time ends, about 30 s into the match.
    args.warmup, args.seconds = 2, 36
    (run.ROOT / 'build').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='hotpaths-', dir=run.ROOT / 'build'))
    print(out.relative_to(run.ROOT), flush=True)
    views.write(out / 'mods.json', dict(mods=mods, versionOverrides=drift))

    # Only this test composition loads the extra Fabric entry points.
    source = out / 'paired'
    shutil.copytree(run.HERE / 'paired', source)
    shutil.copytree(run.HERE / 'live/src', out / 'live/src')
    for file in (run.HERE / 'checks').glob('*.java'):
        shutil.copyfile(file, source / 'java' / file.name)
    manifest = source / 'resources/fabric.mod.json'
    metadata = capture.read(manifest)
    metadata['entrypoints']['main'].append('test.TrainingGroundCheck')
    metadata['entrypoints']['client'].extend(['test.HotbarCheck', 'test.MoonDuelCheck'])
    metadata['mixins'] = [dict(config='hotbar-check.mixins.json', environment='client')]
    views.write(source / 'resources/hotbar-check.mixins.json', dict(
        required=True, package='test.counter', compatibilityLevel='JAVA_21', client=['HotbarUploadCheck']))
    manifest.write_text(json.dumps(metadata), encoding='utf-8')
    cp = run.prepare(out, True, sre=args.workspace / views.SRE, source=source, paired=True, online=args.online)
    folder = out / 'functional'
    paired.trial(folder, cp, args, 8)
    result = dict(duel=capture.read(folder / 'client/duel.json'),
                  hud=capture.read(folder / 'client/hotbar.json'),
                  exit=capture.read(folder / 'server/exit.json'),
                  roster=capture.read(folder / 'server/roster.json'),
                  isolation=capture.read(folder / 'server/isolation.json'))
    validate(result, record_baseline=args.record_baseline, baseline=baseline)
    if args.previous:
        validate_revision(capture.read(args.previous), result)
    views.write(out / 'checks.json', result)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
