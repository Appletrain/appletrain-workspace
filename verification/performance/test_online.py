import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

if __package__:
    from . import online
else:
    import online


class OnlineTests(unittest.TestCase):
    @staticmethod
    def samples():
        return [dict(tick=i, cpu_ns=100, mspt_ns=(i + 1) * 1_000_000, server_bytes=128,
                     jvm_bytes=256, packets=40, particles=0, roles=40, heap_bytes=256)
                for i in range(100)]

    def test_nearest_rank_and_budget(self):
        result = online.tick_metrics(self.samples(), 100, 40, False, False)
        self.assertEqual((result['p95Ms'], result['p99Ms'], result['maxMs']), (95, 99, 100))
        self.assertEqual((result['worstTick'], result['over50']), (99, 50))
        self.assertEqual(result['mainKiBPerTick'], .125)

    def test_incomplete_evidence(self):
        for field, value in [('tick', 27), ('roles', 39), ('particles', 41), ('cpu_ns', 0), ('jvm_bytes', -1)]:
            with self.subTest(field=field):
                rows = self.samples()
                rows[5][field] = value
                with self.assertRaises(ValueError):
                    online.tick_metrics(rows, 100, 40, False, False)
        with self.assertRaisesRegex(ValueError, 'sequence'):
            online.tick_metrics(self.samples()[:-1], 100, 40, False, False)
        with self.assertRaisesRegex(ValueError, 'Storm'):
            online.tick_metrics(self.samples(), 100, 40, True, True)

    def test_artifacts_check_ids_and_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory)
            manifest = json.loads((online.ROOT / 'workspace.manifest.json').read_text())
            with self.assertRaises(ValueError):
                online.artifacts(dist)
            names = {m['mod_id'] for m in manifest['mods'] if m['status'] == 'active'}
            for name in names:
                with ZipFile(dist / (name + '.jar'), 'w') as jar:
                    jar.writestr('fabric.mod.json', json.dumps({'id': name}))
            self.assertEqual(online.artifacts(dist)[1], names)
            (dist / 'duplicate.jar').write_bytes(next(dist.glob('*.jar')).read_bytes())
            with self.assertRaises(ValueError):
                online.artifacts(dist)


if __name__ == '__main__':
    unittest.main()
