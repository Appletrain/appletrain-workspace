import copy
import json
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path

if __package__:
    from . import capture, paired
else:
    import capture
    import paired


def sample(side, run):
    host = side == 'server'
    return dict(schema=1, run=run, side=side, threadId=1, seconds=5, warmup=1,
                epochMs=1000 if host else 1020, clients=int(host),
                minPlayers=20 if host else 0, maxPlayers=20 if host else 0,
                before=dict(bytes=500, gcMs=1, gcCount=1, heap=1024),
                after=dict(bytes=1500, gcMs=4, gcCount=2, heap=2048),
                gapsNs=[50_000_000] * 100 if host else [20_000_000] * 250,
                ticksNs=[2_000_000] * 98 + [50_000_000, 100_000_000] if host else [],
                tailsNs=[1_000_000] * 100 if host else [])


class CaptureTest(unittest.TestCase):
    def setUp(self):
        key = str(uuid.uuid4())
        self.server = sample('server', key)
        self.client = sample('client', key)

    def test_cpu_and_wall_use_the_same_slow_events(self):
        self.server.update(cpuNs=[1_000_000] * 98 + [43_000_000, 4_000_000],
                           spanNs=[3_000_000] * 98 + [51_000_000, 100_000_000])
        costs = capture.metrics(self.server, 'server')['threadCpu']
        self.assertEqual(costs['slowest1Pct'], dict(samples=1, meanCpuMs=4, meanWallMs=100, cpuShare=.04))
        self.assertEqual(costs['slowest5Pct']['samples'], 5)
        self.client.update(cpuNs=[10_000_000] * 250, spanNs=self.client['gapsNs'])
        client = capture.metrics(self.client, 'client')['threadCpu']
        self.assertEqual(client['slowest1Pct']['samples'], 3)
        self.assertEqual(client['slowest5Pct']['cpuShare'], .5)

    def test_cpu_clock_must_be_complete_and_valid(self):
        for values in ([], [0]*250, [-1]*250, [False]*250, [1]*249):
            with self.assertRaises(ValueError):
                capture.metrics(dict(self.client, cpuNs=values, spanNs=self.client['gapsNs']), 'client')
        for missing in ({'cpuNs': [1]*250}, {'spanNs': [1]*250}, {'cpuNs': [1]*250, 'spanNs': [2]*250}):
            with self.assertRaises(ValueError):
                capture.metrics(dict(self.client, **missing), 'client')

    def test_callback_cost_and_render_intervals_are_distinct(self):
        row = capture.summarize(self.server, [self.client])
        host, client = row['server'], row['clients'][0]
        self.assertEqual(host['tps'], 20)
        self.assertEqual(host['mspt']['over50ms'], 1)
        self.assertEqual(host['work']['over50ms'], 2)
        self.assertEqual(host['work']['p99Ms'], 51)
        self.assertEqual(host['work']['maxMs'], 101)
        self.assertEqual(host['gcCollectionMs'], 3)
        self.assertEqual(host['mainBytesPerSample'], 10)
        self.assertEqual(client['fps'], 50)
        self.assertEqual(client['startOffsetMs'], 20)
        self.assertNotIn('mspt', client)

    def test_incomplete_and_invalid_evidence(self):
        for change in [dict(ticksNs=[]), dict(tailsNs=[]), dict(tailsNs=[-1]*100),
                       dict(gapsNs=[1]*100), dict(gapsNs=[100_000_000]*100),
                       dict(gapsNs=[True]*100), dict(schema=2), dict(clients=0), dict(threadId=0),
                       dict(after=dict(self.server['after'], bytes=100)),
                       dict(after=dict(self.server['after'], gcCount=0))]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                capture.summarize(dict(self.server, **change), [self.client])
        for clients in ([], [self.client]*2, [dict(self.client, run=str(uuid.uuid4()))],
                        [dict(self.client, warmup=5)], [dict(self.client, ticksNs=[1])]):
            with self.assertRaises(ValueError):
                capture.summarize(self.server, clients)

    def test_multiple_clients_need_distinct_captures(self):
        self.server['clients'] = 2
        with self.assertRaisesRegex(ValueError, 'Duplicate client'):
            capture.summarize(self.server, [self.client, copy.deepcopy(self.client)])
        rows = capture.summarize(self.server, [self.client, dict(self.client, epochMs=1100)])
        self.assertEqual([row['startOffsetMs'] for row in rows['clients']], [20, 100])

    def test_unsupported_counters_and_server_only(self):
        for key in ('before', 'after'):
            self.server[key]['bytes'] = -1
        self.server['clients'] = 0
        result = capture.summarize(self.server, [])
        self.assertIsNone(result['server']['mainBytesPerSample'])
        self.assertEqual(result['clients'], [])

    def test_pauses_are_clipped_merged_and_split_at_tick_boundaries(self):
        ms = 1_000_000
        row = paired.pause_summary(self.server, [(4980*ms, 5010*ms), (-ms, ms),
                                                  (4940*ms, 4960*ms), (4945*ms, 4961*ms)])
        self.assertEqual(row['pauseIntervals'], 3)
        self.assertEqual(row['totalMs'], 42)
        self.assertEqual(row['longestMs'], 21)
        self.assertEqual([x['overlapMs'] for x in row['slow']], [10, 31])
        self.assertEqual(paired.pause_summary(self.client, [])['slow'], [])

    def test_html_has_only_numeric_measurements_and_handles_missing_clients(self):
        row = capture.summarize(self.server, [self.client])
        html = capture.timeline.render(self.server, [self.client], row)
        self.assertIn('101.00 ms', html)
        self.assertIn('50.00 FPS', html)
        self.assertNotIn(self.server['run'], html)
        self.assertNotIn('<script', html)
        self.server['clients'] = 0
        row = capture.summarize(self.server, [])
        self.assertNotIn('测试客户端 1', capture.timeline.render(self.server, [], row))

    def test_compare_checks_repeats_and_roster(self):
        row = capture.summarize(self.server, [self.client])
        base = dict(fixture=dict(linked=True, players=[20], repeats=1), runs=[row])
        new = copy.deepcopy(base)
        with self.assertRaisesRegex(ValueError, 'reuse'):
            capture.compare(base, new)
        new['runs'][0]['run'] = str(uuid.uuid4())
        new['runs'][0]['server']['work']['p99Ms'] *= 1.1
        self.assertTrue(capture.compare(base, new)[20]['server.work.p99Ms']['investigate'])
        for invalid in [dict(runs=[]), dict(runs=[row, row]), dict(fixture={})]:
            with self.assertRaises(ValueError):
                capture.compare(base, dict(new, **invalid))
        new['runs'][0]['server']['players'] = [19, 20]
        with self.assertRaises(ValueError):
            capture.compare(base, new)

    def test_pins_check_declared_version_and_internal_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mods = [dict(status='active', id=name, mod_id=name, layer=i, dir='mods/'+name, version='1')
                    for i, name in enumerate(('star-rail-express', 'addon'), 1)]
            (root / 'workspace.manifest.json').write_text(json.dumps(dict(mods=mods)))
            for mod in mods:
                folder = root / mod['dir']
                (folder / 'build/devlibs').mkdir(parents=True)
                (folder / 'gradle.properties').write_text(f"mod_version={mod['layer']}\n")
            with self.assertRaisesRegex(ValueError, 'Version mismatch'):
                paired.inputs(root, False, False)
            for identity in ('wrong', 'addon'):
                with zipfile.ZipFile(folder / 'build/devlibs/addon-2-dev.jar', 'w') as jar:
                    jar.writestr('fabric.mod.json', json.dumps(dict(id=identity, version='2')))
                if identity == 'wrong':
                    with self.assertRaisesRegex(ValueError, 'Wrong mod'):
                        paired.inputs(root, False, True)
                else:
                    self.assertEqual(paired.inputs(root, False, True)[1], {'addon': ['1', '2']})
            self.assertEqual(len(paired.inputs(root, True, False)[0]), 1)
