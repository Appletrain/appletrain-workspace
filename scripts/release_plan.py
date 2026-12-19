"""Read runtime requirements from built Fabric metadata. Keep build edges independent."""
from __future__ import annotations

import hashlib
import json
from zipfile import ZipFile


SIDES = ('client', 'server')
PROFILES = {'PRODUCTION_V5', 'CLASSIC'}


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


def jar_files(folder):
    paths = [p for p in folder.iterdir() if p.suffix.lower() == '.jar']
    if not paths or len({p.name.casefold() for p in paths}) != len(paths):
        raise ValueError(f'Missing or ambiguous jars in {folder}')
    return sorted(paths)


def runtime_jars(folder):
    for path in jar_files(folder):
        if path.name.lower().endswith(('-api.jar', '-dev.jar', '-api-raw.jar', '-sources.jar')):
            raise ValueError(f'Unexpected classifier {path.name}')
        with ZipFile(path) as jar:
            meta = json.loads(jar.read('fabric.mod.json')) if 'fabric.mod.json' in jar.namelist() else None
        yield path, meta


def inventory(dist, modules, presets, selected=None):
    expected = {m['id']: m for m in modules}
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
    return report


def require_full(info):
    if info['scope'] != 'full' or info['unknown'] or len(info['mods']) != 19:
        raise ValueError('Release requires the full 19-module workspace')
    if 'vanilla-override' not in info['presets']['PRODUCTION_V5']:
        raise ValueError('Missing production balance provider')
    for name in set().union(*info['presets'].values()):
        if info['mods'][name]['jar'] not in info['sides']['server']:
            raise ValueError(f'Unavailable preset provider: {name}')


def deployment(folder, info, side):
    """Check the exact workspace set, while fingerprinting installed third-party jars too."""
    ids = {m['id'] for m in info['mods'].values()}
    expected = info['sides'][side]
    found, extra = {}, {}
    forbidden = set(info.get('api', {}).values()) | set(info.get('dev', {}).values())
    for path, meta in runtime_jars(folder):
        sha = digest(path)
        if sha in forbidden:
            raise ValueError(f'Renamed compile classifier {path.name}')
        if path.name in expected or (meta and meta['id'] in ids):
            found[path.name] = sha
        else:
            extra[path.name] = sha
    compare(expected, found, side)
    return dict(workspace=found, external=extra)
