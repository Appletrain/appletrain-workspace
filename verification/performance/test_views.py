import csv
import hashlib
import io
import json
import tempfile
import unittest
import uuid
import zipfile
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

if __package__:
    from . import views
else:
    import views


def readings(players=20, ticks=80):
    rows = []
    for tick in range(ticks):
        phase = tick % 20
        packets = int(phase in (0, 5))
        rows.append(dict(tick=tick, mspt_ns=8_000_000, provider_calls=2 * (players - 1), packets=packets,
                         viewer_targets=players - 1, denied_targets=players - 1,
                         cca_packets=packets, cca_bytes=80 * packets, view_packets=packets,
                         view_bytes=80 * packets, grants=int(phase == 0), checks=2, hits=int(phase < 4),
                         denied=1, shown=int(phase == 0), withdrawn=int(phase == 5), leaks=0))
    return rows


def roster(players):
    rows = ["player,uuid,role,x,y,z\n"]
    for i in range(players):
        name = f"ViewBench{i}"
        synthetic_id = uuid.UUID(bytes=hashlib.md5(name.encode(), usedforsecurity=False).digest(), version=3)
        role = "civilian" if i % 4 else "killer"
        rows.append(f"{name},{synthetic_id},starrailexpress:{role},{1.5 + 2 * (i % 8)},-60,{1.5 + 2 * (i // 8)}\n")
    return "".join(rows)


