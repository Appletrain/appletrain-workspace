"""Lock local Git commits, rebuild in a new checkout, and fingerprint release evidence."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

from build_order import build_order
from release_plan import (SIDES, check_lifecycle, check_scope, compare, deployment, digest, inventory, jar_files,
                          read_json, require_full, runtime_jars, save)

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'workspace.manifest.json'
PRESETS = 'workspace.presets.json'
WRAPPER = {'gradlew', 'gradlew.bat', 'gradle/wrapper/gradle-wrapper.jar', 'gradle/wrapper/gradle-wrapper.properties'}


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True, encoding='utf-8').strip()


def revision(repo):
    if not (repo / '.git').exists() or Path(git(repo, 'rev-parse', '--show-toplevel')).resolve() != repo.resolve():
        raise ValueError(f'Expected independent repository at {repo}')
    return git(repo, 'rev-parse', '--verify', 'HEAD')


def verify_wrapper(repo):
    # Ignored JARs can leave a clean status while disappearing from the detached checkout.
    committed = set(git(repo, 'ls-tree', '-r', '--name-only', 'HEAD', '--', *sorted(WRAPPER)).splitlines())
    missing = WRAPPER - committed
    if missing:
        raise ValueError(f'{repo.name} wrapper missing from HEAD: {sorted(missing)}')


def checkout_repo(source, target, sha):
    if not re.fullmatch('[0-9a-f]{40}', sha):
        raise ValueError(f'Expected full commit for {source.name}')
    subprocess.run(['git', 'clone', '-q', '--no-hardlinks', '--no-checkout', str(source), str(target)], check=True)
    git(target, 'checkout', '-q', '--detach', sha)
    if revision(target) != sha:
        raise ValueError(f'Wrong revision for {source.name}')


def shared_inputs(root):
    # Pifu also accepts these two compile-only files from the local pack.
    files = {f.name: f for f in jar_files(root / 'shared-libs')}
    for name in ('simplebedrockmodel-fabric-2.3.0.1+mc1.21.1.jar', 'mae-1.1.1.jar'):
        fallback = root / 'mods/pifu-mod/libs' / name
        if name not in files:
            if not fallback.is_file():
                raise ValueError(f'Missing Pifu compile dependency: {name}')
            files[name] = fallback
    return files


def inputs(root, clean=False, tracked=False):
    modules = build_order(read_json(root / MANIFEST))
    scope = root / 'scripts/release-scope.json'
    scope_revision = check_scope(modules, read_json(root / PRESETS))
    if digest(scope) != digest(ROOT / 'scripts/release-scope.json'):
        raise ValueError('Locked release scope differs from the reviewing workspace')
    commits, gradle = {}, {}
    for name, folder in [('@workspace', root)] + [(m['id'], root / m['dir']) for m in modules]:
        commits[name] = revision(folder)
        if tracked and git(folder, '-c', 'core.fileMode=false', 'diff', '--name-only', 'HEAD'):
            raise ValueError(f'Tracked files changed in {name}')
        if clean and git(folder, 'status', '--porcelain', '--untracked-files=normal'):
            raise ValueError(f'Uncommitted files in {name}')
        if name != '@workspace':
            if clean or tracked:
                verify_wrapper(folder)
            wrapper = folder / 'gradle/wrapper'
            props = wrapper / 'gradle-wrapper.properties'
            version = re.search(r'gradle-([\d.]+)-(?:bin|all)\.zip', props.read_text(encoding='utf-8'))
            if not version:
                raise ValueError(f'Unknown Gradle version for {name}')
            gradle[name] = dict(version=version[1], properties=digest(props), jar=digest(wrapper / 'gradle-wrapper.jar'))
    if os.environ.get('APPLETRAIN_SHARED_LIBS') or os.environ.get('ORG_GRADLE_PROJECT_appletrainSharedLibs'):
        raise ValueError('Locked builds use workspace shared-libs only')
    java = str(Path(os.environ['JAVA_HOME']) / 'bin/java') if os.environ.get('JAVA_HOME') else 'java'
    jdk = subprocess.run([java, '-version'], check=True, capture_output=True, text=True).stderr.strip()
    if not re.search(r'version "21[."]', jdk):
        raise ValueError('Java 21 is required')
    return dict(format=2, commits=commits, manifest=digest(root / MANIFEST), presets=digest(root / PRESETS),
                scope=dict(revision=scope_revision, sha256=digest(scope)),
                shared={k: digest(f) for k, f in shared_inputs(root).items()},
                tools=dict(java=jdk, gradle=gradle, python=platform.python_version()))


def checkout(lock, target):
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    checkout_repo(ROOT, target, lock['commits']['@workspace'])
    if lock['manifest'] != digest(target / MANIFEST):
        raise ValueError('Locked manifest differs from the workspace commit')
    for mod in build_order(read_json(target / MANIFEST)):
        checkout_repo(ROOT / mod['dir'], target / mod['dir'], lock['commits'][mod['id']])
    shared = target / 'shared-libs'
    shared.mkdir(exist_ok=True)
    for path in shared_inputs(ROOT).values():
        shutil.copy2(path, shared / path.name)
    compare(lock, inputs(target, clean=True), 'locked inputs')


def rebuild(lock, folder):
    folder.mkdir(parents=True, mode=0o700)
    target = folder / 'workspace'
    checkout(lock, target)
    save(folder / 'inputs.json', lock)
    cmd = (['pwsh', '-NoProfile', '-File', 'build-all.ps1', '-GradleArgs', '--offline']
           if os.name == 'nt' else ['bash', 'build-all.sh', '--offline'])
    with (folder / 'build.log').open('xb') as log:
        subprocess.run(cmd, cwd=target, stdout=log, stderr=subprocess.STDOUT, check=True)
    compare(lock, inputs(target, tracked=True), 'post-build inputs')
    checks = [['scripts/verify_workspace.py'], ['scripts/audit_api_consumers.py', '--require-isolation'],
              ['-m', 'unittest', 'discover', '-s', 'scripts', '-p', 'test_*.py', '-v']]
    for label, args in zip(('workspace', 'audit', 'tests'), checks):
        with (folder / f'{label}.log').open('xb') as log:
            subprocess.run([sys.executable, '-B', *args], cwd=target, stdout=log,
                           stderr=subprocess.STDOUT, check=True)
    save(folder / 'outputs.json', outputs(target))


def outputs(root):
    modules = build_order(read_json(root / MANIFEST))
    info = inventory(root / 'dist', modules, read_json(root / PRESETS))
    require_full(info)
    api = {}
    for mod in modules:
        for path in (root / mod['dir'] / 'build/libs').glob('*-api.jar'):
            api[path.relative_to(root).as_posix()] = digest(path)
    if len(api) != 4:
        raise ValueError('Expected SRE api/role-api, Core api and Lottery api')
    verification = root / 'build/verification'
    info['api'] = api
    info['reports'] = {name: digest(verification / name) for name in
                       ('api-consumers.json', 'mixin-inventory.json', 'release-plan.json', 'SHA256SUMS')}
    return info


def check_build(folder):
    root = folder / 'workspace'
    compare(read_json(folder / 'inputs.json'), inputs(root, tracked=True), 'candidate inputs')
    info = outputs(root)
    compare(read_json(folder / 'outputs.json'), info, 'candidate outputs')
    return info


def tree(folder):
    files = {}
    pair = {}
    for side in SIDES:
        for section in ('mods', 'config'):
            path = folder / side / section
            if not path.is_dir() or path.is_symlink() or path.parent.is_symlink():
                raise ValueError(f'Expected real directory {path}')
            if section == 'mods':
                upstream = {}
                for jar, meta in runtime_jars(path):
                    if meta and meta['id'] in ('starrailexpress', 'habitrain_core'):
                        if meta['id'] in upstream:
                            raise ValueError(f"Duplicate upstream in {side}: {meta['id']}")
                        upstream[meta['id']] = dict(meta, runtime=meta.get('depends', {}))
                        pair.setdefault(meta['id'], {})[side] = digest(jar)
                check_lifecycle(upstream.values())
            for f in sorted(path.rglob('*')):
                if f.is_symlink():
                    raise ValueError(f'Symlink in backup: {f.name}')
                if f.is_file():
                    files[f.relative_to(folder).as_posix()] = digest(f)
    for mod, by_side in pair.items():
        if set(by_side) != set(SIDES) or len(set(by_side.values())) != 1:
            raise ValueError(f'Inconsistent client and server backup for {mod}')
    return files


def archive(source, target):
    if target.resolve().is_relative_to(source.resolve()):
        raise ValueError('Use an independent destination')
    expected = tree(source)
    target.mkdir(mode=0o700, parents=True)
    for side in SIDES:
        for section in ('mods', 'config'):
            shutil.copytree(source / side / section, target / side / section)
    compare(expected, tree(target), 'backup')
    save(target / 'files.json', expected)


def restore(backup, target, *, manifest_sha256=None):
    manifest = backup / 'files.json'
    if manifest.is_symlink() or (manifest_sha256 is not None and digest(manifest) != manifest_sha256):
        raise ValueError('Untrusted backup manifest files.json')
    expected = read_json(manifest)
    compare(expected, tree(backup), 'restore source')
    archive(backup, target)
    compare(expected, tree(target), 'restore destination')


def validate_acceptance(result, profiles, sums):
    def positive(value):
        return type(value) is int and value > 0

    if (result.get('status') not in ('local-pass', 'headless-only') or not sums or result.get('artifacts') != sums
            or not all(positive(result.get(key)) for key in ('lifecycle', 'cheese_only', 'cheese_classic'))):
        raise ValueError('Missing, incomplete or stale local acceptance')
    for key in profiles:
        data = result.get(key, {})
        if (not positive(data.get('roles')) or not positive(result.get('core_' + key))
                or data.get('step_four') != [f'T{i}' for i in range(25, 30)]):
            raise ValueError(f'Incomplete server checks for {key}')
    if result['status'] == 'local-pass':
        client = result.get('client', {})
        replays = client.get('replays', [])
        if (not isinstance(replays, list) or len(replays) != 6 or not all(isinstance(r, str) and r.strip() for r in replays)
                or len(set(replays)) != 6 or client.get('transitions') != 10
                or len(client.get('ledger', {})) != 13 or set(client['ledger'].values()) != {6}):
            raise ValueError('Missing client checks')


def candidate(folder, pair):
    info = check_build(folder)
    root = folder / 'workspace'
    dev = root / 'mods/star-rail-express/build/devlibs'
    info['dev'] = {f.name: digest(f) for f in dev.glob('*-dev.jar')}
    if len(info['dev']) != 1:
        raise ValueError('Missing or ambiguous SRE development classifier')
    summary = root / 'build/closeout/acceptance.json'
    result = read_json(summary)
    sums = (root / 'build/verification/SHA256SUMS').read_text(encoding='ascii').splitlines()
    validate_acceptance(result, info['presets'], sums)
    logs = [folder / f'{name}.log' for name in ('build', 'workspace', 'audit', 'tests')]
    if any(not log.stat().st_size for log in logs):
        raise ValueError('Empty evidence log')
    return dict(local=result['status'], acceptance=digest(summary), dev=info['dev'],
                manifests={side: deployment(pair / side / 'mods', info, side) for side in SIDES},
                files=tree(pair), evidence={p.name: digest(p) for p in
                [folder / 'inputs.json', folder / 'outputs.json', *logs]},
                T33='pending', T34='pending', release='blocked')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for command, args in {'lock': ['lock'], 'rebuild': ['lock', 'folder'], 'check': ['folder'],
                          'record': ['folder', 'pair'], 'verify': ['folder', 'pair'],
                          'archive': ['source', 'target'], 'restore': ['source', 'target']}.items():
        action = sub.add_parser(command)
        for arg in args:
            action.add_argument(arg, type=Path)
        if command == 'restore':
            action.add_argument('--manifest-sha256', help='Expected digest recorded outside the backup')
    args = parser.parse_args()
    if args.command == 'lock':
        save(args.lock, inputs(ROOT, clean=True))
    elif args.command == 'rebuild':
        rebuild(read_json(args.lock), args.folder.resolve())
    elif args.command == 'check':
        check_build(args.folder)
    elif args.command in ('record', 'verify'):
        report = candidate(args.folder, args.pair)
        path = args.folder / 'candidate.json'
        if args.command == 'record':
            save(path, report)
        else:
            compare(read_json(path), report, 'deployment')
        print(f"{report['local']}: release blocked until T33 and T34 are reviewed")
    elif args.command == 'archive':
        archive(args.source, args.target)
        print('files.json SHA-256', digest(args.target / 'files.json'))
    else:
        restore(args.source, args.target, manifest_sha256=args.manifest_sha256)
    print(f'{args.command} OK')


if __name__ == '__main__':
    main()
