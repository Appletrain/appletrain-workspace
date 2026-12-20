"""Fingerprint two clean Git working trees and five supplied artifacts. Read-only except new capture files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

REPOS = ('star-rail-express', 'habitrain-core')
FILES = ('sre.jar', 'sre-api.jar', 'sre-role-api.jar', 'core.jar', 'core-api.jar')


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''):
            digest.update(chunk)
    return digest.hexdigest()


def source(repo):
    if Path(os.fsdecode(git(repo, 'rev-parse', '--show-toplevel').strip())).resolve() != repo.resolve():
        raise ValueError(repo.name + ' 需要独立 Git 仓库')
    if git(repo, 'status', '--porcelain=v1', '-z', '--untracked-files=all'):
        raise ValueError(repo.name + ' 工作树不干净，请在独立的干净检出中验证')
    files = sorted(filter(None, git(repo, 'ls-files', '--cached', '-z').split(b'\0')))
    if not files:
        raise ValueError(repo.name + ' 受管文件为空')
    h = hashlib.sha256()
    for name in files:
        path = repo / os.fsdecode(name)
        if path.is_symlink():
            value = b'link:' + os.fsencode(os.readlink(path))
        elif path.is_file():
            value = b'file:' + sha(path).encode('ascii')
        else:
            raise ValueError(repo.name + ' 含缺失文件或嵌套仓库，请独立核实')
        h.update(name + b'\0' + value + b'\0')
    return dict(commit=git(repo, 'rev-parse', 'HEAD').decode().strip(), count=len(files), sha256=h.hexdigest())


def main():
    parser = argparse.ArgumentParser(description='生成或比对双上游冻结摘要')
    parser.add_argument('command', choices=('capture', 'verify'))
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--artifacts', required=True, type=Path)
    parser.add_argument('--workspace', type=Path, default=Path.cwd())
    args = parser.parse_args()
    sources = {}
    for name in REPOS:
        repo = args.workspace / 'mods' / name
        if args.snapshot.resolve().is_relative_to(repo.resolve()):
            raise ValueError('快照文件必须位于两个上游仓库之外')
        sources[name] = source(repo)
    artifacts = {}
    for name in FILES:
        path = args.artifacts / name
        with zipfile.ZipFile(path) as z:
            if not any(v.filename.endswith('.class') and v.file_size for v in z.infolist()) or z.testzip():
                raise ValueError(name + ' 不是完整的含类文件的包')
        artifacts[name] = sha(path)
    if len(set(artifacts.values())) != len(FILES):
        raise ValueError('重复的产物摘要，请核对五份来源')
    result = dict(schema=1, sources=sources, artifacts=artifacts)
    if args.command == 'capture':
        args.snapshot.parent.mkdir(parents=True, exist_ok=True)
        with args.snapshot.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write('\n')
        print('已写入冻结摘要，请单独保管快照和来源证明')
    else:
        old = json.loads(args.snapshot.read_text(encoding='utf-8'))
        if old != result:
            changed = [k for group in ('sources', 'artifacts') for k, v in result[group].items()
                       if old.get(group, {}).get(k) != v]
            raise ValueError('冻结不一致 | ' + (', '.join(changed) or '快照结构变化'))
        print('两仓提交、受管文件与五份指定产物一致。请另外核对实际解析和加载来源。')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, AttributeError, RuntimeError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        sys.exit(f'冻结检查失败 | {exc}')
