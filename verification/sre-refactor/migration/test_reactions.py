import json
from pathlib import Path
import tempfile
import unittest

if __package__:
    from . import reactions
else:
    import reactions


class ReactionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = root = Path(temp.name)
        for folder in ("reports", "config"):
            (root / folder).mkdir()
        (root / "config/starrailexpress.json").write_text(json.dumps({"balanceProfile": "CLASSIC"}))
        (root / "loopback.hosts").write_text(reactions.views.HOSTS)
        (root / "launch.json").write_text("{}")
        (root / "loaded.txt").write_text("appletrain_timegap_reactions\ntimegap\ncore\n")
        (root / "run.log").write_text("fixture")
        self.xml = root / "reports/perf.xml"
        self.checks = root / "checks.txt"
        self.positive = [k + "=true" for k in reactions.CHECKS]
        self.fixture()

    def fixture(self, outcome="", rows=None):
        self.xml.write_text('<testsuite><testcase name="timegapreactiontest.lethalwindow">'
                            + outcome + '</testcase></testsuite>')
        self.checks.write_text("\n".join(self.positive if rows is None else rows))

    def verify(self, success):
        return reactions.check(self.folder, "CLASSIC", ("core", "timegap"), success)

    def test_success_requires_all_observations_and_complete_xml(self):
        self.assertTrue(self.verify(True)["passed"])
        for rows in (self.positive[:-1], self.positive[::-1], self.positive + [self.positive[-1]],
                     ["wrong=true"] + self.positive[1:], [self.positive[0].replace("true", "false")] + self.positive[1:]):
            self.fixture(rows=rows)
            with self.assertRaises(ValueError):
                self.verify(True)
        for outcome in ("<skipped/>", "<failure/>", "<error/>"):
            self.fixture(outcome)
            with self.assertRaises(ValueError):
                self.verify(True)

    def test_incomplete_execution_never_counts_as_reproducing_a_defect(self):
        negative = [v.replace("sourceEliminated=true", "sourceEliminated=false") for v in self.positive]
        recognized = '<failure message="(0,0,0) See failed checks.txt flags"/>'
        self.fixture(recognized, negative)
        self.assertEqual(self.verify(False)["failed"], ["sourceEliminated"])
        for outcome, rows in ((recognized, self.positive), (recognized, negative[:-1]), ("", negative),
                              ("<error/>", negative), ('<failure message="Network failure"/>', negative),
                              ('<failure message="Other failure See failed checks.txt flags"/>', negative)):
            self.fixture(outcome, rows)
            with self.assertRaises(ValueError):
                self.verify(False)

    def test_alternate_preset_or_missing_module_is_rejected(self):
        with self.assertRaises(ValueError):
            reactions.check(self.folder, "PRODUCTION_V5", ("core", "timegap"), True)
        for names in ("appletrain_timegap_reactions\ncore\n", "core\ntimegap\n",
                      "appletrain_timegap_reactions\ncore\ntimegap\nprobe_b\n"):
            (self.folder / "loaded.txt").write_text(names)
            with self.assertRaises(ValueError):
                self.verify(True)

    def test_stray_xml_failure_invalidates_success(self):
        self.xml.write_text(self.xml.read_text().replace("</testsuite>", "<failure/></testsuite>"))
        with self.assertRaises(ValueError):
            self.verify(True)
