"""Synthetic workspace only. No network and no changes to a real checkout."""
import json, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "ws"
        self.child = self.root / "mods" / "demo"
        self.child.mkdir(parents=True)
        self.jar = self.root / "dist" / "sample.jar"
        self.jar.parent.mkdir()
        self.vendor = self.root / "shared-libs" / "sample.jar"
        self.vendor.parent.mkdir()
        self.vendor.write_bytes(b"sample")
        self.package("1")
        (self.root / ".gitignore").write_text("mods/\nshared-libs/\ndist/\n")
        m = dict(status="active",id="demo",dir="mods/demo",mod_id="sample",version="1")
        (self.root / "workspace.manifest.json").write_text(json.dumps({"mods":[m]}))
        (self.child / "test.txt").write_text("ok")
        for cwd in [self.child, self.root]:
            for args in [["init","-q"],["add","."],["-c","user.name=Test","-c","user.email=test@example.invalid",
                    "-c","commit.gpgsign=false","-c","core.hooksPath="+str(self.root/"no-hooks"),"commit","-qm","test"]]:
                subprocess.run(["git"]+args,cwd=cwd,check=True)

    def package(self, version):
        with zipfile.ZipFile(self.jar, "w") as z:
            z.writestr("fabric.mod.json",json.dumps(dict(id="sample",version=version)))

    def call(self, code, *args):
        proc = subprocess.run([sys.executable,"-B",str(Path(__file__).with_name("snapshot.py")),
                              str(self.root),*args],capture_output=True,text=True)
        self.assertEqual(proc.returncode,code,proc.stdout+proc.stderr)
        return json.loads(proc.stdout)

    def test_repeat_and_change(self):
        before = self.root.parent / "before.json"
        before.write_text(json.dumps(self.call(0)))
        self.assertFalse(self.call(0,"--compare",str(before))["changed_paths"])
        self.vendor.write_bytes(b"new")
        self.assertIn("/sha256/shared-libs/sample.jar",self.call(1,"--compare",str(before))["changed_paths"])

    def test_missing_repo(self):
        self.child.rename(self.child.with_name("moved"))
        self.assertTrue(self.call(2)["findings"])

    def test_dirty(self):
        (self.child / "test.txt").write_text("dirty")
        self.assertTrue(self.call(2)["repositories"]["demo"]["dirty"])

    def test_wrong_version(self):
        self.package("2")
        self.assertTrue(self.call(2)["findings"])

    def test_duplicate(self):
        (self.jar.parent/"duplicate.jar").write_bytes(self.jar.read_bytes())
        self.assertTrue(self.call(2)["findings"])

    def test_missing_dist(self):
        self.jar.unlink()
        self.assertTrue(self.call(2)["findings"])


if __name__ == "__main__":
    unittest.main()
