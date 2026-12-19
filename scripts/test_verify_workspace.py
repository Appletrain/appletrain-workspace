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

    def pack(self, missing=False, client=b"placeholder"):
        with ZipFile(self.jar, "w") as z:
            for name, obj in [("fabric.mod.json", self.meta), ("client.json", self.client), ("common.json", self.common)]:
                z.writestr(name, json.dumps(obj))
            for cls in ["test/client/A", "test/B", "test/C"]:
                if not missing or cls != "test/client/A":
                    z.writestr(cls + ".class", client if cls == "test/client/A" else b"placeholder")

    def test_client_adapter_must_run_once_through_role_discovery(self):
        key = "sre:role_client_bootstrap"
        cls = "test.client.A"
        for entries in ({"client": [cls]}, {key: [cls, cls]}, {key: [cls], "client": [{"value": cls}]}):
            with self.subTest(entries=entries):
                self.meta["entrypoints"] = entries
                self.pack(client=b"io/wifi/starrailexpress/api/registry/RoleClientBootstrap$Initializer")
                with self.assertRaisesRegex(ValueError, "exactly one sre:role_client_bootstrap"):
                    check_artifact(self.root, self.jar)
        self.meta["entrypoints"] = {key: [cls], "client": ["test.B"]}
        (self.root / "fabric.mod.json").write_text(json.dumps(self.meta), encoding="utf-8")
        self.pack(client=b"io/wifi/starrailexpress/api/registry/RoleClientBootstrap$Initializer")
        check_artifact(self.root, self.jar)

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

    def role_pack(self, include_asset=True):
        self.meta["entrypoints"] = {"sre:role_bootstrap": ["test.B"]}
        (self.root / "fabric.mod.json").write_text(json.dumps(self.meta), encoding="utf-8")
        self.pack()
        with ZipFile(self.jar, "a") as z:
            for kind in (["data", "assets"] if include_asset else ["data"]):
                path = f"{kind}/test/sre_roles/team/example.json"
                file = self.root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("{}", encoding="utf-8")
                z.write(file, path)

    def test_v3_roles_must_ship_matching_assets(self):
        self.role_pack(include_asset=False)
        with self.assertRaisesRegex(ValueError, "missing role assets"):
            check_artifact(self.root, self.jar)

    def test_v3_inventory_and_data_only_drift(self):
        self.role_pack()
        roles = []
        check_artifact(self.root, self.jar, roles=roles)
        self.assertEqual(roles, ["test:team/example"])
        role = self.root / "data/test/sre_roles/team/example.json"
        role.write_text('{"load_mode":"disabled"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "stale role resource"):
            check_artifact(self.root, self.jar)

    def test_legacy_bootstrap_cannot_return(self):
        for key in ("habitrain:role_extensions", "habitrain:role_client_extensions",
                    "habitrain_core:role_overrides", "sre:role_registration"):
            with self.subTest(key=key):
                self.meta["entrypoints"] = {key: ["test.B"]}
                self.pack()
                with self.assertRaisesRegex(ValueError, "obsolete role entrypoint"):
                    check_artifact(self.root, self.jar)

    def test_old_role_version_in_source_or_jar_is_rejected(self):
        self.meta["custom"] = {"habitrain_core:role_api": "2.0"}
        self.pack()
        with self.assertRaisesRegex(ValueError, "obsolete role API version"):
            check_artifact(self.root, self.jar)
        (self.root / "fabric.mod.json").write_text(json.dumps(self.meta), encoding="utf-8")
        self.meta["custom"]["habitrain_core:role_api"] = "3.0"
        self.pack()
        with self.assertRaisesRegex(ValueError, "obsolete role API version"):
            check_artifact(self.root, self.jar)
