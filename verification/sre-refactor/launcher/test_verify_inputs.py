from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from client import digest
from verify_inputs import compare, fingerprint, load, verify_discovery, verify_recovery


class VerifyInputs(unittest.TestCase):
    def test_bind_identical_file_sets_to_labels_and_real_discovery(self):
        runs = {}
        for profile in ("CLASSIC", "PRODUCTION_V5"):
            for variant, found, ordered in (("both_ab", "probe_a,probe_b", "probe_a,probe_b"),
                                            ("both_ba", "probe_b,probe_a", "probe_a,probe_b"),
                                            ("both_late", "probe_b,probe_z", "probe_b,probe_z")):
                item = {"test": "challengeserver.challenge", "variant": variant}
                for side in ("server", "pair_one", "pair_two"):
                    rows = [["server", found], ["common", ordered]] if side == "server" else [["client", found]]
                    item[side] = {"inputs": {"preset": profile}, "challenge": {"order": rows}}
                runs[profile + variant] = item
        labels = list(runs)
        verify_discovery({"runs": runs}, labels)
        for index in (1, 3):
            bad = labels.copy()
            bad[index], bad[0] = bad[0], bad[index]
            with self.assertRaises(ValueError):
                verify_discovery({"runs": runs}, bad)
        for side in ("server", "pair_one", "pair_two"):
            bad = deepcopy(runs)
            bad[labels[1]][side]["challenge"]["order"][-1][1] = "probe_b,probe_z"
            with self.assertRaises(ValueError):
                verify_discovery({"runs": bad}, labels)

    def setUp(self):
        groups = {}
        info = {"fixture": "a" * 64, "preset": "CLASSIC", "java": "JDK 21"}
        for kind in ("config", "mods", "libraries"):
            values = {kind: "b" * 64}
            info[kind] = fingerprint(values)
            groups[info[kind]] = values
        self.plan = {"solo": {"single": fingerprint(info)},
                     "pair": {side: fingerprint(info) for side in ("server", "pair_one", "pair_two")}}
        self.report = {"inputs": groups, "runs": {
            "solo": {"inputs": info}, "pair": {s: {"inputs": deepcopy(info)} for s in self.plan["pair"]}}}

    def test_all_sides_and_groups(self):
        self.assertEqual(compare(self.report, self.plan), 4)
        for change in (lambda d: d["runs"].pop("solo"),
                       lambda d: d["runs"]["pair"].pop("pair_two"),
                       lambda d: d["runs"]["pair"]["server"]["inputs"].update(preset="PRODUCTION_V5"),
                       lambda d: next(iter(d["inputs"].values())).clear(),
                       lambda d: d["inputs"].update(extra={})):
            duplicate = deepcopy(self.report)
            change(duplicate)
            with self.assertRaises(ValueError):
                compare(duplicate, self.plan)

    def test_external_digest_and_unique_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.json"
            path.write_bytes(b'{"a":1}')
            expected = digest(path)
            self.assertEqual(load(path, expected), {"a": 1})
            path.write_bytes(b'{"a":0,"a":1}')
            with self.assertRaisesRegex(ValueError, "digest"):
                load(path, expected)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load(path, digest(path))

    def test_recovery_is_bound_to_the_correct_run_and_predecessor(self):
        labels = ("new", "old", "new-tax", "old-tax")
        backup = "c" * 64
        runs = {label: deepcopy(self.report["runs"]["pair"]) for label in labels}
        report = {"inputs": self.report["inputs"], "runs": runs}
        plan = {label: self.plan["pair"] for label in labels}
        with tempfile.TemporaryDirectory() as directory:
            pairs = Path(directory)
            for label in labels:
                if label.endswith("-tax"):
                    runs[label].update(variant="tax_control", taxControl=dict(taxed=2, standard=2, credited=174))
                    continue
                restored = label == "old"
                count = 6 if restored else 4
                ticks = dict(previous=10, start=11 if restored else 1, first=12 if restored else 2, second=13,
                             earlierFirstAnchor=not restored, legacyWaitEnabled=restored)
                runs[label].update(variant="none", purchases=dict(roleChanges=2, purchases=2, items=2, spent=100),
                                   recovery=dict(backupSha256=backup, restored=restored, prior=count - 2, added=2,
                                                 matches=count, credits=count * 2, credited=count * 100, pending=0,
                                                 mail=0, playbackTicks=ticks))
                (pairs / label).mkdir()
                for filename in ("recovery.json", "reconciled.json"):
                    marker = dict(backupSha256=backup, failed="new" if restored else None)
                    (pairs / label / filename).write_text(json.dumps(marker))
            verify_recovery(report, labels, backup, pairs)
            for change in (lambda d: d.update(new=d["new-tax"]),
                           lambda d: d["new"]["purchases"].update(spent=99),
                           lambda d: d["old"]["recovery"].update(credited=601),
                           lambda d: d["new"]["recovery"]["playbackTicks"].update(first=10),
                           lambda d: d["old"]["recovery"]["playbackTicks"].update(start=10),
                           lambda d: d["old-tax"]["taxControl"].update(credited=200)):
                bad = deepcopy(report)
                change(bad["runs"])
                self.assertEqual(compare(bad, plan), 12)
                with self.assertRaises(ValueError):
                    verify_recovery(bad, labels, backup, pairs)
            for filename in ("recovery.json", "reconciled.json"):
                path = pairs / "old" / filename
                original = path.read_text()
                path.write_text(original.replace('"new"', '"other"'))
                with self.assertRaisesRegex(ValueError, "predecessor"):
                    verify_recovery(report, labels, backup, pairs)
                path.write_text(original)
