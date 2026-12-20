import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

if __package__:
    from . import views, view_report
else:
    import views
    import view_report


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.plan = dict(jobs=[[*job, "none"] for job in views.schedule([20, 40], 3)],
                         smoke=False, ticks=6000, warmup=600, hosts=views.HOSTS,
                         vmFlags=[*views.run.VM_DEFAULTS, *views.SERVER_FLAGS],
                         profile=views.run.GAME_PROFILE, bothReleasesPinned=True,
                         approvedBudget=False, investigationThresholdPct=5)

    def test_historical_aligned_and_long_warmup_batches_are_distinct(self):
        self.assertEqual(view_report.schedule(self.plan), 3)
        aligned = dict(self.plan, worldPhase=1, diagnosticOnly=False)
        self.assertEqual(view_report.schedule(aligned), 3)
        extended = dict(aligned, warmup=3600, diagnosticOnly=True)
        self.assertEqual(view_report.schedule(extended), 3)
        traced = dict(aligned, diagnosticOnly=True, traceComponents=True,
                      vmFlags=[*self.plan["vmFlags"], "-Dperf.diagnostics=true"])
        self.assertEqual(view_report.schedule(traced), 3)
        for bad in (dict(aligned, warmup=3600), dict(aligned, worldPhase=0), dict(extended, warmup=600),
                    dict(traced, diagnosticOnly=False), dict(traced, warmup=3600),
                    dict(traced, vmFlags=self.plan["vmFlags"]),
                    dict(self.plan, approvedBudget=True), dict(self.plan, jobs=self.plan["jobs"][::-1]),
                    dict(self.plan, vmFlags=[]), dict(self.plan, bothReleasesPinned=False)):
            with self.assertRaises(ValueError):
                view_report.schedule(bad)

    def test_repeat_pairs_have_separate_order_and_scatter(self):
        jobs = list(views.control_schedule())
        self.assertEqual(len(jobs), 48)
        self.assertEqual(len(set(jobs)), 48)
        plan = dict(self.plan, jobs=[[*job, "none"] for job in jobs], worldPhase=1,
                    diagnosticOnly=True, repeatControls=True)
        self.assertEqual(view_report.schedule(plan), 8)
        for bad in (dict(plan, diagnosticOnly=False), dict(plan, jobs=plan["jobs"][2:]),
                    dict(plan, warmup=3600), dict(plan, traceComponents=True), dict(plan, jobs=plan["jobs"][::-1])):
            with self.assertRaises(ValueError):
                view_report.schedule(bad)
        rows = []
        for p, n, version in jobs:
            value = 100
            if n <= 8 and version == "new":
                value = 110 if n % 2 else 96
            if n in (10, 12):
                value = 102 if version == "old" else 92
            rows.append(dict(players=p, pair=n, version=version, phase={"world": 1}, world="level",
                             rosterSha256=str(p), loadedIdsSha256="ids", **dict.fromkeys(views.METRICS, value)))
        result = views.compare_controls(rows)["20"]["p95Ms"]
        self.assertEqual(result["oldFirstMedianPct"], 10)
        self.assertEqual(result["newFirstMedianPct"], -4)
        self.assertEqual(result["medianPct"], 3)
        self.assertEqual(result["sameVersionMedianAbsPct"], 5)
        self.assertEqual(result["sameVersionPct"], {"old": [2, 2], "new": [-8, -8]})
        with self.assertRaises(ValueError):
            views.compare_controls(rows[2:] + rows[:2])
        next(r for r in rows if r["pair"] == 9)["phase"] = {"world": 2}
        with self.assertRaises(ValueError):
            views.compare_controls(rows)

    def test_periodic_save_and_component_trace_require_per_tick_agreement(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "clocks.csv").write_text("world,server\n5999,5999\n6001,6001\n")
            (folder / "ticks.csv").write_text("mspt_ns,cca_packets,cca_bytes,view_packets,view_bytes\n"
                                              "50,1,10,1,10\n100,1,50,0,0\n")
            saves = folder / "saves.csv"
            packets = folder / "components.csv"
            normal = "tick,key,bytes,ticket\n0,starrailexpress:roles,10,0\n1,starrailexpress:shop,50,1\n"
            periodic = "server,wall_ns,cpu_ns\n6000,95,20\n"
            saves.write_text(periodic)
            packets.write_text(normal)
            result = view_report.trace_summary(folder)
            self.assertEqual(result["save"]["sample"], 1)
            self.assertEqual(result["shop"], [[1, 50, 1, 1]])
            for invalid in (normal.replace("shop,50", "shop,51"), normal.replace("10,0", "10,1"),
                            normal.replace("1,star", "0,star"), normal.replace("roles", "shop")):
                packets.write_text(invalid)
                with self.assertRaises(ValueError):
                    view_report.trace_summary(folder)
            packets.write_text(normal)
            for invalid in ("", periodic.replace("95", "101"), periodic.replace("6000", "5999")):
                saves.write_text(invalid)
                with self.assertRaises(ValueError):
                    view_report.trace_summary(folder)

    def test_rechecking_rejects_false_launch_and_stale_metrics(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            raw = folder / "20-1-new-none"
            raw.mkdir()
            cp = folder / "new/server.args"
            cp.parent.mkdir()
            cp.write_text("args")
            launch = dict(flags=[*self.plan["vmFlags"], "-Dperf.players=20", "-Dperf.warmup=600",
                                 "-Dperf.ticks=6000", "-Dperf.fault=none"],
                          gameArgs=["nogui"], classpathSha256=views.run.digest(cp))
            (raw / "launch.json").write_text(json.dumps(launch))
            args = folder, {"new": {"mods": []}}, self.plan, 20, 1, "new"
            (raw / "summary.json").write_text("{}")
            with mock.patch.object(views, "analyze", return_value={"hits": 1200}):
                with self.assertRaisesRegex(ValueError, "Summary does not match"):
                    view_report.window(*args)
                cp.write_text("new args")
                with self.assertRaisesRegex(ValueError, "Changed launch"):
                    view_report.window(*args)


if __name__ == "__main__":
    unittest.main()
