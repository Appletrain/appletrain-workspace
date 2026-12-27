"""Keep the three performance-sensitive artifacts from a trusted local build for controlled substitution."""
import os
from pathlib import Path
import shutil

if __package__:
    from . import capture, run, views
else:
    import capture
    import run
    import views


VARIANTS = ('control', 'cache', 'hud', 'queue')
JARS = {'cache': 'habitrain_core-', 'queue': 'qihai-'}


def classpath(cp):
    lines = cp.read_text(encoding='utf-8').splitlines()
    capture.require(len(lines) == 2 and lines[0] == '-classpath' and lines[1].startswith('"')
                    and lines[1].endswith('"'), 'Expected a generated development classpath')
    return [Path(p) for p in lines[1][1:-1].split(os.pathsep)]


def artifacts(paths):
    capture.require(paths[0].is_dir() and (paths[0] / 'io/wifi/starrailexpress').is_dir(),
                    'Expected SRE main classes first')
    result = dict(hud=paths[0])
    for key, prefix in JARS.items():
        matches = [p for p in paths if p.name.startswith(prefix) and p.name.endswith('-dev.jar')]
        capture.require(len(matches) == 1 and matches[0].is_file(), f'Expected one {prefix} development file')
        result[key] = matches[0]
    return result


def fingerprint(paths, resources):
    return dict(sreClasses=views.tree_hash(paths[0]), sreResources=views.tree_hash(resources),
                jars=[dict(name=p.name, sha256=run.digest(p)) for p in paths if p.suffix == '.jar' and p.is_file()])


def freeze(cp, lock, target):
    """Copy the three inputs before rebuilding. Never rely on old paths into a mutable Gradle output."""
    paths = classpath(cp)
    selected = artifacts(paths)
    capture.require(views.tree_hash(selected['hud']) == lock['sreClasses'], 'SRE classes changed')
    jars = [dict(name=p.name, sha256=run.digest(p)) for p in paths if p.suffix == '.jar' and p.is_file()]
    capture.require(jars == lock['jars'], 'Classpath no longer matches the recorded build')
    target.mkdir()
    shutil.copytree(selected['hud'], target / 'classes')
    for key in JARS:
        shutil.copyfile(selected[key], target / selected[key].name)
    views.write(target / 'lock.json', {k: lock[k] for k in ('sreClasses', 'sreResources', 'jars')})


def select(cp, resources, reference, variant, dest):
    """Keep only the chosen current artifact. The control uses all three reference inputs."""
    capture.require(variant in VARIANTS, 'Unknown variant')
    paths = classpath(cp)
    current = artifacts(paths)
    lock = capture.read(reference / 'lock.json')
    old = dict(hud=reference / 'classes', **{k: reference / current[k].name for k in JARS})
    # Only the two development jars may change. Check every other jar in classpath order.
    control = paths.copy()
    for key, path in current.items():
        control[paths.index(path)] = old[key]
    capture.require(all(p.exists() for p in old.values()) and fingerprint(control, resources) == lock,
                    'Reference or shared dependencies changed')
    if variant != 'control':
        index = paths.index(current[variant])
        control[index] = current[variant]
    cp_text = os.pathsep.join(map(str, control))
    capture.require(not any(c in cp_text for c in '"\n\r'), 'Unsupported classpath character')
    with dest.open('x', encoding='utf-8') as stream:
        stream.write('-classpath\n"' + cp_text.replace('\\', '/') + '"\n')
    return dest
