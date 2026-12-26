import os
from pathlib import Path
import tempfile
import unittest

if __package__:
    from . import variants
else:
    import variants


class VariantTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        self.digest = root / 'snapshot'
        self.resources = root / 'resources'
        self.resources.mkdir()
        self.hud = root / 'classes/io/wifi/starrailexpress/TrainHudChrome.class'
        self.hud.parent.mkdir(parents=True)
        self.hud.write_bytes(b'before')
        self.jars = [root/name for name in ['habitrain_core-1-dev.jar', 'shared.jar', 'qihai-1-dev.jar']]
        for jar in self.jars:
            jar.write_bytes(b'before')
        paths = [root / 'classes', *self.jars]
        self.cp = root / 'client.args'
        self.cp.write_text('-classpath\n"' + os.pathsep.join(map(str, paths)) + '"\n')
        self.lock = variants.fingerprint(paths, self.resources)
        variants.freeze(self.cp, self.lock, self.digest)
        for path in (self.hud, self.jars[0], self.jars[-1]):
            path.write_bytes(b'after')

    def select(self, variant):
        return variants.classpath(variants.select(self.cp, self.resources, self.digest, variant,
                                                  self.root / (variant + '.args')))

    def test_only_requested_artifact_is_current(self):
        for key in variants.VARIANTS:
            hud, cache, shared, queue = self.select(key)
            self.assertEqual(shared.read_bytes(), b'before')
            for name, file in [('hud', hud / self.hud.relative_to(self.root/'classes')),
                               ('queue', queue), ('cache', cache)]:
                self.assertEqual(file.read_bytes(), b'after' if name == key else b'before')

    def test_drift_in_unrelated_jar_or_resources_is_rejected(self):
        self.jars[1].write_bytes(b'drift')
        with self.assertRaises(ValueError):
            self.select('hud')
        self.jars[1].write_bytes(b'before')
        (self.resources / 'pack.json').write_text('{}')
        with self.assertRaises(ValueError):
            self.select('queue')

    def test_corrupt_snapshot_or_stale_freeze_rejected(self):
        (self.digest/self.jars[0].name).write_bytes(b'modified')
        with self.assertRaises(ValueError):
            self.select('cache')
        with self.assertRaises(ValueError):
            variants.freeze(self.cp, self.lock, self.root/'other')
