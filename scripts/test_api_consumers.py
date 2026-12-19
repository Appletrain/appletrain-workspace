"""Regression tests for type and invocation detection in the release constant pool."""

import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from audit_api_consumers import (CORE, CORE_ISOLATED, CORE_ROLES, ROLES, SRE, WALLET, check_inputs, constant_pool, declared_roles,
                                 references, retired_role_types)


def method_pool(owner, name, descriptor, kind=10):
    def utf8(value):
        data = value.encode()
        return b"\x01" + struct.pack(">H", len(data)) + data

    # Include a two-slot long and a method handle like an invokedynamic bootstrap.
    header = struct.pack(">IHHH", 0xCAFEBABE, 0, 65, 10)
    return constant_pool(header + utf8(owner) + b"\x07\x00\x01" + utf8(name) + utf8(descriptor)
                         + struct.pack(">BHHBHH", 12, 3, 4, kind, 2, 5)
                         + b"\x05" + bytes(8) + b"\x0f\x05\x00\x06")


class InvocationTests(unittest.TestCase):
    def test_forbidden_method_references(self):
        for name in ("addToBalance", "setBalance"):
            with self.subTest(name=name):
                self.assertEqual(references(method_pool(WALLET, name, "(I)V")), ({WALLET}, {name}))
        for name in ("registerRole", "registerBuiltin"):
            with self.subTest(name=name):
                self.assertEqual(references(method_pool(ROLES, name, "(LRole;)LRole;")), ({ROLES}, {name}))

    def test_retired_role_adapters_are_rejected_even_in_interface_calls(self):
        for owner, name in [
            ("io/wifi/starrailexpress/api/SRERole", "registerAs"),
            ("io/wifi/starrailexpress/api/RoleSkill", "registerLegacy"),
            ("com/habitrain/core/api/role/v2/definition/RoleDefinition", "fromRole"),
            ("com/habitrain/core/api/role/v3/definition/RoleDefinition", "fromRole"),
        ]:
            with self.subTest(owner=owner, name=name):
                self.assertEqual(references(method_pool(owner, name, "(LRole;)V", 11)), ({owner}, {name}))

    def test_role_types_must_be_v3_including_generic_references(self):
        old = {CORE_ROLES + path for path in ("RoleOverrideApi", "v1/RoleKey", "v2/client/RoleHudSpec")}
        types, _ = references([None, *("Ljava/util/List<L" + name + ";>;" for name in old)])
        self.assertEqual(retired_role_types(types | {CORE_ROLES + "v3/RoleKey", "example/role/v2/Other"}), old)

    def test_unrelated_methods_and_new_signatures_are_allowed(self):
        for owner, name, descriptor in [
            ("example/Wallet", "addToBalance", "(I)V"),
            (WALLET, "addToBalance", "(II)V"),
            (WALLET, "award", "(ILCategory;)V"),
            ("example/Role", "registerAs", "(LId;)Z"),
        ]:
            with self.subTest(owner=owner, name=name):
                self.assertEqual(references(method_pool(owner, name, descriptor, 11)), ({owner}, set()))

    def test_invalid_input_fails_closed(self):
        with self.assertRaises(ValueError):
            constant_pool(b"not a class")
        with self.assertRaisesRegex(ValueError, "tag"):
            constant_pool(struct.pack(">IHHHB", 0xCAFEBABE, 0, 65, 2, 255))

    def test_descriptors_and_generics_without_class_constants(self):
        pool = [None, "([Lexample/Argument;)Lexample/Result;", "Ljava/util/List<Lexample/Item;>;"]
        types, calls = references(pool)
        self.assertEqual(types, {"example/Argument", "example/Result", "java/util/List", "example/Item"})
        self.assertFalse(calls)


class CompilerIsolationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.report = self.root / "build/reports/compile-isolation.json"
        self.report.parent.mkdir(parents=True)
        (self.root / "build.gradle").write_bytes(b"test")
        self.inputs = {"jars": ["game-1-api.jar"], "classes": ["example/Api.class"]}

    def verify(self, module="addon"):
        data = {"module": module, "build_sha256": hashlib.sha256(b"test").hexdigest(),
                "tasks": {"compileJava": self.inputs}}
        self.report.write_text(json.dumps(data), encoding="utf-8")
        return check_inputs(self.root, module, {"example/Api", "example/Role"}, {"example/Role"})

    def test_reject_implementation_even_when_renamed(self):
        self.assertEqual(self.verify(), {"compileJava": ["game-1-api.jar"]})
        self.inputs["classes"].append("example/Implementation.class")
        with self.assertRaisesRegex(ValueError, "implementation"):
            self.verify()

    def test_stale_loom_role_classes_are_rejected_even_if_unused(self):
        self.inputs["classes"].append(CORE_ROLES + "v2/RoleKey.class")
        with self.assertRaisesRegex(ValueError, "retired role API"):
            self.verify()

    def test_reject_legacy_main_and_dev_inputs(self):
        for suffix in ("-legacy-api", "", "-dev"):
            self.inputs["jars"] = [f"game-1{suffix}.jar"]
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, "libraries"):
                self.verify()

    def test_require_explicit_role_contract_and_keep_cosmetics_isolated(self):
        self.inputs["classes"].append("example/Role.class")
        with self.assertRaisesRegex(ValueError, "undeclared"):
            self.verify()
        self.inputs["jars"].append("game-1-role-api.jar")
        self.verify()
        for mod in ("habitrain-skins", "pifu-mod"):
            with self.subTest(mod=mod), self.assertRaisesRegex(ValueError, "base API"):
                self.verify(mod)

    def test_require_current_inventory_and_unique_contracts(self):
        with self.assertRaisesRegex(ValueError, "missing compiler"):
            check_inputs(self.root, "addon", set(), set())
        self.verify()
        (self.root / "build.gradle").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "stale"):
            check_inputs(self.root, "addon", set(), set())
        declarations = self.root / "src/roleApi"
        declarations.mkdir(parents=True)
        (declarations / "roles.api").write_text("class example/A\n" * 2, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            declared_roles(self.root)

    def test_release_cannot_link_a_type_missing_from_compile_inputs(self):
        self.verify()
        with self.assertRaisesRegex(ValueError, "outside the compile inputs"):
            check_inputs(self.root, "addon", {"example/Api", "example/Other"}, set(), {"example/Other"})


class CoreIsolationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "build.gradle").write_bytes(b"project")
        self.config = self.root / "gradle/api-sourceset-isolation.gradle"
        self.config.parent.mkdir()
        self.config.write_bytes(b"isolation")
        self.report = self.root / "build/reports/compile-isolation.json"
        self.report.parent.mkdir(parents=True)
        self.tasks = {"compileJava": {"classes": ["game/Impl.class"], "jars": ["star_rail_express-5.1-dev.jar"],
                                      "sources": ["src/main/java/Adapter.java"]}}
        for task, path in CORE_ISOLATED.items():
            source = self.root / path / "Rule.java"
            source.parent.mkdir(parents=True)
            source.touch()
            self.tasks[task] = {
                "sources": [source.relative_to(self.root).as_posix()],
                "classes": ["game/Base.class", "game/Role.class"] + ([] if task == "compileApiJava" else ["core/Api.class"]),
                "jars": ["star_rail_express-5.1-api.jar", "star_rail_express-5.1-role-api.jar"],
            }

    def verify(self):
        self.report.write_text(json.dumps({
            "format": 2, "module": CORE, "build_sha256": hashlib.sha256(b"project").hexdigest(),
            "isolation_sha256": hashlib.sha256(b"isolation").hexdigest(), "tasks": self.tasks,
        }), encoding="utf-8")
        owners = {"game/Base": SRE, "game/Role": SRE, "game/Impl": SRE, "core/Api": CORE, "core/Impl": CORE}
        return check_inputs(self.root, CORE, {"game/Base", "game/Role"}, {"game/Role"},
                            owners=owners, downstream=False, local_api={"core/Api"})

    def test_impl_class_cannot_hide_in_renamed_jar_or_directory(self):
        self.verify()
        for task in CORE_ISOLATED:
            for name in ["game/Impl", "core/Impl"] + (["core/Api"] if task == "compileApiJava" else []):
                with self.subTest(task=task, name=name):
                    self.tasks[task]["classes"].append(name + ".class")
                    with self.assertRaisesRegex(ValueError, "implementation"):
                        self.verify()
                    self.tasks[task]["classes"].pop()

    def test_dev_or_missing_header_is_rejected(self):
        rules = self.tasks["compileRoleRulesJava"]
        rules["jars"][0] = "star_rail_express-5.1-dev.jar"
        with self.assertRaisesRegex(ValueError, ":role-api"):
            self.verify()
        rules["jars"][0] = "star_rail_express-5.1-api.jar"
        rules["classes"].remove("game/Role.class")
        with self.assertRaisesRegex(ValueError, "missing base or role"):
            self.verify()

    def test_isolation_cannot_be_skipped_or_stale(self):
        rule = self.tasks.pop("compileRoleRulesJava")
        with self.assertRaisesRegex(ValueError, "sources"):
            self.verify()
        self.tasks["compileRoleRulesJava"] = rule
        self.tasks["compileJava"]["sources"].extend(rule["sources"])
        with self.assertRaisesRegex(ValueError, "duplicated"):
            self.verify()
        self.tasks["compileJava"]["sources"].pop()
        self.config.write_bytes(b"updated")
        with self.assertRaisesRegex(ValueError, "stale isolation"):
            self.verify()