class EvidenceTest(unittest.TestCase):
    def test_report_requires_actual_players_mods_and_game_test(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "reports").mkdir()
            report = folder / "reports/perf.xml"
            report.write_text('<testsuite><testcase name="roleviewbenchmark.activewindow"/></testsuite>')
            (folder / "config").mkdir()
            (folder / "config/starrailexpress.json").write_text('{"balanceProfile":"PRODUCTION_V5"}')
            (folder / "loopback.hosts").write_text(views.HOSTS)
            (folder / "roster.csv").write_text(roster(20))
            (folder / "loaded.txt").write_text("host\nmod\n")
            (folder / "world.txt").write_text("minecraft:overworld 0")
            (folder / "gc.csv").write_text("phase,collector,count,ms\nstart,a,3,50\nend,a,5,57\n")
            rows = [dict(row, server_bytes=100, jvm_bytes=110, elapsed_ns=10_000_000) for row in readings()]
            with (folder / "ticks.csv").open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            summary = views.analyze(folder, 20, 80, ["mod"])
            self.assertEqual((summary["p95Ms"], summary["p99Ms"], summary["collections"]), (8, 8, 2))
            with self.assertRaisesRegex(ValueError, "Missing server mods"):
                views.analyze(folder, 20, 80, ["other"])
            with self.assertRaisesRegex(ValueError, "Instinct provider"):
                views.analyze(folder, 40, 80, ["mod"])
            for original, replacement in (("killer", "civilian"), ("ViewBench4", "ViewBench400"),
                                          ("ViewBench1,", "ViewBench1,extra"), ("1.5,-60", "1.5,-59")):
                with self.subTest(original=original):
                    (folder / "roster.csv").write_text(roster(20).replace(original, replacement, 1))
                    with self.assertRaisesRegex(ValueError, "Unexpected player|Unexpected spawn"):
                        views.analyze(folder, 20, 80, ["mod"])
            (folder / "roster.csv").write_text(roster(20))
            report.write_text('<testsuite><testcase name="skinscanbenchmark.activewindow"/></testsuite>')
            with self.assertRaisesRegex(ValueError, "Unexpected GameTest"):
                views.analyze(folder, 20, 80, ["mod"])

    def test_full_cycle(self):
        total = views.coverage(readings(), 20, 80)
        self.assertEqual((total["hits"], total["withdrawn"], total["view_bytes"]), (16, 4, 640))

    def test_full_windows_require_two_distinct_observer_coverages_each_tick(self):
        for players in (20, 40):
            with self.subTest(players=players):
                rows = readings(players, 6000)
                total = views.coverage(rows, players, 6000)
                self.assertEqual([total[k] for k in ("checks", "denied", "grants", "hits", "shown", "withdrawn")],
                                 [12000, 6000, 300, 1200, 300, 300])
                for key in ("viewer_targets", "denied_targets"):
                    self.assertEqual(total[key], 6000 * (players - 1))
                    # Extra incidental provider calls cannot compensate a missing observer-target pair.
                    rows[427]["provider_calls"] = 10_000
                    rows[427][key] -= 1
                    with self.assertRaisesRegex(ValueError, "Instinct provider"):
                        views.coverage(rows, players, 6000)
                    rows[427][key] += 1
                del rows[427]["viewer_targets"]
                with self.assertRaisesRegex(ValueError, "invalid counter"):
                    views.coverage(rows, players, 6000)

    def test_formal_nearest_ranks_are_computed_per_window(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "reports").mkdir()
            (root / "reports/perf.xml").write_text(
                '<testsuite><testcase name="roleviewbenchmark.activewindow"/></testsuite>')
            (root / "ticks.csv").write_text("mspt_ns,elapsed_ns,server_bytes,jvm_bytes\n" + "".join(
                f"{i * 1000},1000000,100,110\n" for i in range(6000, 0, -1)))
            result = views.run.tick_summary(root, 6000, expected="roleviewbenchmark.activewindow")
            self.assertEqual((result["p95Ms"], result["p99Ms"], result["maxMs"]), (5.7, 5.94, 6))

    def test_zero_hits(self):
        rows = readings()
        for row in rows:
            row.update(grants=0, shown=0, hits=0, withdrawn=0)
        with self.assertRaisesRegex(ValueError, "Zero visibility hits"):
            views.coverage(rows, 20, 80)

    def test_missing_invalidation(self):
        rows = readings()
        rows[44]["hits"] = 1
        with self.assertRaisesRegex(ValueError, "stale authorization"):
            views.coverage(rows, 20, 80)

    def test_equal_total_late_retraction(self):
        rows = readings()
        rows[5]["withdrawn"] = 0
        rows[6].update(withdrawn=1, packets=1, cca_packets=1, view_packets=1, view_bytes=80, cca_bytes=80)
        with self.assertRaisesRegex(ValueError, "late withdrawal"):
            views.coverage(rows, 20, 80)

    def test_missing_counter_or_unauthorized_packet(self):
        for field, value in (("tick", 3), ("mspt_ns", 0), ("leaks", 1), ("denied", 0), ("provider_calls", 0),
                             ("view_bytes", 0), ("cca_bytes", 1), ("shown", 0), ("grants", 0)):
            with self.subTest(field=field):
                rows = readings()
                rows[0][field] = value
                with self.assertRaises(ValueError):
                    views.coverage(rows, 20, 80)
        with self.assertRaises(ValueError):
            views.coverage(readings()[:-1], 20, 80)

    def test_gc_is_window_delta(self):
        with tempfile.TemporaryDirectory() as temp:
            gc = Path(temp) / "gc.csv"
            gc.write_text("phase,collector,count,ms\nstart,a,3,50\nend,a,5,57\nstart,b,1,20\nend,b,1,20\n")
            self.assertEqual(views.gc_delta(gc), {"collections": 2, "collectionMs": 7})
            gc.write_text("phase,collector,count,ms\nstart,a,3,50\nend,a,2,57\n")
            with self.assertRaises(ValueError):
                views.gc_delta(gc)

    def test_schedule_and_paired_median(self):
        rows = []
        for players, pair, version in views.schedule([20, 40], 3):
            values = dict.fromkeys(views.METRICS, 100 if version == "old" else [108, 98, 106][pair - 1])
            rows.append(dict(players=players, pair=pair, version=version, world="flat 0",
                             loadedIdsSha256="same", rosterSha256=str(players), **values))
        self.assertEqual([r["version"] for r in rows], ["old", "new", "new", "old", "old", "new"] * 2)
        result = views.compare(rows, [20, 40], 3)["40"]["p99Ms"]
        self.assertEqual(result["medianPct"], 6)
        self.assertEqual(result["madPct"], 2)
        self.assertTrue(result["investigate"])
        self.assertTrue(result["mixedDirection"])
        with self.assertRaises(ValueError):
            views.compare(rows[::-1], [20, 40], 3)
        rows[0]["loadedIdsSha256"] = "changed"
        with self.assertRaisesRegex(ValueError, "Loaded mod"):
            views.compare(rows, [20, 40], 3)
        rows[0]["loadedIdsSha256"] = "same"
        rows[0]["rosterSha256"] = "moved"
        with self.assertRaisesRegex(ValueError, "Initial positions"):
            views.compare(rows, [20, 40], 3)
        rows[0]["rosterSha256"] = "20"
        rows[0]["world"] = "other 123"
        with self.assertRaises(ValueError):
            views.compare(rows, [20, 40], 3)

    def test_investigation_threshold_is_strict_and_uses_paired_percentages(self):
        rows = []
        for players, pair, version in views.schedule([20, 40], 3):
            baseline = (100, 1000, 10000)[pair - 1]
            updated = (90, 1050, 19000)[pair - 1]
            values = dict.fromkeys(views.METRICS, baseline if version == "old" else updated)
            rows.append(dict(players=players, pair=pair, version=version, world="flat 0",
                             loadedIdsSha256="same", rosterSha256=str(players), **values))
        result = views.compare(rows, [20, 40], 3)["20"]["p95Ms"]
        self.assertEqual(result["pairedPct"], [-10, 5, 90])
        self.assertEqual(result["medianPct"], 5)
        self.assertEqual(result["rangePct"], [-10, 90])
        self.assertEqual(result["madPct"], 15)
        self.assertTrue(result["mixedDirection"])
        self.assertFalse(result["investigate"])
        with self.assertRaisesRegex(ValueError, "Missing"):
            views.compare(rows[:-1], [20, 40], 3)
        rows[-1]["view_packets"] = 0
        with self.assertRaisesRegex(ValueError, "No comparable baseline"):
            views.compare(rows, [20, 40], 3)

    def test_clock_alignment_rejects_shifted_scans_even_when_totals_match(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            clock = folder / "clocks.csv"
            clock.write_text("world,server\n621,624\n701,704\n")
            series = folder / "ticks.csv"
            calls = [418 if n % 4 == 3 else 38 for n in range(80)]
            def sample(seq):
                series.write_text("provider_calls\n" + "\n".join(map(str, seq)))
                return views.scan_phase(folder, 20, 80)

            phase = sample(calls)
            self.assertEqual((phase["world"], phase["server"], phase["fullScans"]), (1, 4, 20))
            rows = [dict(players=p, pair=n, version=v, world="flat 0", loadedIdsSha256="a", rosterSha256="b",
                         phase=phase, **dict.fromkeys(views.METRICS, 1)) for p, n, v in views.schedule([20], 3)]
            views.compare(rows, [20], 3)
            rows[1]["phase"] = sample(calls[1:] + calls[:1])
            with self.assertRaisesRegex(ValueError, "permission workload"):
                views.compare(rows, [20], 3)
            with self.assertRaisesRegex(ValueError, "provider series"):
                sample(calls[1:])
            for text in ("621,624", "621,624\n701,703", "623,624\n703,704"):
                clock.write_text("world,server\n" + text)
                with self.subTest(text=text), self.assertRaises(ValueError):
                    sample(calls)

    def test_cli_prepares_single_and_paired_plans_without_starting_a_server(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            old = ["--old", str(root / "base")]
            new = ["--new", str(root / "candidate")]
            pins = []
            for version in ("old", "new"):
                ref = root / version
                ref.mkdir()
                for i in range(20):
                    (ref / f"{i}.jar").write_bytes(version.encode())
                pins.extend([f"--{version}-manifest", str(ref)])
            for trial, extra, num_jobs, pinned in (
                    ("single", ["--smoke"], 3, False),
                    ("double", [*new, "--smoke"], 4, False),
                    ("paired", new, 12, False),
                    ("diagnostic", [*new, "--long-warmup"], 12, False),
                    ("bound", [*new, *pins], 12, True)):
                out = root / trial
                argv = ["views.py", *old, *extra, "--out", str(out)]
                with mock.patch("sys.argv", argv), mock.patch.object(views.subprocess, "run") as java, \
                        mock.patch.object(views, "stage", side_effect=RuntimeError("stop before build")):
                    java.return_value.stderr = java.return_value.stdout = "test"
                    with self.assertRaisesRegex(RuntimeError, "stop before build"):
                        views.main()
                plan = json.loads((out / "plan.json").read_text())
                self.assertEqual(len(plan["jobs"]), num_jobs)
                self.assertEqual(plan["bothReleasesPinned"], pinned)
                self.assertFalse(plan["approvedBudget"])
                if plan["smoke"]:
                    self.assertEqual([job[-1] for job in plan["jobs"][-2:]], ["no-grants", "skip-invalidation"])
                    self.assertEqual((plan["warmup"], plan["ticks"]), (40, 80))
                else:
                    self.assertEqual(plan["jobs"], [[p, n, v, "none"] for p, n, v in views.schedule([20, 40], 3)])
                    self.assertEqual(plan["worldPhase"], 1)
                    self.assertEqual(plan["diagnosticOnly"], trial == "diagnostic")
                    self.assertEqual((plan["warmup"], plan["ticks"]), (3600 if trial == "diagnostic" else 600, 6000))

    def test_cli_rejects_incomplete_or_self_pinned_comparisons(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base = ["views.py", "--old", str(root / "base"), "--out", str(root / "out")]
            new = ["--new", str(root / "current")]
            for extra in ([], ["--new", str(root / "base")], [*new, "--players", "20"], [*new, "--pairs", "2"],
                          [*new, "--warmup", "40"], [*new, "--ticks", "80"], ["--smoke", "--long-warmup"],
                          [*new, "--old-manifest", str(root / "base/dist")],
                          ["--smoke", "--new-manifest", str(root / "manifest")]):
                with self.subTest(extra=extra), mock.patch("sys.argv", base + extra), redirect_stderr(io.StringIO()), \
                        mock.patch.object(views.subprocess, "run") as java, mock.patch.object(views, "stage") as stage:
                    with self.assertRaises(SystemExit):
                        views.main()
                    java.assert_not_called()
                    stage.assert_not_called()

    def test_workspaces_must_be_comparable_and_distinct(self):
        entry = dict(mods=["mod"], versions={"mod": "1"}, vendor="vendor", dev={"a": "dev"}, l1Classes="a",
                     fixture={"connectionSource": "ok", "classes": {"TestPlayer": "same"}}, runtime=[])
        for updated in ({}, {"dev": {"a": "changed"}}, {"mods": ["other"]}, {"vendor": "changed"},
                        {"versions": {"mod": "2"}, "l1Classes": "b"}, {"fixture": {}, "l1Classes": "b"}):
            with self.assertRaises(ValueError):
                views.validate_inputs({"old": entry, "new": {**entry, **updated}})
        views.validate_inputs({"old": entry, "new": {**entry, "l1Classes": "b"}})

    def test_third_party_contents_order_and_test_resources_are_inputs(self):
        runtime = [{"dir": "build/classes/java/main", "sha256": "old"},
                   {"dir": "build/resources/gametest", "sha256": "same"},
                   {"name": "mod-dev.jar", "sha256": "old"},
                   {"name": "vendor.jar", "sha256": "timestamp1", "contentSha256": "vendor-bytes"}]
        old = dict(mods=["mod"], versions={"mod": "1"}, vendor="same", fixture="same",
                   dev={"mod-dev.jar": "old"}, l1Classes="old", runtime=runtime)
        current = [dict(item) for item in runtime]
        current[0]["sha256"] = current[2]["sha256"] = "new"
        current[3]["sha256"] = "timestamp2"
        new = dict(old, l1Classes="new", dev={"mod-dev.jar": "new"}, runtime=current)
        views.validate_inputs({"old": old, "new": new})
        for variant in (current[::-1], current[:-1], current[:-1] + [dict(current[3], contentSha256="other")],
                        [current[0], dict(current[1], sha256="changed"), *current[2:]]):
            with self.assertRaisesRegex(ValueError, "Runtime dependencies"):
                views.validate_inputs({"old": old, "new": dict(new, runtime=variant)})

    def test_jar_comparison_ignores_only_packaging(self):
        with tempfile.TemporaryDirectory() as temp:
            jar = Path(temp) / "vendor.jar"
            def contents(year, value):
                with zipfile.ZipFile(jar, "w") as out:
                    out.writestr(zipfile.ZipInfo("test.class", (year, 1, 1, 0, 0, 0)), value)
                    out.writestr("fabric.mod.json", "{}")
                return views.run.digest(jar), views.jar_content_hash(jar)
            first = contents(2025, "test")
            second = contents(2026, "test")
            self.assertNotEqual(first[0], second[0])
            self.assertEqual(first[1], second[1])
            self.assertNotEqual(second[1], contents(2026, "other")[1])

    def test_recompiled_l1_matches_its_own_named_jar(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "build/classes/java/main"
            out.mkdir(parents=True)
            (out / "probe.class").write_bytes(b"ok")
            jar = root / "named.jar"
            with zipfile.ZipFile(jar, "w") as archive:
                archive.writestr("probe.class", b"ok")
            self.assertEqual(views.check_l1(root, jar), views.run.digest(jar))
            (out / "probe.class").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Staged L1"):
                views.check_l1(root, jar)
            (out / "probe.class").unlink()
            with self.assertRaisesRegex(ValueError, "Missing L1 classes"):
                views.check_l1(root, jar)

    def test_release_pins_bind_both_directory_and_sums_to_the_exact_twenty_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "dist").mkdir()
            ref = root / "retained"
            ref.mkdir()
            mods = []
            for i, mod_id in enumerate(["starrailexpress", "timegap"] + [f"m{n}" for n in range(18)]):
                module = "mods/star-rail-express" if not i else f"mods/{mod_id}"
                mods.append(dict(mod_id=mod_id, dir=module, version="1", layer=1 if not i else 4))
                jar = root / "dist" / f"{mod_id}.jar"
                with zipfile.ZipFile(jar, "w") as archive:
                    archive.writestr("fabric.mod.json", json.dumps({"id": mod_id, "version": "1"}))
                build = root / module / "build/libs"
                build.mkdir(parents=True)
                (build / jar.name).write_bytes(jar.read_bytes())
                (ref / jar.name).write_bytes(jar.read_bytes())
            pin = views.release_pin(ref)
            sums = root / "SHA256SUMS"
            lines = [f"{digest}  dist/{name}\n" for name, digest in sorted(pin["files"].items())]
            sums.write_bytes("".join(lines).encode("ascii"))
            self.assertEqual(pin["files"], views.release_inputs(root, mods, views.release_pin(sums)))
            self.assertEqual(pin["files"], views.release_inputs(root, mods, pin))
            for invalid in (lines[:-1], lines[:-1] + lines[:1], [lines[0].replace("dist/", "../")] + lines[1:]):
                sums.write_text("".join(invalid))
                with self.assertRaises(ValueError):
                    views.release_pin(sums)
            with self.assertRaisesRegex(ValueError, "isolated"):
                views.release_inputs(root, mods[:-1], pin)
            (ref / "timegap.jar").write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "pinned manifest"):
                views.release_inputs(root, mods, views.release_pin(ref))
            (root / "mods/timegap/build/libs/timegap.jar").write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "build output"):
                views.release_inputs(root, mods, pin)


if __name__ == "__main__":
    unittest.main()
