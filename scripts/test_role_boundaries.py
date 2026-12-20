"""Exercise G03 against real Java 21 bytecode in temporary JARs, without a game install."""

import contextlib
from datetime import date
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from audit_api_consumers import constant_pool
import role_boundaries as rb


def policy(edges, expiry="2099-12-31", kind="bootstrap"):
    return {"format": 1, "groups": [dict(kind=kind, owner="A", expires=expiry, alternative="content hook",
                                         removal_test="engine startup", edges=sorted(edges))]}


def compile_classes(directory, sources):
    files = []
    for binary, body in sources.items():
        package, _, name = binary.rpartition("/")
        file = directory / (binary + ".java")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"package {package.replace('/', '.')}; public class {name} {{ {body} }}", encoding="utf-8")
        files.append(str(file))
    subprocess.run(["javac", "--release", "21", "-proc:none", "-g:none", "-d", str(directory), *files], check=True)


def pack(path, directory, names, **metadata):
    with ZipFile(path, "w") as jar:
        jar.writestr("fabric.mod.json", json.dumps({"id": path.stem, **metadata}))
        for name in names:
            jar.write(directory / (name + ".class"), name + ".class")
    return path


class RoleBoundaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.runtime = cls.root / "runtime"
        game = rb.ENGINE + "game/GameUtils"
        role = rb.ENGINE + "api/TMMRoles"
        contract = rb.ENGINE + "contract/PlayerParticipation"
        content = "org/agmas/noellesroles/role/Content"
        core = "com/habitrain/core/api/RoleBindings"
        spi = "com/habitrain/core/api/spi/CoreSpi"
        allowed = "public static boolean allowed(int player) { return true; }"
        api = {game: allowed, role: "public static Object CUCKOO;", contract: "", core: "", spi: ""}
        compile_classes(cls.root / "headers", api)
        cls.source = rb.ENGINE + "api/registry/BuiltinRoleBootstrap"
        compile_classes(cls.runtime, {
            **api,
            game: allowed + """
                public static boolean allowed(String player) { return false; }
                public static int hidden;
                public static void resetServerState() {}
            """,
            content: "public static int register() { return 0; }",
            cls.source: """
                int register() { return org.agmas.noellesroles.role.Content.register(); }
                static class Nested {
                    int register() { return org.agmas.noellesroles.role.Content.register(); }
                }
            """,
            rb.ENGINE + "cca/Rules": """
                boolean branch() {
                    return io.wifi.starrailexpress.api.TMMRoles.CUCKOO.equals("demo:watch");
                }
            """,
            "demo/Direct": "java.util.List<org.agmas.noellesroles.role.Content> implementation;",
            "demo/Indirect": """
                void inspect() throws Exception {
                    Class.forName("org.agmas.noellesroles.role.Content").getDeclaredMethod("register");
                }
            """,
            "demo/Bad": """
                Runnable task = io.wifi.starrailexpress.game.GameUtils::resetServerState;
                int value = io.wifi.starrailexpress.game.GameUtils.hidden;
                boolean ok = io.wifi.starrailexpress.game.GameUtils.allowed("x");
            """,
            "demo/Good": """
                com.habitrain.core.api.RoleBindings bindings;
                io.wifi.starrailexpress.contract.PlayerParticipation participant;
                boolean ok = io.wifi.starrailexpress.game.GameUtils.allowed(1);
            """,
            "demo/Spi": "com.habitrain.core.api.spi.CoreSpi privateHost;",
        })
        cls.artifacts = {rb.SRE: pack(cls.root / "sre.jar", cls.runtime, [game, role, contract, content]),
                         rb.CORE: pack(cls.root / "core.jar", cls.runtime, [core, spi])}
        cls.headers = [pack(cls.root / path, cls.root / "headers", names) for path, names in (
            ("sre-api.jar", [contract]), ("sre-role-api.jar", [game, role]), ("core-api.jar", [core, spi]))]

    def edges(self, source):
        pool = constant_pool((self.runtime / (source + ".class")).read_bytes())
        return rb.inspect(source, pool, engine=True, headers={}, upstream={}, roles={"demo:watch"})

    def scan(self, name, **metadata):
        jar = pack(self.root / "demo.jar", self.runtime, [name], **metadata)
        return rb.scan({**self.artifacts, "demo": jar}, self.headers, {"format": 1, "groups": []}, probes={"demo"})

    def test_bootstrap_must_be_an_exact_declaration_even_for_fully_qualified_types(self):
        edges, _, _ = self.edges(self.source)
        self.assertEqual(edges, {
            self.source + " -> org/agmas/noellesroles/role/Content",
            self.source + " -> org/agmas/noellesroles/role/Content#register:()I",
        })
        self.assertEqual(rb.compare(edges, policy(edges), date(2026, 12, 20)), (set(), set()))
        blocked, _ = rb.compare(edges, {"format": 1, "groups": []}, date(2026, 12, 20))
        self.assertEqual(len(blocked), 2)

    def test_same_count_swap_from_nested_caller_and_expiry_both_fail(self):
        old, _, _ = self.edges(self.source)
        new, _, _ = self.edges(self.source + "$Nested")
        self.assertEqual(len(old), len(new))
        errors, unused = rb.compare(new, policy(old, "2026-12-20"), date(2026, 12, 20))
        self.assertEqual(unused, old)
        self.assertEqual(sum(e.startswith("Expired") for e in errors), len(old))
        self.assertEqual(sum("$Nested ->" in e for e in errors), len(new))

    def test_debt_needs_owner_and_removal_criteria_without_wildcards_or_duplicates(self):
        for key in ("owner", "expires", "alternative", "removal_test"):
            data = policy(["A -> B"])
            del data["groups"][0][key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                rb.compare(set(), data, date.today())
        for invalid in (["A -> *"], ["A -> B", "A -> B"]):
            with self.assertRaises(ValueError):
                rb.compare(set(), policy(invalid), date.today())

    def test_descriptor_only_and_implementation_members_including_method_handle_are_blocked(self):
        errors = self.scan("demo/Direct")["violations"]
        self.assertEqual(errors, ["demo: demo/Direct -> implementation org/agmas/noellesroles/role/Content"])
        errors = self.scan("demo/Bad")["violations"]
        self.assertEqual(len(errors), 3)
        for name in ("#hidden:I", "#resetServerState:()V", "#allowed:(Ljava/lang/String;)Z"):
            self.assertTrue(any(name in e for e in errors), errors)

    def test_reflection_and_role_conditions_require_explicit_manual_review(self):
        report = self.scan("demo/Indirect")
        self.assertEqual(report["violations"], [])
        rows = report["review"]["demo"]
        self.assertTrue(any("reflection demo/Indirect -> java/lang/Class#forName:" in r for r in rows))
        self.assertIn("class-name demo/Indirect -> org.agmas.noellesroles.role.Content", rows)
        edges, manual, errors = self.edges(rb.ENGINE + "cca/Rules")
        self.assertEqual(edges | errors, set())
        self.assertIn("role-id " + rb.ENGINE + "cca/Rules -> demo:watch", manual)
        self.assertTrue(any("role-field " in row and "TMMRoles#CUCKOO:" in row for row in manual))

    def test_probes_cannot_import_host_spi_shadow_classes_or_add_mixins(self):
        self.assertIn("SPI com/habitrain/core/api/spi/CoreSpi", self.scan("demo/Spi")["violations"][0])
        self.assertIn("shadowed", self.scan(rb.ENGINE + "game/GameUtils")["violations"][0])
        self.assertIn("mixins", self.scan("demo/Good", mixins=["demo.mixins.json"])["violations"][0])

    def test_frozen_three_classifier_consumer_and_failure_evidence(self):
        out = self.root / "proof.json"
        with contextlib.redirect_stdout(io.StringIO()):
            for source in ("demo/Good", "demo/Bad"):
                path = pack(self.root / "probe.jar", self.runtime, [source],
                            entrypoints={"sre:role_bootstrap": [source.replace("/", ".")]})
                if source == "demo/Good":
                    rb.verify([], {}, frozen=self.root, probes=[path], report=out)
                    proof = json.loads(out.read_text("utf-8"))
                    self.assertEqual(proof["violations"], [])
                    self.assertEqual(len(proof["headers"]), 3)
                    self.assertTrue(any("sre:role_bootstrap" in row for row in proof["review"]["probe"]))
                else:
                    with self.assertRaisesRegex(ValueError, "implementation member"):
                        rb.verify([], {}, frozen=self.root, probes=[path], report=out)
                    self.assertEqual(len(json.loads(out.read_text("utf-8"))["violations"]), 3)
