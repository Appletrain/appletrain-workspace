"""Read runtime requirements from built Fabric metadata. Keep build edges independent."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile


SIDES = ('client', 'server')
PROFILES = {'PRODUCTION_V5', 'CLASSIC'}
SCOPE = Path(__file__).with_name('release-scope.json')
VERIFICATION_MODS = {'probe_a', 'probe_b', 'sre_lifecycle_test', 'sre_lifecycle_pair', 'sre_world_cycle_test',
                     'core_vote_client_probe', 'core_vote_probe', 'appletrain_pair_test',
                     'appletrain_view_test', 'appletrain_shop_test', 'appletrain_challenge_test',
                     'appletrain_reverse_test', 'appletrain_acceptance', 'appletrain_client_acceptance',
                     'appletrain_core_acceptance', 'appletrain_cheese_acceptance'}
LIFECYCLE = 'starrailexpress_lifecycle_v2'


def check_lifecycle(mods):
    """Both old and new pairs can be restored. A mixed pair disagrees on start ownership."""
    pair = {m['id']: m for m in mods if m['id'] in ('starrailexpress', 'habitrain_core')}
    if len(pair) == 2:
        engine = LIFECYCLE in pair['starrailexpress'].get('provides', [])
        bridge = LIFECYCLE in pair['habitrain_core'].get('runtime', {})
        if engine != bridge:
            raise ValueError(f'Incompatible start lifecycle for starrailexpress and habitrain_core ({LIFECYCLE})')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as output:
        json.dump(data, output, indent=2, sort_keys=True, ensure_ascii=False)
        output.write('\n')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def compare(expected, actual, label):
    changes = sorted(k for k in expected.keys() | actual.keys() if k not in expected or k not in actual
                     or expected[k] != actual[k])
    if changes:
        raise ValueError(f'{label} mismatch: {changes}')


def identities(modules):
    """Keep source identity until after the runtime report has been checked."""
    result = {}
    seen = {k: set() for k in ('id', 'dir', 'repo', 'mod_id')}
    for mod in modules:
        for key, values in seen.items():
            value = mod[key].casefold()
            if not value or value in values:
                raise ValueError(f'Empty or duplicate {key}: {mod[key]}')
            values.add(value)
        result[mod['id']] = {k: mod[k] for k in ('dir', 'repo', 'mod_id', 'version')}
    return result


def check_scope(modules, presets, *, local=False):
    """Compare with a separately reviewed source. Local builds cannot grant approval."""
    scope = read_json(SCOPE)
    expected = identities(scope['modules'])
    if not expected or not scope.get('revision'):
        raise ValueError('Empty release scope or missing revision')
    compare(expected, identities(modules), 'Release modules')
    compare(scope['presets'], presets, 'Release profiles')
    if set(presets) != PROFILES or 'vanilla-override' not in presets['PRODUCTION_V5']:
        raise ValueError('Missing production balance provider or profile')
    for name, providers in presets.items():
        if not isinstance(providers, list) or set(providers) - expected.keys():
            raise ValueError(f'Invalid providers for {name}')
    if not local and scope.get('approved') is not True:
        raise ValueError(f"Release scope {scope['revision']} awaits review")
    return scope['revision']


def jar_files(folder):
    paths = [p for p in folder.iterdir() if p.suffix.lower() == '.jar']
    if not paths or len({p.name.casefold() for p in paths}) != len(paths):
        raise ValueError(f'Missing or ambiguous jars in {folder}')
    return sorted(paths)


def runtime_metadata(jar, location, *, nested=False):
    """Check Fabric discovery metadata, including nested mods, regardless of the file name."""
    if 'fabric.mod.json' not in jar.namelist():
        return None
    meta = json.loads(jar.read('fabric.mod.json'))
    if meta['id'] in VERIFICATION_MODS or meta.get('custom', {}).get('appletrain:verification') is True:
        raise ValueError(f"Verification mod {meta['id']} in {location}")
    if nested and meta['id'] in ('starrailexpress', 'habitrain_core'):
        raise ValueError(f"Nested upstream {meta['id']} in {location}")
    for child in meta.get('jars', []):
        name = child['file']
        with ZipFile(io.BytesIO(jar.read(name))) as embedded:
            runtime_metadata(embedded, f'{location}!{name}', nested=True)
    return meta


def runtime_jars(folder):
    for path in jar_files(folder):
        if path.name.lower().endswith(('-api.jar', '-dev.jar', '-api-raw.jar', '-sources.jar')):
            raise ValueError(f'Unexpected classifier {path.name}')
        with ZipFile(path) as jar:
            meta = runtime_metadata(jar, path.name)
        yield path, meta


def inventory(dist, modules, presets, selected=None):
    expected = {m['id']: m for m in modules}
    if len(expected) != len(modules):
        raise ValueError('Duplicate module id')
    ids = set(expected) if selected is None else set(selected)
    if not ids or ids - expected.keys() or set(presets) != PROFILES:
        raise ValueError('Invalid build selection or missing balance profile')
    for profile, required in presets.items():
        if not isinstance(required, list) or set(required) - expected.keys():
            raise ValueError(f'Invalid preset requirements for {profile}')
    wanted = {expected[n]['mod_id']: expected[n] for n in ids}
    if len(wanted) != len(ids):
        raise ValueError('Duplicate Fabric mod id')
    unknown = sorted(expected.keys() - ids)
    report = dict(scope='subset' if unknown else 'full', unknown=unknown, presets=presets,
                  mods={}, sides={side: {} for side in SIDES}, optional_tests=[])
    for path, meta in runtime_jars(dist):
        if not meta or meta['id'] not in wanted:
            raise ValueError(f'Unexpected or duplicate mod {path.name}')
        mod = wanted.pop(meta['id'])
        name = mod['id']
        env = meta.get('environment', '*')
        if env not in (*SIDES, '*') or meta['version'] != mod['version']:
            raise ValueError(f'Unexpected environment or version for {name}')
        optional = {**meta.get('suggests', {}), **meta.get('recommends', {})}
        sha = digest(path)
        report['mods'][name] = dict(id=meta['id'], version=meta['version'], jar=path.name,
                                    dir=mod.get('dir', ''), repo=mod.get('repo', ''),
                                    environment=env, sha256=sha, build=mod['depends_on'],
                                    provides=meta.get('provides', []), runtime=meta.get('depends', {}),
                                    optional=optional)
        for dep in sorted(optional):
            report['optional_tests'].append(dict(consumer=name, provider=dep, cases=['present', 'absent']))
        for side in SIDES:
            if env in (side, '*'):
                report['sides'][side][path.name] = sha
    if wanted:
        raise ValueError(f'Missing artifacts: {sorted(wanted)}')
    check_lifecycle(report['mods'].values())
    return report


def require_full(info, *, local=False):
    if info['scope'] != 'full' or info['unknown']:
        raise ValueError(f"Release requires the full workspace, unknown: {info['unknown']}")
    modules = [dict(id=name, mod_id=m['id'], version=m['version'], dir=m.get('dir', ''),
                    repo=m.get('repo', '')) for name, m in info['mods'].items()]
    check_scope(modules, info['presets'], local=local)
    check_lifecycle(info['mods'].values())
    if set(info['sides']) != set(SIDES):
        raise ValueError('Unexpected release sides')
    for key, mod in info['mods'].items():
        if mod.get('environment') not in (*SIDES, '*'):
            raise ValueError(f'Unexpected environment for {key}')
    if len({m['jar'].casefold() for m in info['mods'].values()}) != len(modules):
        raise ValueError('Duplicate release jar')
    for side in SIDES:
        compare({m['jar']: m['sha256'] for m in info['mods'].values()
                 if m['environment'] in ('*', side)}, info['sides'][side], side)
    for name in set().union(*info['presets'].values()):
        if info['mods'][name]['jar'] not in info['sides']['server']:
            raise ValueError(f'Unavailable preset provider: {name}')


def deployment(folder, info, side):
    """Check the exact workspace set, while fingerprinting installed third-party jars too."""
    ids = {m['id'] for m in info['mods'].values()}
    expected = info['sides'][side]
    found, extra = {}, {}
    upstream = {}
    forbidden = set(info.get('api', {}).values()) | set(info.get('dev', {}).values())
    for path, meta in runtime_jars(folder):
        sha = digest(path)
        if meta and meta['id'] in ('starrailexpress', 'habitrain_core'):
            if meta['id'] in upstream:
                raise ValueError(f"Duplicate upstream {meta['id']} in {path.name}")
            upstream[meta['id']] = dict(meta, runtime=meta.get('depends', {}))
        if sha in forbidden:
            raise ValueError(f'Renamed compile classifier {path.name}')
        if path.name in expected or (meta and meta['id'] in ids):
            found[path.name] = sha
        else:
            extra[path.name] = sha
    compare(expected, found, side)
    check_lifecycle(upstream.values())
    return dict(workspace=found, external=extra)
