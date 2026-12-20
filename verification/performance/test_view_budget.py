import copy
from pathlib import Path
import tempfile
import unittest
from unittest import mock

if __package__:
    from . import views, view_report, view_budget
else:
    import views
    import view_report
    import view_budget


class BudgetTest(unittest.TestCase):
    def test_raw_inputs_at_rounding_boundaries(self):
        self.assertEqual(view_budget.change(600000, 630000), 5)
        self.assertGreater(view_budget.change(720000000, 756000008), 5)
        with tempfile.TemporaryDirectory() as scratch:
            file = Path(scratch) / "ticks.csv"
            file.write_text("mspt_ns,server_bytes,jvm_bytes,view_packets,view_bytes\n"
                            + "600000,120000,121000,1,50\n" * 5700
                            + "630000,120000,121000,1,50\n" * 240
                            + "720000,120000,121000,1,50\n" * 60)
            actual = view_budget.exact_metrics(file, views.run.digest(file))
            self.assertEqual(actual, dict(p95Ms=600000, p99Ms=630000, serverThreadBytesPerTick=720000000,
                                          jvmBytesPerTick=726000000, view_packets=6000, view_bytes=300000))
            with self.assertRaisesRegex(ValueError, "Changed raw measurement"):
                view_budget.exact_metrics(file, "0" * 64)

    @staticmethod
    def batch(controls):
        pairs = list(views.control_schedule() if controls else views.schedule([20, 40], 8))
        windows = [dict(players=p, checks=12000, hits=1200, denied=6000, grants=300, shown=300,
                        withdrawn=300, leaks=0, phase="phase", rosterSha256=str(p), world="level",
                        loadedIdsSha256="loaded") for p, _, _ in pairs]
        comparison = {str(p): {k: dict(sameVersionMedianAbsPct=5, medianPct=5, madPct=1, rangePct=[1, 7])
                               for k in views.METRICS} for p in (20, 40)}
        return dict(pairsPerSize=8, sameVersionPairsPerSize=4 if controls else 0, diagnosticOnly=controls,
                    approvedBudget=False, isolationBudget=dict(views.ISOLATION_BUDGET), releases={"x": "hash"},
                    digests={}, comparison=comparison, windows=windows)

    def test_threshold_means_inclusive_and_noise_cannot_be_averaged_away(self):
        control, trial = self.batch(True), self.batch(False)
        result = view_budget.assess(control, trial)
        self.assertEqual(result["decision"], "pass")
        self.assertFalse(result["releaseApproved"])
        control["comparison"]["20"]["p95Ms"]["sameVersionMedianAbsPct"] = 5.000001
        trial["comparison"]["20"]["p95Ms"]["medianPct"] = -45
        self.assertEqual(view_budget.assess(control, trial)["decision"], "review")
        trial["comparison"]["20"]["p95Ms"]["medianPct"] = 6
        result = view_budget.assess(control, trial)
        self.assertEqual(result["decision"], "review")
        self.assertEqual(result["noisy"], result["aboveLimit"])
        trial["comparison"]["40"]["view_bytes"]["medianPct"] = 5.000001
        self.assertEqual(view_budget.assess(control, trial)["decision"], "fail")

    def test_changed_inputs_or_invalid_visibility_are_rejected(self):
        control, trial = self.batch(True), self.batch(False)
        for row in ({"phase": "wrong"}, {"rosterSha256": "other"}, {"world": "map"},
                    {"checks": 11999}, {"hits": 0}, {"leaks": 1}, {"withdrawn": 301}):
            other = copy.deepcopy(trial)
            other["windows"][-1].update(row)
            with self.assertRaises(ValueError):
                view_budget.assess(control, other)
        for other in (dict(trial, approvedBudget=True), dict(trial, releases={}), dict(trial, pairsPerSize=6),
                      dict(trial, windows=trial["windows"][:-1]), dict(trial, isolationBudget={})):
            with self.assertRaises(ValueError):
                view_budget.assess(control, other)
        with self.assertRaises(ValueError):
            view_budget.assess(trial, control)

    def test_pre_registration_must_bind_all_metrics_and_both_runs(self):
        plan = dict(jobs=[[*j, "none"] for j in views.schedule([20, 40], 8)], smoke=False, ticks=6000,
                    warmup=600, hosts=views.HOSTS, profile=views.run.GAME_PROFILE, bothReleasesPinned=True,
                    worldPhase=1, diagnosticOnly=False, approvedBudget=False, investigationThresholdPct=5,
                    isolationBudget=views.ISOLATION_BUDGET, vmFlags=[*views.run.VM_DEFAULTS, *views.SERVER_FLAGS])
        self.assertEqual(view_report.schedule(plan), 8)
        controls = dict(plan, jobs=[[*j, "none"] for j in views.control_schedule()], repeatControls=True,
                        diagnosticOnly=True)
        self.assertEqual(view_report.schedule(controls), 8)
        for bad in (dict(plan, isolationBudget=dict(views.ISOLATION_BUDGET, medianLimitPct=6)),
                    dict(plan, isolationBudget=dict(views.ISOLATION_BUDGET, metrics=["p95Ms"])),
                    dict(plan, jobs=[[*j, "none"] for j in views.schedule([20, 40], 3)])):
            with self.assertRaises(ValueError):
                view_report.schedule(bad)
        for field in ("cpu", "driver", "script", "releasePins"):
            with mock.patch.object(view_report, "read", side_effect=[controls, {**plan, field: "changed"}]):
                with self.assertRaisesRegex(ValueError, "Conditions changed"):
                    view_budget.shared_conditions(Path("control"), Path("trial"))
