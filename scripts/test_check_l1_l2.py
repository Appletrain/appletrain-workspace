"""Source, binary and baseline regressions for the two-module read-only check."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_l1_l2 as check


class BoundaryTests(unittest.TestCase):
    def test_network_thread_disconnect_requires_scoped_cleanup(self):
        for module, owner in check.DISCONNECT_OWNER.items():
            for site in ("ServerPlayConnectionEvents.DISCONNECT.register(callback)",
                         "import static net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents.DISCONNECT;",
                         "var event = net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents . DISCONNECT;"):
                errors = []
                list(check.source_edges(module, "Listener.java", site, errors))
                self.assertEqual(len(errors), 1)
                errors = []
                list(check.source_edges(module, owner + ".java", site, errors))
                self.assertFalse(errors)
            errors = []
            list(check.source_edges(module, "Listener.java", "ClientPlayConnectionEvents.DISCONNECT.register(cb);"
                                    "/* ServerPlayConnectionEvents.DISCONNECT */", errors))
            self.assertFalse(errors)
        pool = [None, "net/fabricmc/fabric/api/networking/v1/ServerPlayConnectionEvents", (7, 1),
                "DISCONNECT", "Levent;", (12, 3, 4), (9, 2, 5)]
        self.assertTrue(check.raw_disconnect(pool))
        pool[3] = "JOIN"
        self.assertFalse(check.raw_disconnect(pool))

    def test_direction_checks_provided_alias_and_maven_version(self):
        modules = {check.SRE: dict(layer=1, status="active", version="5", depends_on=[]),
                   check.CORE: dict(layer=2, status="active", depends_on=[check.SRE])}
        meta = {check.SRE: dict(id="sre", depends={"tasks": "*"}),
                check.CORE: dict(id="core", provides=["tasks"], depends={"sre": "*"})}
        errors = []
        check.check_direction(modules, meta, {check.CORE: {"sre_version": "4"}}, errors)
        self.assertEqual(len(errors), 2)
        meta[check.SRE]["depends"].clear()
        errors.clear()
        check.check_direction(modules, meta, {check.CORE: {"sre_version": "5"}}, errors)
        self.assertFalse(errors)

    def test_reverse_reference_including_qualified_use_and_reflection(self):
        for code in ("import com.habitrain.core.api.CoreApi;", "com.habitrain.core.HabiTrainCore.init();",
                     'Class.forName("com.habitrain.core.HabiTrainCore");'):
            errors = []
            list(check.source_edges(check.SRE, "S.java", code, errors))
            self.assertTrue(errors, code)
        errors = []
        edges = list(check.source_edges(check.SRE, "S.java",
                     '/* com.habitrain.core.X */ loaded("habitrain_core"); // "vanilla_override"', errors))
        self.assertEqual(edges, ["id habitrain_core S.java"])
        self.assertFalse(errors)

    def test_direct_mutations_exclude_comments_and_reads(self):
        code = ('world.getRoles().remove(id); TMMRoles.COMPONENT_KEYS.clear(); '
                'world.getRoles().get(id); // world.getRoles().put(id, role);')
        edges = list(check.source_edges(check.CORE, "C.java", code, []))
        self.assertEqual(edges, ["write C.java getRoles().remove", "write C.java TMMRoles.COMPONENT_KEYS.clear"])

    def test_relation_fields_and_cache_writes_cannot_return_through_aliases(self):
        code = ('target.relatedRoles.removeIf(r -> true); a.roleView().computeIfAbsent(id, x); '
                'base.relatedRoles().size(); RoleRelations.capture(a).occupiedBy();')
        edges = list(check.source_edges(check.CORE, "C.java", code, []))
        self.assertEqual(edges, ["write C.java relatedRoles.removeIf", "write C.java roleView().computeIfAbsent"])
        pool = [None, "io/wifi/starrailexpress/api/SRERole", (7, 1), "opposingRoles",
                "Ljava/util/HashSet;", (12, 3, 4), (9, 2, 5)]
        self.assertEqual(list(check.direct_relation_fields(pool)), [pool[1] + ".opposingRoles"])
        pool[1] = "com/habitrain/core/role/extension/RoleBaseline"
        self.assertEqual(list(check.direct_relation_fields(pool)), [])

    def test_role_pair_uses_entire_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for kind, ns in (("data", "n"), ("assets", "m"), ("resourcepacks/other/assets", "n")):
                path = root / kind / ns / "sre_roles/sub/r.json"
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps({"faction": "sre:good"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "n:sub/r"):
                check.role_inventory(root)
            (root / "assets/m").rename(root / "assets/n")
            self.assertEqual(set(check.role_inventory(root)), {"n:sub/r"})

    def test_api_class_name_uses_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "src/api/java/v2/Example.java"
            path.parent.mkdir(parents=True)
            path.write_text("/* package Old; */ package example.v3; class Example {}", encoding="utf-8")
            self.assertEqual(check.api_types(Path(tmp)), {"example/v3/Example"})

    def test_nested_type_not_exported_by_its_outer_class(self):
        role = "io/wifi/starrailexpress/api/SRERole"
        caller = "com/habitrain/core/api/RolePatch$Map"
        exports = {"core": {caller}, "api": set(), "role-api": {role}}
        edges = set(check.edges_for_class(check.CORE, caller, [role, role+"$Kind", "java/lang/String"], exports, []))
        self.assertEqual(edges, {
            ("api", "role-api", "com.habitrain.core.api.RolePatch", role.replace("/", ".")),
            ("api", "impl", "com.habitrain.core.api.RolePatch", role.replace("/", ".") + "$Kind"),
        })
        errors = []
        list(check.edges_for_class(check.SRE, role, [caller], exports, errors))
        self.assertTrue(errors)

    def test_map_probe_requires_real_output_and_only_the_supplied_headers(self):
        with tempfile.TemporaryDirectory() as tmp, patch("check_l1_l2.subprocess.run") as javac:
            jars = [Path(tmp) / name for name in ("sre-api.jar", "sre-role-api.jar", "core-api.jar")]
            for jar in jars:
                jar.touch()
            source = Path(tmp) / "MinimalRoleMapProbe.java"
            javac.return_value.returncode = 0
            javac.return_value.stderr = ""
            with self.assertRaisesRegex(ValueError, "map probe failed"):
                check.compile_map_probe(jars, source)
            args = javac.call_args.args[0]
            self.assertEqual(args[args.index("-classpath") + 1], os.pathsep.join(map(str, jars)))
            self.assertNotIn(str(source.parent), args)
            self.assertIn("-proc:none", args)
            javac.return_value.returncode = 1
            javac.return_value.stderr = "cannot access SpecialMapRoleMap"
            with self.assertRaisesRegex(ValueError, "SpecialMapRoleMap"):
                check.compile_map_probe(jars, source)

    def test_no_waiver_for_the_public_map_type(self):
        baseline = check.read_json(check.BASELINE)
        self.assertEqual(baseline["api/impl"], {})
        self.assertNotIn("io.wifi.starrailexpress.api.SRERole$SpecialMapRoleMap", baseline["main/impl"])

    def test_method_descriptors_and_public_access(self):
        owner = "io/wifi/starrailexpress/client/RoleClientAssets"
        pool = [None, owner, (7, 1), "context", "(Ljava/lang/Object;)V", (12, 3, 4), (10, 2, 5)]
        self.assertEqual(list(check.host_calls(pool)), [(owner, "context(Ljava/lang/Object;)V")])
        with patch("check_l1_l2.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = (
                " public static synchronized void context(java.lang.String);\n    descriptor: (Ljava/lang/String;)V\n"
                " public void context(java.lang.Object);\n    descriptor: (Ljava/lang/Object;)V\n")
            self.assertEqual(check.host_methods("s.jar", owner), {"context(Ljava/lang/String;)V"})

    def test_baseline_does_not_trade_callers_or_hide_strict_failures(self):
        baseline = {"source": {"write": 2}, "api/impl": {"T": ["A"]}, "main/impl": {"T": ["B"]}}
        errors = []
        check.compare({"source": {"write": 1}, "api/impl": {"T": ["A"]}}, baseline, errors, False)
        self.assertFalse(errors)
        check.compare({"source": {"write": 3}, "api/impl": {"T": ["A"]}, "main/impl": {"T": ["C"]}},
                      baseline, errors, True)
        self.assertEqual(len(errors), 3)
        self.assertIn("api/impl: A -> T", errors)
        self.assertIn("main/impl: C -> T", errors)


if __name__ == "__main__":
    unittest.main()
