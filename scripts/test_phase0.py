"""Regression checks for the Phase 0 workspace commands. No Gradle or network required."""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from build_order import build_order
from check_mixin_ratchet import main as ratchet
from purge_loom_cache import purge_workspace_loom_caches
import sync_geckolib
import sync_pifu_vendor


def mod(name, *deps, layer=3, **kwargs):
    return dict(id=name, dir=f"mods/{name}", status="active", layer=layer, depends_on=deps, **kwargs)


class PhaseZeroTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def manifest(self, *mods):
        (self.root / "workspace.manifest.json").write_text(json.dumps({"mods": mods}), encoding="utf-8")

    def test_build_order_respects_same_layer_edges(self):
        order = build_order({"mods": [mod("a", "z"), mod("b", layer=4), mod("z"), mod("skip", build=False)]})
        self.assertEqual([m["id"] for m in order], ["z", "a", "b"])

    def test_invalid_build_plan(self):
        for mods in ([], [mod("a"), mod("a")], [mod("a", "b")], [mod("a", "b"), mod("b", build=False)],
                     [mod("a", "b"), mod("b", "a")], [mod("a", "b"), mod("b", layer=4)]):
            with self.subTest(mods=mods), self.assertRaises(ValueError):
                build_order({"mods": mods})

    def cache(self):
        self.manifest(mod("a", maven="org.example:api:1.0"), mod("b", maven="org.example:lib:1.0"),
                      mod("leaf", "a", "b", layer=4))
        return self.root / "mods/leaf/.gradle/loom-cache/remapped_mods/remapped"

    def test_purge_scope_and_dry_run(self):
        cache = self.cache()
        invalidate = [cache / "org/example/api-12345678", cache / "unspecified/api-1.0-abcdef12"]
        keep = [cache / "org/example/lib-12345678", cache / "other/api-12345678",
                cache / "org/example/api-backup", self.root / "dist/api-12345678"]
        for entry in invalidate + keep:
            entry.mkdir(parents=True)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(purge_workspace_loom_caches(self.root, True, "a"), 2)
            self.assertTrue(all(p.exists() for p in invalidate))
            self.assertEqual(purge_workspace_loom_caches(self.root, published="a"), 2)
        self.assertTrue(all(p.exists() for p in keep))
        self.assertFalse(any(p.exists() for p in invalidate))

    def test_purge_refuses_symlink(self):
        cache = self.cache()
        cache.mkdir(parents=True)
        protected = self.root / "backup/api-12345678"
        protected.mkdir(parents=True)
        try:
            (cache / "unspecified").symlink_to(protected.parent, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"Cannot make test symlink: {exc}")
        with self.assertRaises(ValueError):
            purge_workspace_loom_caches(self.root)
        self.assertTrue(protected.is_dir())

    def audit(self, *args):
        with patch.object(sys, "argv", ["check", "--workspace", str(self.root), *args]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return ratchet()

    def test_missing_modules_cannot_pass(self):
        self.manifest()
        with self.assertRaises(SystemExit):
            self.audit()
        self.manifest(mod("bing"))
        for args in (["--mod", "missing"], ["--all"]):
            with self.assertRaises(SystemExit):
                self.audit(*args)
        self.assertEqual(self.audit("--mod", "bing"), 1)

    def test_fabric_config_and_disabled_module_are_counted(self):
        self.manifest(mod("bing", build=False))
        main = self.root / "mods/bing/src/main"
        (main / "java").mkdir(parents=True)
        res = main / "resources"
        res.mkdir()
        (res / "fabric.mod.json").write_text('{"mixins":[{"config":"custom.json"}]}')
        (res / "custom.json").write_text('{"client":["One"]}')
        self.assertEqual(self.audit("--mod", "bing"), 1)
        self.assertEqual(self.audit("--report-only"), 0)
        (res / "custom.json").write_text('{}')
        self.assertEqual(self.audit("--mod", "bing"), 0)
        for source in ("class A { void f(){ field.setAccessible ( true ); } }",
                       "import net.minecraft.client.gui.screens.Screen;\n@Mixin(Screen.class) interface A { @Invoker void f(); }"):
            (main / "java/Compat.java").write_text(source)
            self.assertEqual(self.audit("--mod", "bing"), 1)

    def test_ordinary_client_classes_cannot_bypass_reflection_gate(self):
        self.manifest(mod("bing"))
        main = self.root / "mods/bing/src/main"
        (main / "resources").mkdir(parents=True)
        (main / "resources/fabric.mod.json").write_text("{}")
        (main / "java").mkdir()
        controller = main / "java/Controller.java"
        for call in ("field.setAccessible( /* access */ true )", "field.trySetAccessible()",
                     "AccessibleObject.setAccessible(fields, true)"):
            with self.subTest(call=call):
                controller.write_text("class Controller { void run() {" + call + ";} }")
                self.assertEqual(self.audit("--strict", "--mod", "bing"), 1)
        controller.write_text('class Controller { String s = "setAccessible(true)"; /* trySetAccessible() */ }')
        self.assertEqual(self.audit("--strict", "--mod", "bing"), 0)

    def test_invalid_vendor_file_is_preserved(self):
        jar = self.root / sync_geckolib.JAR
        jar.write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            sync_geckolib.sync_geckolib(self.root)
        self.assertEqual(jar.read_bytes(), b"unexpected")

    def test_sync_pifu_vendor_extracts_and_verifies_embedded_jars(self):
        mae_bytes = b"fake-mae-jar-content"
        sbm_buf = io.BytesIO()
        with zipfile.ZipFile(sbm_buf, "w") as z_sbm:
            z_sbm.writestr(sync_pifu_vendor.MAE_ENTRY, mae_bytes)
        sbm_bytes = sbm_buf.getvalue()
        tacz_path = self.root / sync_pifu_vendor.TACZ_JAR
        with zipfile.ZipFile(tacz_path, "w") as z_tacz:
            z_tacz.writestr(sync_pifu_vendor.SBM_ENTRY, sbm_bytes)

        sbm_sha = hashlib.sha256(sbm_bytes).hexdigest()
        mae_sha = hashlib.sha256(mae_bytes).hexdigest()
        with patch.object(sync_pifu_vendor, "SBM_SHA256", sbm_sha), \
                patch.object(sync_pifu_vendor, "MAE_SHA256", mae_sha), \
                contextlib.redirect_stdout(io.StringIO()):
            sync_pifu_vendor.sync_pifu_vendor(self.root)
            self.assertEqual((self.root / sync_pifu_vendor.SBM_JAR).read_bytes(), sbm_bytes)
            self.assertEqual((self.root / sync_pifu_vendor.MAE_JAR).read_bytes(), mae_bytes)
            # Idempotent on second run and fails without overwriting tampered files.
            sync_pifu_vendor.sync_pifu_vendor(self.root)
            (self.root / sync_pifu_vendor.MAE_JAR).write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                sync_pifu_vendor.sync_pifu_vendor(self.root)
            self.assertEqual((self.root / sync_pifu_vendor.MAE_JAR).read_bytes(), b"tampered")

    def test_wildcards_cannot_hide_behind_formatting(self):
        self.manifest(mod("bing"))
        main = self.root / "mods/bing/src/main"
        (main / "resources").mkdir(parents=True)
        (main / "resources/fabric.mod.json").write_text("{}")
        (main / "java").mkdir()
        source = main / "java/Injection.java"
        for method in ('method="*"', 'method = {\n"known", "*" }'):
            with self.subTest(method=method):
                source.write_text('@Mixin(External.class) class Injection { @Inject(' + method + ') void f(){} }')
                self.assertEqual(self.audit("--strict", "--mod", "bing"), 1)


if __name__ == "__main__":
    unittest.main()
