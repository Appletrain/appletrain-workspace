import csv
from pathlib import Path
import tempfile
import unittest
from unittest import mock

if __package__:
    from . import (cpu_split, horizon, horizon_report, income_probe, income_report, pilot_report, probe_report,
                   split_pilot, steady, steady_budget, views)
else:
    import cpu_split
    import horizon
    import horizon_report
    import income_probe
    import income_report
    import pilot_report
    import probe_report
    import split_pilot
    import steady
    import steady_budget
    import views


class StabilityTest(unittest.TestCase):
    def test_timeout_is_the_only_source_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fixture"
            self.assertNotEqual(steady.fixture(root), views.tree_hash(steady.SOURCE))
            source = root / "java/RoleViewBenchmark.java"
            source.write_bytes(source.read_bytes().replace(b"timeoutTicks = 23000", b"timeoutTicks = 12000"))
            self.assertEqual(views.tree_hash(root), views.tree_hash(steady.SOURCE))
        self.assertEqual(steady.WARMUP - 600, 2 * steady.TICKS)
        self.assertLess(steady.WARMUP + steady.TICKS, steady.TIMEOUT)
        self.assertLess(steady.TIMEOUT, 24000)

    def test_missing_probe_counters_are_fatal(self):
        spans = [dict(tick=i, cpu_ns=10, wall_ns=12) for i in range(18000)]
        counts = [dict(tick=i * 100, time_ns=i * 10000000, uptime_ms=i * 10, jit_ms=i, process_ns=i * 1000)
                  for i in range(181)]
        probe_report.check_counters(spans, counts)
        for changed in (counts[:-1], counts + counts[:1], counts[:5] + [dict(counts[5], jit_ms=0)] + counts[6:]):
            with self.assertRaises(ValueError):
                probe_report.check_counters(spans, changed)
        spans[-1]["tick"] = 2
        with self.assertRaises(ValueError):
            probe_report.check_counters(spans, counts)

    def test_payment_shift_reports_collisions_separately(self):
        self.assertEqual(income_report.event_group(15300, 340), "both")
        self.assertEqual(income_report.event_group(18000, 340), "save")
        self.assertEqual(income_report.event_group(14700, 340), "scanOnly")
        self.assertEqual(income_report.event_group(14960, 340), "incomeOnly")
        self.assertEqual(income_report.event_group(14980, 340), "regular")
        jobs = list(income_probe.jobs())
        self.assertEqual(len(set(jobs)), 8)
        first = 12661
        times = [dict(mspt_ns=500, server_bytes=10, view_packets=0) for _ in range(6000)]
        rows = [dict(server=i, world=i, period=340, delta=25 if i % 340 == 0 else 0,
                     wall_ns=200, cpu_ns=190, allocated=12) for i in range(first, first + 6000) if i % 20 == 0]
        result = income_report.group(rows, times, first, 20, 340)
        self.assertEqual(result["both"]["count"], 1)
        self.assertEqual(result["scanOnly"]["count"], 18)
        self.assertEqual(result["incomeOnly"]["count"], 16)
        rows[0]["delta"] = 5
        with self.assertRaises(ValueError):
            income_report.group(rows, times, first, 20, 340)

    def test_instrumented_class_cannot_be_used_as_budget_fixture(self):
        original = dict(runtime=[], fixture=dict(connectionSource="p",
                                                 classes={"RoleViewBenchmark.class": "q", "Inner.class": "r"}),
                        **dict.fromkeys(("l1Classes", "l1Dev", "dev", "mods", "versions", "vendor", "dist"), "fixed"))
        updated = dict(original, fixture=dict(connectionSource="p",
                                              classes={"RoleViewBenchmark.class": "s", "Inner.class": "r"}))
        pilot_report.original_inputs(updated, original)
        with self.assertRaises(ValueError):
            pilot_report.original_inputs(original, original)
        updated["fixture"]["classes"]["WindowProbe.class"] = "diagnostic"
        with self.assertRaises(ValueError):
            pilot_report.original_inputs(updated, original)

    def test_fixed_cpu_evidence_and_elapsed_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            layout = {"available": list(range(8)), "workers": list(range(6)), "serverCpu": 6}
            views.write(root / "affinity.json", dict(layout=layout, beforeActive=True, afterMeasurement=True,
                                                     observedNs=9, migrations=0, sharedBefore=0, sharedAfter=0))
            with (root / "ticks.csv").open("w", newline="") as stream:
                csv.writer(stream).writerows([["elapsed_ns"], [6], [4]])
            with self.assertRaises(ValueError):
                pilot_report.verify_split(root, layout)
            self.assertEqual(split_pilot.vm_options(layout, "default"), ["-XX:ActiveProcessorCount=8"])
            with self.assertRaises(ValueError):
                split_pilot.vm_options(layout, "none")

    def test_cpu_mask_restored_on_failed_test(self):
        layout = {"available": list(range(8)), "workers": list(range(6)), "serverCpu": 6}
        with (tempfile.TemporaryDirectory() as tmp, mock.patch.object(cpu_split, "masks", return_value=layout),
              mock.patch.object(cpu_split, "bind"), mock.patch.object(cpu_split.os, "sched_setaffinity", create=True) as set_cpu):
            with self.assertRaisesRegex(RuntimeError, "failed JVM"):
                with cpu_split.isolated(Path(tmp) / "window", layout):
                    raise RuntimeError("failed JVM")
            self.assertEqual(set_cpu.call_args_list, [mock.call(0, layout[k]) for k in ("workers", "available")])

    def test_registration_reuses_thresholds_and_both_original_schedules(self):
        host = dict(cpuCount=8, system="Linux", java=["test"], arch="x86_64", osRelease="local")
        previous = {"plan.json": dict(host, isolationBudget=views.ISOLATION_BUDGET), "classes": {}, "workload": {}}
        layout = dict(available=list(range(8)), workers=list(range(6)), serverCpu=6)
        registered = dict(plans={"06": [[*j, "none"] for j in views.control_schedule()],
                                 "07": [[*j, "none"] for j in views.schedule([20, 40], 8)]},
                          combination="test", scope="20-isolated", budget=views.ISOLATION_BUDGET, pins=["old", "new"],
                          benchmark="test")
        lock = steady_budget.registration(registered, previous, host, layout, "default")
        self.assertEqual([len(lock["jobs"][key]) for key in ("control", "trial")], [48, 32])
        plans = [steady_budget.batch_plan(lock, previous, k, "digest") for k in ("control", "trial")]
        self.assertEqual([p["diagnosticOnly"] for p in plans], [True, False])
        for plan in plans:
            self.assertEqual(plan["isolationBudget"], views.ISOLATION_BUDGET)
            self.assertEqual(plan["ticks"], 6000)
            self.assertNotIn("-Dperf.diagnostics=true", plan["vmFlags"])
        with self.assertRaises(ValueError):
            steady_budget.registration(registered, previous, dict(host, cpuCount=6), layout, "default")
        with self.assertRaises(ValueError):
            steady_budget.registration(registered, previous, host, dict(layout, serverCpu=2), "default")

    def test_enrollment_rejects_changed_bytes_even_when_json_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lock.json"
            views.write(path, views.ISOLATION_BUDGET)
            digest = views.run.digest(path)
            self.assertEqual(steady_budget.read_locked(path, digest), views.ISOLATION_BUDGET)
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                steady_budget.read_locked(path, digest)

    def test_same_phase_short_warmup_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / "clocks.csv"
            for start in (661, 12660, 18001):
                path.write_text(f"world,server\n{start},{start}\n{start + 6000},{start + 6000}\n", encoding="ascii")
                with self.assertRaises(ValueError):
                    steady_budget.check_clocks(folder, 12600)
            path.write_text("world,server\n12661,12661\n18661,18661\n", encoding="ascii")
            self.assertEqual(steady_budget.check_clocks(folder, 12600), 12661)

    def test_horizon_is_only_same_build_repeats_with_integer_ranks(self):
        jobs = horizon.jobs()
        self.assertEqual(len(jobs), 16)
        self.assertEqual({tuple(j[:3]) for j in jobs},
                         {(p, n, v) for p in (20, 40) for n in range(9, 13) for v in ("old", "new")})
        q = horizon_report.quantiles(list(range(1, 60001)))
        self.assertEqual(q, {"p50Ns": 30000, "p95Ns": 57000, "p99Ns": 59400})
        with self.assertRaises(ValueError):
            horizon_report.quantiles(list(range(1, 6000)))
        windows = [dict(players=p, pair=n, version=v,
                        prefixes={size: dict.fromkeys(q, 105 if n % 2 == 0 else 100) for size in ("1", "2", "5", "10")})
                   for p, n, v, _ in jobs]
        noise = horizon_report.comparison(windows)
        self.assertEqual(noise["40"]["10"]["p99Ns"]["medianAbsPct"], 5)
        with self.assertRaises(ValueError):
            horizon_report.comparison(windows[1:] + windows[1:2])

    def test_guest_cpu_sharing_requires_consistent_counts_and_separate_compilers(self):
        layout = dict(available=list(range(8)), workers=list(range(6)), serverCpu=6)
        record = dict(layout=layout, beforeActive=True, afterMeasurement=True, observedNs=1000, migrations=0,
                      sharedBefore=1, sharedAfter=0, groupsBefore={"ForkJoinPool": 1}, groupsAfter={})
        for overrides in ({"sharedBefore": 100}, {"groupsBefore": {"G1": 1}}, {"groupsBefore": {"C2 Compiler": 1}}):
            with self.subTest(overrides=overrides), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                views.write(root / "affinity.json", dict(record, **overrides))
                (root / "ticks.csv").write_text("elapsed_ns\n100\n", encoding="ascii")
                with self.assertRaises(ValueError):
                    steady_budget.check_threads(root, layout)

    def test_progress_does_not_skip_a_missing_affinity_file(self):
        jobs = {"control": [[*j, "none"] for j in views.control_schedule()],
                "trial": [[*j, "none"] for j in views.schedule([20, 40], 8)]}
        lock = dict(jobs=jobs, source="test", budget=views.ISOLATION_BUDGET, layout={}, vmFlags=[], warmup=12600, ticks=6000)
        plan = dict(jobs=jobs["control"], registrationSha256="digest", script="test", isolationBudget=lock["budget"],
                    layout={}, vmFlags=[], warmup=12600, ticks=6000, diagnosticOnly=True)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = root / "control"
            batch.mkdir()
            views.write(batch / "plan.json", plan)
            for index, (p, n, v, fault) in enumerate(jobs["control"][:3]):
                directory = batch / f"{p}-{n}-{v}-{fault}"
                directory.mkdir()
                views.write(directory / "summary.json", dict(players=p, pair=n, version=v, samples=6000,
                                                             checks=12000, leaks=0))
                if index != 1:
                    views.write(directory / "affinity.json", {})
            self.assertEqual(steady_budget.status(root, lock, "digest")["windows"], 1)
            with self.assertRaises(ValueError):
                steady_budget.status(root, lock, "unexpected")


if __name__ == "__main__":
    unittest.main()
