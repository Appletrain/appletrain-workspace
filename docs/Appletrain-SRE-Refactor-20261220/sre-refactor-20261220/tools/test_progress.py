"""Check progress reporting and the T33 handoff format without creating acceptance evidence."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

import plan
import progress
from review_windows import sample_stats


class PerformanceProgress(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.inputs = json.loads((plan.BASE / "evidence/budget-fr07-inputs.json").read_bytes())
        self.batch = self.root / "h03-06"
        self.batch.mkdir()
        self.meta = {
            "warmup": 600, "ticks": 6000, "jobs": self.inputs["plans"]["06"],
            "isolationBudget": self.inputs["budget"], "script": self.inputs["benchmark"],
            "releasePins": {key: {"sha256": sha} for key, sha in zip(("old", "new"), self.inputs["pins"])},
            "driver": {Path(key).name: value for key, value in self.inputs["drivers"].items()
                       if Path(key).name not in ("view_report.py", "view_budget.py")},
        }
        self.write_plan(self.meta)

    def write_plan(self, meta):
        (self.batch / "plan.json").write_text(json.dumps(meta), encoding="utf-8")

    def summary(self, index, **overrides):
        size, pair, version, fault = self.meta["jobs"][index]
        folder = self.batch / f"{size}-{pair}-{version}-{fault}"
        folder.mkdir(exist_ok=True)
        row = dict(players=size, pair=pair, version=version, samples=6000, checks=12000, leaks=0)
        path = folder / "summary.json"
        path.write_text(json.dumps({**row, **overrides}), encoding="utf-8")
        return path

    def test_count_only_contiguous_completed_windows(self):
        self.summary(1)
        self.assertIn("0/80", progress.performance(self.root, self.inputs))
        self.summary(0, leaks=1)
        self.summary(2).write_text("{", encoding="utf-8")
        self.assertIn("2/80 个窗口，12,000 tick，24,000 次权限检查，越权 1 次",
                      progress.performance(self.root, self.inputs))

    def test_refuse_unregistered_plan(self):
        for name, value in (("warmup", 1), ("ticks", 1), ("jobs", self.meta["jobs"][::-1]),
                            ("driver", {}), ("isolationBudget", {}), ("script", "changed"),
                            ("releasePins", {"old": {"sha256": "old"}, "new": {"sha256": "new"}})):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.write_plan({**self.meta, name: value})
                progress.performance(self.root, self.inputs)

    def test_refuse_window_mismatch_or_invalid_count(self):
        for name, value in (("version", "other"), ("samples", 5999), ("pair", True), ("checks", -1),
                            ("leaks", 12001), ("leaks", False)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.summary(0, **{name: value})
                progress.performance(self.root, self.inputs)

    def test_timing_diagnostics_use_nearest_rank_and_stable_order(self):
        rows = [{"tick": i, "mspt_ns": i + 1, "view_packets": i % 2} for i in range(6000)]
        counts, timings = sample_stats(rows)
        self.assertEqual({"p95Ms": 5700, "p99Ms": 5940}, timings)
        self.assertEqual((0, 30, 150), (counts["slow60FirstHalf"], counts["slow60WithView"],
                                      counts["slow300WithView"]))
        for row in rows:
            row["mspt_ns"] = 1
        counts, _ = sample_stats(rows)
        self.assertEqual(300, counts["slow300FirstHalf"])
        with self.assertRaises(ValueError):
            sample_stats(rows[::-1])
        with self.assertRaises(ValueError):
            sample_stats(rows[:-1])


class SessionTemplate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(plan.BASE.parents[2] / "scripts"))
        try:
            import review_release
        finally:
            sys.path.pop(0)
        cls.review = review_release

    def proof(self, name, label):
        self.review.text(name, label)

    def test_template_starts_blank_and_matches_required_session_fields(self):
        blank = json.loads((plan.BASE / "templates/T33.json").read_bytes())
        with self.assertRaises(ValueError):
            self.review.sessions(self, blank)
        fixture = copy.deepcopy(blank)
        for name, group in fixture["profiles"].items():
            self.assertEqual([None, None], group["humans"])
            self.assertEqual([1, 2], [row["number"] for row in group["rounds"]])
            group.update(humans=["test-a", "test-b"], restart=name, restartEvidence=name)
            for row in group["rounds"]:
                for key in row.keys() - {"number"}:
                    self.assertIsNone(row[key])
                    row[key] = True
                row.update(match=f"{name}-{row['number']}", settlements=1, evidence="fixture")
        self.review.sessions(self, fixture)
        for name, group in fixture["profiles"].items():
            for index, row in enumerate(group["rounds"]):
                for key in row:
                    with self.subTest(profile=name, index=index, key=key), self.assertRaises(ValueError):
                        incomplete = copy.deepcopy(fixture)
                        del incomplete["profiles"][name]["rounds"][index][key]
                        self.review.sessions(self, incomplete)


if __name__ == "__main__":
    unittest.main()
