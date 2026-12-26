import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import ci_release as ci
from release_plan import digest


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.mods = [{"id": "sample", "repo": "Appletrain/example", "branch": "master"}]
        self.payload = dict(mod_id="sample", repo="Appletrain/example", ref="refs/heads/master", sha="1" * 40)

    def test_dispatch_pins_only_the_manifest_branch(self):
        self.assertEqual(ci.trigger(self.mods, self.payload), ("sample", "1" * 40))
        for key, value in [("mod_id", "other"), ("repo", "fork/example"),
                           ("ref", "refs/heads/main"), ("sha", "--help"), ("sha", "0" * 39)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                ci.trigger(self.mods, {**self.payload, key: value})

    def test_public_access_required_for_every_module(self):
        with tempfile.TemporaryDirectory() as tmp, patch("ci_release.subprocess.run") as run, patch("sys.stdout"):
            output = Path(tmp) / "output"
            with patch.dict(os.environ, GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(Path(tmp) / "summary")):
                for status, stdout, stderr, expected in [(0, "public", "", "true"), (0, "private", "", "false"),
                                                        (1, "", "HTTP 404", "false")]:
                    run.return_value = subprocess.CompletedProcess([], status, stdout, stderr)
                    ci.ready(self.mods)
                    self.assertEqual(output.read_text().splitlines()[-1], "ready=" + expected)
                run.return_value = subprocess.CompletedProcess([], 1, "", "HTTP 403")
                with self.assertRaises(RuntimeError):
                    ci.ready(self.mods)

    def test_only_runtime_jars_go_into_bundle(self):
        modules = ci.build_order(ci.read_json(Path("workspace.manifest.json")))
        with tempfile.TemporaryDirectory() as tmp, patch.object(ci, "DIST", Path(tmp)), \
                patch.object(ci, "PLAN", Path(tmp) / "sources.json"), \
                patch.dict(os.environ, GITHUB_RUN_ID="1", GITHUB_REPOSITORY="Appletrain/appletrain-workspace",
                           GITHUB_SHA="1" * 40):
            sources = {m["id"]: "2" * 40 for m in modules}
            ci.PLAN.write_text(json.dumps(sources))
            jars = set()
            for mod in modules:
                name = mod["id"] + ".jar"
                jars.add(name)
                with ZipFile(ci.DIST / name, "w") as jar:
                    jar.writestr("fabric.mod.json", json.dumps({"id": mod["mod_id"], "version": mod["version"]}))
            ci.package(modules)
            with ZipFile(ci.DIST / "Appletrain-mods.zip") as bundle:
                self.assertEqual(set(bundle.namelist()), jars)
            sums = (ci.DIST / "SHA256SUMS.txt").read_text().splitlines()
            self.assertEqual(len(sums), len(jars) + 1)
            for line in sums:
                checksum, name = line.split("  ")
                self.assertEqual(checksum, digest(ci.DIST / name))
            with ZipFile(ci.DIST / "extra-dev.jar", "w"):
                pass
            with self.assertRaises(ValueError):
                ci.package(modules)
            (ci.DIST / "extra-dev.jar").unlink()
            (ci.DIST / jars.pop()).unlink()
            with self.assertRaises(ValueError):
                ci.package(modules)
