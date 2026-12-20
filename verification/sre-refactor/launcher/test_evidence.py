"""Validate challenge evidence from disposable summaries, markers and observations."""
import json
from pathlib import Path
import tempfile
import unittest

import evidence
from client import digest
from pair import check_clean_world, summary


class ChallengeEvidence(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)

    def test_stale_role_pack_is_rejected_before_server_start(self):
        check_clean_world(self.root)
        pack = self.root / "world/datapacks/pair_catalog"
        pack.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "Stale QA"):
            check_clean_world(self.root)
        pack.rename(self.root / "completed-pair-catalog")
        check_clean_world(self.root)

    def test_recovered_board_clock_is_independent_of_new_server(self):
        def clocks(previous, start, first, second, legacy=False):
            for key, value in zip(("anchor-prior", "anchor-start", "anchor1", "anchor2"),
                                  (previous, start, first, second)):
                (self.root / key).write_text(str(value))
            return evidence.replay_clocks(self.root, legacy)

        self.assertTrue(clocks(1444, 800, 900, 1234)["earlierFirstAnchor"])
        self.assertFalse(clocks(1444, 1445, 1566, 1777, True)["earlierFirstAnchor"])
        with self.assertRaisesRegex(ValueError, "catch-up"):
            clocks(1444, 1444, 1566, 1777, True)
        for invalid in ((0, 0, 2, 2), (1, 2, 2, 3), (1, 2, 4, 3), (-1, 2, 3, 4), ("a", 0, 1, 2)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                clocks(*invalid)

    def test_recovery_measurements_include_login_and_two_settlements(self):
        path = self.root / "timing.json"
        marks = dict(zip("seeded listening joined catalog vote first second reconciled".split(), range(8)))
        path.write_text(json.dumps(marks))
        self.assertEqual(evidence.recovery_timing(self.root), marks)
        for bad in (dict(marks, first=2), dict(marks, second=True), dict(marks, vote=float("inf")),
                    dict(marks, joined=-2), dict(marks, extra=1), {k: v for k, v in marks.items() if k != "first"}):
            path.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                evidence.recovery_timing(self.root)

    def fixture(self, variant, index=0):
        root = self.root / str(index) / variant
        report = {}
        support = variant == "g"
        steps = {"f": evidence.OBSERVER, "f_return": evidence.OBSERVER, "g": evidence.SUPPORT}.get(variant, evidence.MIXED)
        endings = ["g_owner_leave", "g_reverse_target_leave"] if support else ["leave"]
        for side in ("server", "pair_one", "pair_two"):
            path = root / side
            (path / "mods").mkdir(parents=True)
            jar = path / "mods/test.jar"
            jar.write_bytes(b"fixture")
            inputs = {"mods": {jar.name: digest(jar)}, "java": 'openjdk version "21.0.12" 2026-07-21',
                      "config": {"test": "d" * 64}, "libraries": {"api": "a" * 64}, "preset": "CLASSIC",
                      "fixture": "c" * 64}
            (path / "inputs.json").write_text(json.dumps(inputs))
            (path / "passed").write_text("ok")
            lines = [f"step={step} t={i}" for i, step in enumerate(steps)]
            if variant.startswith("both_"):
                found, committed = {
                    "both_ab": ("probe_a,probe_b", "probe_a,probe_b"),
                    "both_ba": ("probe_b,probe_a", "probe_a,probe_b"),
                    "both_late": ("probe_b,probe_z", "probe_b,probe_z")
                }[variant]
                lines += ([f"order=server {found}", f"order=common {committed}"] if side == "server"
                          else [f"order=client {found}"])
            if side == "server":
                for i, step in enumerate(endings, 1):
                    lines += [f"armed={step}", f"disconnectDeath main=true number={i} victim=true step={step}"]
                if variant == "f_return":
                    lines += ["offlineTravel=true remaining=142", "earlyRejoin=true remaining=100"]
            if side == "pair_one":
                lines += ["disconnectedClean=true ticks=4"] * len(endings)
            if support and side == "server":
                lines = [f"step={step} t={i}" for i, step in enumerate(steps[:12])]
                for i, step in enumerate(endings, 1):
                    base = i * 100
                    back = "g_rejoined" if i == 1 else "g_reverse_rejoined"
                    lines += [f"step={step} t={base}", f"armed={step}",
                              f"disconnectDeath main=true number={i} victim=true step={step}",
                              f"departed={i} pre=1 elapsed=5 post={i}",
                              f"ownerOffline=true t={base + 8} deadline={base + 8}", f"step={back} t={base + 34}"]
                lines += ["step=g_clean t=235", "emptyTicks=40"]
            (path / "observed.txt").write_text("\n".join(lines))
            report[side] = summary(root, "challenge", side)
        xml = root / "server/reports/pair.xml"
        xml.parent.mkdir()
        xml.write_text('<testsuite><testcase name="challengeserver.challenge"/></testsuite>')
        report["test"] = {"name": "challengeserver.challenge", "xml": digest(xml), "variant": variant}
        (root / "summary.json").write_text(json.dumps(report))
        return root

    def test_all_variants_require_full_original_reports(self):
        for variant in ("f", "f_return", "g", "both_ab", "both_ba", "both_late"):
            with self.subTest(variant=variant):
                root = self.fixture(variant)
                result = evidence.pair(root, {})
                self.assertEqual(result["pair_one"]["challenge"]["reconnects"], 2 if variant == "g" else 1)
                doc = root / "summary.json"
                report = json.loads(doc.read_text())
                del report["server"]["observed"]
                doc.write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, "Missing or changed evidence"):
                    evidence.pair(root, {})
                (root / "server/observed.txt").unlink()
                with self.assertRaisesRegex(ValueError, "No challenge observations"):
                    evidence.pair(root, {})

    def test_both_clients_must_observe_barriers_and_world_changes(self):
        for variant, step in (("g", "g_initial"), ("both_ab", "mixed_cast"), ("f", "world_away"),
                              ("both_ba", "world_back"), ("both_late", "target_away"), ("f", "target_back")):
            root = self.fixture(variant, step)
            path = root / "pair_two/observed.txt"
            path.write_text("\n".join(line for line in path.read_text().splitlines()
                                      if not line.startswith(f"step={step} ")))
            doc = root / "summary.json"
            report = json.loads(doc.read_text())
            report["pair_two"] = summary(root, "challenge", "pair_two")
            doc.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "Missing challenge checkpoint"):
                evidence.pair(root, {})

    def test_fast_return_requires_in_order_positive_remaining_ticks(self):
        for n, text in enumerate(("remaining=0", "remaining=142", "none")):
            root = self.fixture("f_return", n)
            path = root / "server/observed.txt"
            path.write_text(path.read_text().replace("remaining=100", text))
            doc = root / "summary.json"
            report = json.loads(doc.read_text())
            report["server"] = summary(root, "challenge", "server")
            doc.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "early rejoin"):
                evidence.pair(root, {})

    def test_hud_needs_owner_and_swapped_owner_draws_with_decreasing_time(self):
        root = self.fixture("both_late")
        doc = root / "summary.json"
        report = json.loads(doc.read_text())
        def append(side, line):
            with (root / side / "observed.txt").open("a") as stream:
                stream.write("\n" + line)
            report[side] = summary(root, "challenge", side)
            doc.write_text(json.dumps(report))

        append("pair_one", "hud=marked progress=1 seconds=5->4")
        with self.assertRaisesRegex(ValueError, "misplaced HUD"):
            evidence.pair(root, {}, require_hud=True)
        append("pair_two", "hud=swap_marked progress=1 seconds=4->3")
        with self.assertRaisesRegex(ValueError, "Missing HUD frame counts"):
            evidence.pair(root, {}, require_hud=True)
        for side, owner in (("pair_one", 3), ("pair_two", 0)):
            append(side, f"readyFrames=3 role={owner} world=3 hidden=false noRender=false screen=false ticks=3")
            remaining = "first=98 last=80" if side == "pair_one" else "first=76 last=60"
            append(side, "frames=20 role=19 bound=19 visible=19 draws=18 timers=18 " + remaining + " ticks=18")
        evidence.pair(root, {}, require_hud=True)
        path = root / "pair_two/observed.txt"
        original = path.read_text()
        path.write_text(original.replace("first=76 last=60", "first=98 last=80"))
        append("pair_two", "")
        with self.assertRaisesRegex(ValueError, "HUD seconds"):
            evidence.pair(root, {}, require_hud=True)
        path.write_text(original)
        append("pair_two", "frames=0 role=0 bound=0 visible=0 draws=0 timers=0 first=0 last=0 ticks=51")
        with self.assertRaisesRegex(ValueError, "Invalid HUD frame counts"):
            evidence.pair(root, {}, require_hud=True)
        path = root / "pair_two/observed.txt"
        path.write_text(path.read_text().rsplit("\n", 1)[0])
        append("pair_two", "hud=marked progress=1 seconds=5->4")
        with self.assertRaisesRegex(ValueError, "misplaced HUD"):
            evidence.pair(root, {}, require_hud=True)
        append("pair_one", "hud=marked progress=1 seconds=4->4")
        with self.assertRaisesRegex(ValueError, "Invalid HUD countdown"):
            evidence.pair(root, {}, require_hud=True)

    def test_disconnect_timing_including_delayed_death(self):
        root = self.fixture("g")
        doc = root / "summary.json"
        report = json.loads(doc.read_text())
        actual = evidence.pair(root, {}, require_offline=True)["server"]["challenge"]["offline"]
        self.assertEqual([w["pre"] for w in actual["windows"]], [1, 1])
        path = root / "server/observed.txt"
        raw = path.read_text()
        for before, after in (("departed=1", "none=1"), ("pre=1", "pre=2"), ("elapsed=5", "elapsed=4"),
                              ("post=2", "post=1"), ("deadline=108", "deadline=109"), ("t=134", "t=180"),
                              ("t=134", "t=108"), ("emptyTicks=40", "emptyTicks=39"), ("armed=", "late="),
                              ("emptyTicks=40", "emptyTicks=40\nemptyTicks=40"),
                              ("step=g_clean t=235\nemptyTicks=40", "emptyTicks=40\nstep=g_clean t=235")):
            with self.subTest(replacement=after):
                self.assertIn(before, raw)
                path.write_text(raw.replace(before, after, 1))
                report["server"] = summary(root, "challenge", "server")
                doc.write_text(json.dumps(report))
                with self.assertRaises(ValueError):
                    evidence.pair(root, {}, require_offline=True)

    def test_changed_or_incomplete_checkpoints_cannot_be_resealed(self):
        for i, (side, before, after) in enumerate((
                ("server", "armed=g_owner_leave", "armed=g_reverse_target_leave"),
                ("server", "armed=", "ignored="),
                ("server", "main=true", "main=false"),
                ("server", "victim=true", "victim=false"),
                ("server", "number=2", "number=1"),
                ("server", "step=g_owner_leave", "step=g_reverse_target_leave"),
                ("server", "disconnectDeath ", "missingDeath "),
                ("pair_one", "disconnectedClean=true", "disconnectedClean=false"),
                ("pair_two", "step=g_clean ", "step=g_expired "),
                ("pair_two", "step=g_clean ", "disconnectedClean=true ticks=5\nstep=g_clean "))):
            with self.subTest(index=i):
                root = self.fixture("g", i)
                path = root / side / "observed.txt"
                path.write_text(path.read_text().replace(before, after, 1))
                doc = root / "summary.json"
                report = json.loads(doc.read_text())
                report[side] = summary(root, "challenge", side)
                doc.write_text(json.dumps(report))
                with self.assertRaises(ValueError):
                    evidence.pair(root, {})
