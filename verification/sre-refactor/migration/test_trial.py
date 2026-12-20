import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile

if __package__:
    from . import trial
else:
    import trial


class MigrationTrial(unittest.TestCase):
    def jar(self, root, name, mod, version="1", content="base"):
        folder = self.folder / root
        folder.mkdir(exist_ok=True)
        file = folder / name
        with zipfile.ZipFile(file, "w") as archive:
            archive.writestr("fabric.mod.json", json.dumps(dict(id=mod, version=version)))
            archive.writestr("marker.txt", content)
        return file

    def cp(self, *files):
        path = self.folder / "server.args"
        path.write_text('-classpath\n"' + os.pathsep.join(map(str, files)) + '"\n', encoding="utf-8")
        return path

    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.folder = Path(sandbox.name).resolve()
        self.a = self.jar("source", "core-dev.jar", "core")
        self.b = self.jar("source", "timegap-dev.jar", "timegap")
        self.dev = {f.name: trial.run.digest(f) for f in (self.a, self.b)}

    def test_experiment_does_not_modify_the_original_or_removal_input(self):
        cp = self.cp(self.a, self.b)
        before = cp.read_bytes()
        paths = trial.classpaths(self.folder, cp, self.dev)
        self.assertEqual(paths[True], cp)
        self.assertEqual(paths[False].read_text(), f'-classpath\n"{self.a}"\n')
        other = self.jar("alt", self.b.name, "timegap", content="experiment")
        paths = trial.classpaths(self.folder, cp, self.dev, other)
        self.assertEqual(paths[True].read_text(), f'-classpath\n"{self.a}{os.pathsep}{other}"\n')
        self.assertEqual(paths[False].read_text(), f'-classpath\n"{self.a}"\n')
        self.assertEqual(cp.read_bytes(), before)
        self.assertEqual(trial.run.digest(self.b), self.dev[self.b.name])

    def test_wrong_or_unchanged_experiment_is_rejected(self):
        cp = self.cp(self.a, self.b)
        for wrong in (self.b, self.jar("name", "another.jar", "timegap"),
                      self.jar("version", self.b.name, "timegap", "2"),
                      self.jar("id", self.b.name, "other")):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                trial.classpaths(self.folder, cp, self.dev, wrong)

    def test_pinned_artifacts_cannot_be_omitted_duplicated_or_substituted(self):
        different = self.jar("alt", self.a.name, "core", content="changed")
        for jars in ((self.a,), (self.a, self.a, self.b), (self.a, self.b, self.b), (different, self.b)):
            with self.subTest(jars=jars), self.assertRaises(ValueError):
                trial.classpaths(self.folder, self.cp(*jars), self.dev)
        other = self.jar("source", "other.jar", "timegap")
        dev = dict(self.dev, **{other.name: trial.run.digest(other)})
        with self.assertRaisesRegex(ValueError, "one timegap"):
            trial.classpaths(self.folder, self.cp(self.a, self.b, other), dev)

    def test_verifier_compares_preset_xml_and_loaded_modules(self):
        for folder in ("reports", "config"):
            (self.folder / folder).mkdir()
        xml = self.folder / "reports/perf.xml"
        xml.write_text('<testsuite><testcase name="migrationgametest.extensionlifecycle"/></testsuite>')
        jars = self.folder / "loaded.txt"
        jars.write_text("core\ntimegap\n")
        (self.folder / "catalogue.txt").write_text("CLASSIC 260 4")
        (self.folder / "config/starrailexpress.json").write_text('{"balanceProfile":"CLASSIC"}')
        (self.folder / "loopback.hosts").write_text(trial.views.HOSTS)

        def verify(profile="CLASSIC", installed=True):
            return trial.verify(self.folder, profile, installed, ["core", "timegap"])

        self.assertEqual(verify()["items"], 4)
        with self.assertRaises(ValueError):
            verify("PRODUCTION_V5")
        with self.assertRaises(ValueError):
            verify(installed=False)
        jars.write_text("core\ntimegap\ncore\n")
        with self.assertRaises(ValueError):
            verify()
        jars.write_text("core\n")
        (self.folder / "catalogue.txt").write_text("CLASSIC 258 0")
        self.assertEqual(verify(installed=False)["items"], 0)
        xml.write_text('<testsuite><testcase name="migrationgametest.extensionlifecycle"><skipped/></testcase></testsuite>')
        with self.assertRaises(ValueError):
            verify(installed=False)
