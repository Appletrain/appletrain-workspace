"""Run an isolated Fabric GameTest host and two graphical clients, once per balance profile."""

import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SRE = ROOT / 'mods/star-rail-express'


def prepare(output):
    wrapper = 'gradlew.bat' if os.name == 'nt' else './gradlew'
    command = [wrapper, 'preparePair', '--no-daemon', '--offline', '--max-workers=4', '--console=plain',
               '-PlifecycleClientTest', '-I', HERE.parent / 'all.init.gradle', '-I', HERE / 'pair.init.gradle',
               f'-PpairClasspath={output / "pair.args"}']
    with (output / 'prepare.log').open('w') as log:
        subprocess.run(command, cwd=SRE, stdout=log, stderr=subprocess.STDOUT, check=True)


def launch(output, profile, name, port):
    directory = output / profile / name
    directory.mkdir(parents=True)
    server = name == 'server'
    env = 'server' if server else 'client'
    config = directory / 'config'
    config.mkdir()
    (config / 'starrailexpress.json').write_text(json.dumps({'balanceProfile': profile}), encoding='utf-8')
    (config / 'npcai-server.json').write_text(json.dumps({'web_bridge': {'enabled': False}}), encoding='utf-8')
    (config / 'voicechat').mkdir()
    (config / 'voicechat/voicechat-server.properties').write_text('bind_address=127.0.0.1\nport=0\n', encoding='ascii')
    command = ['java', '@' + str(output / 'pair.args'), '-Xmx3G', '-Dmax.bg.threads=2',
               '-Dfabric.dli.config=' + str(SRE / '.gradle/loom-cache/launch.cfg'), '-Dfabric.dli.env=' + env,
               '-Dfabric.dli.main=net.fabricmc.loader.impl.launch.knot.Knot' + env.title(),
               f'-Dpair.port={port}', '-Dpair.profile=' + profile]
    if server:
        world = directory / 'world'
        world.mkdir()
        maps = [{'id': 'pair', 'displayName': 'Pair', 'mincount': 2, 'maxcount': 10, 'canSelect': True,
                 'description': 'Pair', 'color': '0xFFFFFFFF', 'gameModes': []}]
        (world / 'train_vote_maps.json').write_text(json.dumps({'maps': maps}), encoding='utf-8')
        command += ['-Dfabric-api.gametest', '-Dfabric-api.gametest.report-file=reports/pair.xml']
    command.append('net.fabricmc.devlaunchinjector.Main')
    command += ['nogui'] if server else ['--username', name, '--width', '960', '--height', '540']
    with (directory / 'launch.log').open('w') as log:
        return subprocess.Popen(command, cwd=directory, env={**os.environ, 'ALSOFT_DRIVERS': 'null'},
                                stdout=log, stderr=subprocess.STDOUT)


def play(output, profile):
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    folder = output / profile
    processes = {'server': launch(output, profile, 'server', port)}
    deadline = time.monotonic() + 360
    try:
        while time.monotonic() < deadline:
            for name, proc in processes.items():
                if proc.poll() is not None and (proc.returncode or not (folder / name / 'passed').is_file()):
                    raise RuntimeError(f'{name} exited with {proc.returncode}, see {folder / name / "launch.log"}')
            if len(processes) == 1 and (folder / 'server/listening').exists():
                for name in ('pair_one', 'pair_two'):
                    processes[name] = launch(output, profile, name, port)
            if len(processes) == 3 and all(proc.poll() is not None for proc in processes.values()):
                break
            time.sleep(0.5)
        else:
            raise TimeoutError(f'Check logs in {folder}')
    finally:
        for proc in processes.values():
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    cases = ET.parse(folder / 'server/reports/pair.xml').findall('.//testcase')
    if len(cases) != 1 or any(c.find('failure') is not None or c.find('error') is not None for c in cases):
        raise ValueError('Missing or failed pair test')
    return [(folder / 'pair_one' / f'replay{n}').read_text(encoding='utf-8') for n in (1, 2)]


def main():
    base = ROOT / 'build/plan-20261218-05/pair'
    base.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(dir=base))
    print(output.relative_to(ROOT), flush=True)
    prepare(output)
    results = {profile: play(output, profile) for profile in ('PRODUCTION_V5', 'CLASSIC')}
    report = {'status': 'local-gametest-pair', 'clients': 2, 'human': False, 'voice': 'untested', 'replays': results}
    (output / 'results.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(report)


if __name__ == '__main__':
    main()
