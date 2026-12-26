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

    def test_only_actions_checkout_rewrites_the_aliyun_gradle_url(self):
        mirror = b"mirrors.aliyun.com/macports/distfiles/gradle/"
        official = b"services.gradle.org/distributions/"
        with tempfile.TemporaryDirectory() as tmp, patch.object(ci, "PLAN", Path(tmp) / "sources.json"), \
                patch("ci_release.subprocess.run"), patch("ci_release.subprocess.check_output", return_value="1" * 40):
            root = Path(tmp) / "sample"
            properties = root / "gradle/wrapper/gradle-wrapper.properties"
            properties.parent.mkdir(parents=True)
            for actions, scheme, url, expected in [
                ("true", b"https://", mirror, official),
                ("true", rb"https\://", mirror, official),
                ("false", b"https://", mirror, mirror),
                ("true", b"https://", official, official),
                ("true", b"https://", b"mirrors.aliyun.com/other/", b"mirrors.aliyun.com/other/"),
                ("true", b"https://", b"example.org/", b"example.org/"),
            ]:
                with self.subTest(actions=actions, scheme=scheme, url=url), \
                        patch.dict(os.environ, GITHUB_ACTIONS=actions, GITHUB_EVENT_NAME="workflow_dispatch"):
                    prefix = b"# distributionUrl=https://" + mirror + b"old.zip\r\ndistributionUrl=" + scheme
                    suffix = b"gradle-9.6.1-bin.zip\r\ndistributionSha256Sum=" + b"a" * 64 + b"\nnetworkTimeout=80000"
                    properties.write_bytes(prefix + url + suffix)
                    ci.checkout([{**self.mods[0], "dir": str(root)}])
                    self.assertEqual(properties.read_bytes(), prefix + expected + suffix)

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
