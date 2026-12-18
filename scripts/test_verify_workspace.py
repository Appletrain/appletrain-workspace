"""The source and release gates must agree even if the version did not change."""

import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from verify_workspace import check_artifact


class ProductionInventoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.jar = self.root / "test.jar"
        self.meta = {"mixins": [{"config": "client.json", "environment": "client"}, "common.json"]}
        self.client = {"package": "test.client", "client": ["A"]}
        self.common = {"package": "test", "mixins": ["B"], "server": ["C"]}
        for name, obj in [("fabric.mod.json", self.meta), ("client.json", self.client), ("common.json", self.common)]:
            (self.root / name).write_text(json.dumps(obj), encoding="utf-8")

    def pack(self, missing=False):
        with ZipFile(self.jar, "w") as z:
            for name, obj in [("fabric.mod.json", self.meta), ("client.json", self.client), ("common.json", self.common)]:
                z.writestr(name, json.dumps(obj))
            for cls in ["test/client/A", "test/B", "test/C"]:
                if not missing or cls != "test/client/A":
                    z.writestr(cls + ".class", b"placeholder")

    def test_all_three_sections(self):
        self.pack()
        inventory = []
        self.assertEqual(check_artifact(self.root, self.jar, inventory), 3)
        self.assertEqual(inventory[0], {"config": "client.json", "environment": "client",
                                        "side": "client", "class": "test.client.A"})
        self.assertEqual(inventory[-1]["side"], "server")

    def test_missing_class(self):
        self.pack(missing=True)
        with self.assertRaisesRegex(ValueError, "missing test.client.A"):
            check_artifact(self.root, self.jar)

    def test_environment(self):
        self.meta["mixins"][0]["environment"] = "server"
        self.pack()
        with self.assertRaisesRegex(ValueError, "differ"):
            check_artifact(self.root, self.jar)

    def test_config_order(self):
        self.meta["mixins"].reverse()
        self.pack()
        with self.assertRaisesRegex(ValueError, "differ"):
            check_artifact(self.root, self.jar)

    def test_config_side(self):
        self.client["mixins"] = self.client.pop("client")
        self.pack()
        with self.assertRaisesRegex(ValueError, "differ"):
            check_artifact(self.root, self.jar)

    def test_missing_config(self):
        self.meta["mixins"].pop()
        self.pack()
        with self.assertRaisesRegex(ValueError, "differ"):
            check_artifact(self.root, self.jar)
