"""Disposable T34 regression fixtures. Only exercise local file operations, never launch a process."""
from __future__ import annotations

from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID
from zipfile import ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import evidence
import pair
import recovery
from release_plan import digest, read_json


PEOPLE = {name: str(UUID(int=i)) for i, name in enumerate(("pair_one", "pair_two"), 1)}
EXTRAS = ["probe.jar", "gametest.jar"]
SUMMARY = "habitrain_lottery.records.player_summary"


def match_id(number):
    return str(UUID(int=100 + number))


def write(file, value):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")


def event(owner, key, *values):
    text = {"translate": key, "with": [{"text": str(value)} for value in (owner, *values)]}
    entry = {"textJson": json.dumps(text), "hidden": True, "type": "CUSTOM_EVENT"}
    if key == SUMMARY:
        entry.update(type="ECON_SUMMARY", actorName=owner)
    return entry


def match(number, buyer=None):
    players = [dict(name=k, uuid=v) for k, v in PEOPLE.items()]
    events = []
    for i, actor in enumerate(PEOPLE, 1):
        amount = 50 if buyer else 10 * i
        start = 0 if buyer else 5
        spent = 50 if buyer == actor else 0
        events.append(event(actor, "habitrain_lottery.records.event.task_done", "quest"))
        events.append(event(actor, "habitrain_lottery.records.event.quest_payment", amount))
        events.append(event(actor, SUMMARY, amount + start, start, 0, 1, amount, 0, 0, int(spent > 0),
                            spent, 0, amount + start - spent))
    if buyer:
        events.append(event(buyer, "habitrain_lottery.records.event.shop_payment", 50))
    return dict(matchId=match_id(number), createdAt=number * 1000, winningTeam="civilian",
                winningTitleJson='{"text":"winner"}', playerCount=2, players=players, events=events)


def install(folder, upstream, probes, server=False):
    folder.mkdir(parents=True)
    for filename, mod in (("main.jar", "starrailexpress"), ("core.jar", "habitrain_core"),
                          ("probe.jar", "appletrain_pair_test"), ("gametest.jar", "fabric-gametest-api-v1")):
        if filename in EXTRAS and filename not in probes:
            continue
        file = folder / "mods" / filename
        file.parent.mkdir(exist_ok=True)
        with ZipFile(file, "x") as archive:
            archive.writestr(ZipInfo("fabric.mod.json"), json.dumps({"id": mod, "version": upstream}))
    write(folder / "config/test.json", {"server": server})
    write(folder / "inputs.json", dict(preset="CLASSIC", fixture="a" * 64, java='openjdk version "21" 2026-01-01',
                                       libraries={"lib": "b" * 64}, mods=recovery.files(folder / "mods"),
                                       config=recovery.files(folder / "config")))


def initial_world(run):
    world = run / "server/world"
    write(world / "level.dat", "synthetic")
    base = world / "habitrain_lottery"
    write(base / "config/crates.json", dict(pendingOpens={}, weeklyUsed={}))
    for actor in PEOPLE.values():
        account = dict(version=2, updatedAt=10, greenApples=12, pendingCrateDebits=[], pendingCardUses={},
                       dailyTaskPending=[], pendingRewardReceipts=[], recentGrants=["grant"], rewardReceipts=["tx"],
                       paidShopPurchases=["order"], dailyTaskClaims=["day"], shopPurchases={}, dailyTaskProgress={},
                       systemItems={"item": 2}, ownedSkinCounts={"example": 1}, unlocked={}, equipped={},
                       crateReceipts={}, crateOpenHistory=[], cancelledCrateOpens=[], inventoryRevision=2)
        write(base / "players" / (actor + ".json"), account)
        write(base / "backpack/players" / (actor + ".json"),
              dict(cards={"card": 1}, rewardReceipts=[], factionCardsPendingJoin=False))
        write(base / "titles/players" / (actor + ".json"), dict(rewardReceipts=[], owned=[], current="", updatedAt=10))


def play(run, start, shop=False):
    """Write the exact two-round evidence shape to this test's own temporary directory."""
    records = run / "server/world/habitrain_lottery/records"
    proof = {}
    for i, number in enumerate((start, start + 1), 1):
        data = match(number, ("pair_one", "pair_two")[i-1] if shop else None)
        if shop:
            write(run / "server" / f"purchase{i}", "doctor 1 50")
        key = data["matchId"]
        write(records / "matches" / (key + ".json"), data)
        row = {k: v for k, v in data.items() if k not in ("players", "events")}
        with (records / "index.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        write(run / "server" / f"match{i}", key)
        for side in PEOPLE:
            write(run / side / f"replay{i}", key)
    for actor in ("server", *PEOPLE):
        path = run / actor
        write(path / "declarations.txt", "state=habi_role_port:moon_duel_view:net.minecraft.class_2487")
        write(path / "providers.txt", "provider")
        for phase in ("initial", "changed", "restored"):
            write(path / phase, phase)
        write(path / "passed", "ok")
        proof[actor] = pair.summary(run, "pair", actor)
    write(run / "pair_two/rejoined", "changed")
    xml = run / "server/reports/pair.xml"
    write(xml, '<testsuite><testcase name="pairserver.play"/></testsuite>')
    proof.update(catalog=pair.catalog(run), test=dict(name="pairserver.play", xml=digest(xml), variant="standard"))
    if shop:
        proof["purchases"] = dict(roleChanges=2, purchases=2, items=2, spent=100)
    write(run / "summary.json", proof)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for field, value in (("root", self.root), ("setup", install)):
            fake = patch.object(recovery, field, value)
            fake.start()
            self.addCleanup(fake.stop)
        self.old = self.root / "pairs/old"
        self.backup = self.root / "recovery/b02"
        self.failed = self.root / "pairs/candidate"
        self.restored = self.root / "pairs/restored"
        self.side = self.old / "server"
        self.world = self.side / "world"
        self.base = self.world / "habitrain_lottery"
        self.actor = PEOPLE["pair_one"] + ".json"
        self.player = self.base / "players" / self.actor
        self.index = self.base / "records/index.jsonl"
        self.record = self.base / "records/matches" / (match_id(1) + ".json")
        for role in ("server", *PEOPLE):
            install(self.old / role, "base", EXTRAS, role == "server")
        initial_world(self.old)
        play(self.old, 1)

    @contextmanager
    def preserve(self, *roots):
        before = [recovery.files(folder) for folder in roots]
        try:
            yield
        finally:
            self.assertEqual(before, [recovery.files(folder) for folder in roots])

    @contextmanager
    def edit(self, path, value):
        old = path.read_bytes() if path.exists() else None
        try:
            if value is None:
                path.unlink()
            else:
                write(path, value)
            yield
        finally:
            if old is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(old)

    def backup_old(self):
        output = io.StringIO()
        with self.preserve(self.old), redirect_stdout(output):
            recovery.backup_pair("b02", "old", "base")
        self.sha = json.loads(output.getvalue())["backupSha256"]
        self.assertEqual(self.sha, digest(self.backup / "index.json"))

    def candidate(self, rotate=False, shop=False):
        self.backup_old()
        with self.preserve(self.old, self.backup):
            for role in ("server", *PEOPLE):
                install(self.failed / role, "new", EXTRAS, role == "server")
            keys = recovery.load_seed(self.failed, "b02", self.sha)
            self.assertEqual(keys, [match_id(1), match_id(2)])
            play(self.failed, 3, shop)
            if rotate:
                path = self.failed / self.player.relative_to(self.old)
                write(path.with_suffix(".json.bak"), read_json(path))
                write(path, dict(read_json(path), updatedAt=14))
                write(self.failed / self.index.relative_to(self.old).with_suffix(".jsonl.bak"), self.index.read_text())
            recovery.finish(self.failed, "b02", self.sha)

    def recover(self, shop=False):
        for role in ("server", *PEOPLE):
            install(self.restored / role, "base", EXTRAS, role == "server")
        keys = recovery.load_seed(self.restored, "b02", self.sha, self.failed.name)
        self.assertEqual(keys, [match_id(i) for i in range(1, 5)])
        for role in ("server", *PEOPLE):
            recovery.apply_restore(self.restored, self.restored / role, "server" if role == "server" else "client", EXTRAS)
        play(self.restored, 5, shop)

    def milestones(self, run):
        ticks = (1200, 1201, 1360, 1711) if run == self.restored else (1200, 731, 910, 1151)
        for key, value in zip(("anchor-prior", "anchor-start", "anchor1", "anchor2"), ticks):
            write(run / "server" / key, str(value))
        for who in PEOPLE:
            write(run / who / "prior-board", "ignored")
        keys = "seeded listening joined catalog vote first second reconciled".split()
        write(run / "timing.json", dict(zip(keys, range(1, 9))))

    def export(self, run):
        return evidence.pair(run, {}, seed="b02", backup_sha256=self.sha)

    def test_export_requires_pinned_backup_and_rechecks_both_runs_without_writing(self):
        self.candidate()
        self.milestones(self.failed)
        self.recover()
        recovery.finish(self.restored, "b02", self.sha)
        self.milestones(self.restored)
        with self.preserve(self.old, self.backup, self.failed, self.restored):
            initial = self.export(self.failed)["recovery"]
            self.assertTrue(initial["playbackTicks"]["earlierFirstAnchor"])
            final = self.export(self.restored)["recovery"]
            self.assertEqual([final[k] for k in ("prior", "added", "matches", "credits")], [4, 2, 6, 12])
            self.assertTrue(final["playbackTicks"]["legacyWaitEnabled"])
            self.assertEqual(final["elapsedSeconds"]["reconciled"], 8)
            self.assertNotIn(match_id(3), json.dumps(final))
            for options in ({}, {"seed": "b02"}, {"backup_sha256": self.sha},
                            {"seed": "b02", "backup_sha256": "0" * 64}):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    evidence.pair(self.restored, {}, **options)
            for file, value in ((self.backup / "world/level.dat", "drift"),
                                (self.failed / "server/anchor-prior", "1199"),
                                (self.failed / "pair_two/replay1", match_id(2)),
                                (self.failed / "timing.json", None),
                                (self.restored / "pair_one/mods-initial/main.jar", "drift")):
                with self.subTest(file=file), self.edit(file, value), self.assertRaises((ValueError, OSError)):
                    self.export(self.restored)

    def test_export_rechecks_both_pairs_of_purchases_even_when_reports_and_markers_are_removed(self):
        self.candidate(shop=True)
        self.milestones(self.failed)
        self.recover(shop=True)
        recovery.finish(self.restored, "b02", self.sha)
        self.milestones(self.restored)
        for run in (self.failed, self.restored):
            self.assertEqual(self.export(run)["purchases"], dict(roleChanges=2, purchases=2, items=2, spent=100))
            proof = run / "summary.json"
            stripped = read_json(proof)
            del stripped["purchases"]
            with self.subTest(run=run.name), self.edit(proof, stripped), self.edit(run / "server/purchase1", None), \
                    self.edit(run / "server/purchase2", None), self.assertRaisesRegex(ValueError, "without purchase"):
                self.export(self.restored)

    def test_export_refuses_altered_reports_durations_and_missing_markers(self):
        self.candidate()
        self.milestones(self.failed)
        run = self.failed
        report = run / "reconciled.json"
        seed = run / "recovery.json"
        original = read_json(report)
        for field, value in (("backupSha256", "f" * 64), ("prior", []), ("added", []),
                             ("failed", "other"), ("restoreSeconds", 1234)):
            with self.subTest(field=field), self.edit(report, dict(original, **{field: value})), \
                    self.assertRaises(ValueError):
                self.export(run)
        for seconds in (9, -1, True):
            with self.subTest(seconds=seconds), self.edit(seed, dict(read_json(seed), restoreSeconds=seconds)), \
                    self.edit(report, dict(original, restoreSeconds=seconds)), self.assertRaises(ValueError):
                self.export(run)
        for seconds in (0.999, 1):
            with self.subTest(seconds=seconds), self.edit(seed, dict(read_json(seed), restoreSeconds=seconds)), \
                    self.edit(report, dict(original, restoreSeconds=seconds)):
                self.assertEqual(self.export(run)["recovery"]["restoreSeconds"], seconds)
        for marker in ("timing.json", "recovery.json", "reconciled.json", "server/anchor-prior",
                       "server/anchor-start", "server/anchor1", "server/anchor2"):
            with self.subTest(marker=marker), self.edit(run / marker, None), self.assertRaises((ValueError, OSError)):
                self.export(run)

    def test_export_rejects_ambiguous_or_linked_clock_evidence(self):
        self.candidate()
        run = self.failed
        self.milestones(run)
        file = run / "server/anchor-prior"
        with self.edit(file, str(2**63 - 1)):
            self.assertEqual(evidence.replay_clocks(run / "server", False)["previous"], 2**63 - 1)
        for bad in ("", "01", "+1", "1\n", str(2**63), "0" * 20, "1" * 2000):
            with self.subTest(value=bad), self.edit(file, bad), self.assertRaises(ValueError):
                evidence.replay_clocks(run / "server", False)
        timing = run / "timing.json"
        with self.edit(timing, '{"joined":-1,' + timing.read_text()[1:]), self.assertRaises(ValueError):
            evidence.recovery_timing(run)
        for source in (file, timing):
            with self.subTest(marker=source.name), self.edit(source.with_suffix(".copy"), source.read_text()), \
                    self.edit(source, None):
                try:
                    source.symlink_to(source.with_suffix(".copy"))
                except OSError:
                    self.skipTest("Symlinks unavailable")
                try:
                    with self.assertRaises(ValueError):
                        self.export(run)
                finally:
                    source.unlink()

    def test_export_cannot_treat_leftover_recovery_evidence_as_an_ordinary_pair(self):
        for marker in ("server/anchor1", "server/anchor2"):
            write(self.old / marker, "1")
        self.assertNotIn("recovery", evidence.pair(self.old, {}))
        for marker in ("timing.json", "recovery.json", "reconciled.json", "server/anchor-prior",
                       "server/anchor-start", "server/purchase1", "server/purchase2",
                       "pair_one/prior-board", "pair_two/prior-board", "restored"):
            with self.subTest(marker=marker), self.edit(self.old / marker, "trace"), \
                    self.assertRaisesRegex(ValueError, "T34 export"):
                evidence.pair(self.old, {})
        report = self.old / "summary.json"
        with self.edit(report, dict(read_json(report), purchases={})), self.assertRaisesRegex(ValueError, "T34 export"):
            evidence.pair(self.old, {})

    def test_export_cli_supports_mixed_labels_and_never_writes_failed_exports(self):
        self.candidate()
        self.milestones(self.failed)
        with patch.object(evidence, "root", self.root), redirect_stdout(io.StringIO()):
            for flags in ([], ["--seed", "b02"], ["--backup-sha256", self.sha],
                          ["--seed", "b02", "--backup-sha256", "z" * 64]):
                args = ["evidence.py", "invalid", "--pairs", "old", "candidate", *flags]
                with self.subTest(flags=flags), patch.object(sys, "argv", args), self.assertRaises(ValueError):
                    evidence.main()
                self.assertFalse((self.root / "invalid.json").exists())
            args = ["evidence.py", "mixed", "--pairs", "old", "candidate",
                    "--seed", "b02", "--backup-sha256", self.sha.upper()]
            with patch.object(sys, "argv", args):
                evidence.main()
            runs = read_json(self.root / "mixed.json")["runs"]
            self.assertNotIn("recovery", runs["old"])
            self.assertEqual(runs["candidate"]["recovery"]["backupSha256"], self.sha)

    def test_real_archive_and_append_two_pairs_preserves_all_sources(self):
        self.candidate()
        with self.preserve(self.old, self.backup, self.failed):
            self.recover()
            recovery.finish(self.restored, "b02", self.sha)
        report = read_json(self.restored / "reconciled.json")
        ledger = report["ledger"]
        self.assertEqual(report["added"], [match_id(5), match_id(6)])
        self.assertEqual(set(ledger["matches"]), {match_id(i) for i in range(1, 7)})
        self.assertEqual(len(ledger["credits"]), 12)
        self.assertEqual(sum(ledger["credits"].values()), 180)
        restored_index = self.restored / self.index.relative_to(self.old)
        self.assertTrue(restored_index.read_bytes().startswith(self.index.read_bytes()))
        self.assertEqual(self.player.read_bytes(), (self.restored / self.player.relative_to(self.old)).read_bytes())

    def test_tax_control_checks_both_receipts_after_swapping_doctor(self):
        run = self.root / "tax"
        ids = []
        for i, doctor in enumerate(("pair_one", "pair_two"), 1):
            record = match(i)
            ids.append(record["matchId"])
            for slot, actor in enumerate(PEOPLE):
                amount = 37 if actor == doctor else 50
                record["events"][3 * slot + 1] = event(actor, recovery.PAYMENT, amount)
                record["events"][3 * slot + 2] = event(actor, SUMMARY, amount, 0, 0, 1, amount, 0, 0, 0, 0, 0, amount)
            write(run / "server/world/habitrain_lottery/records/matches" / (ids[-1] + ".json"), record)
            write(run / "server" / f"tax{i}", "doctor 37 civilian 50")
        self.assertEqual(recovery.verify_tax_control(run, ids)["credited"], 174)
        with self.assertRaisesRegex(ValueError, "Wrong taxed"):
            recovery.verify_tax_control(run, ids[::-1])
        write(run / "server/tax1", "doctor 50 civilian 37")
        with self.assertRaisesRegex(ValueError, "Missing tax control"):
            recovery.verify_tax_control(run, ids)

    def test_post_restore_shop_requires_each_buyer_and_exact_debits(self):
        run = self.root / "shop"
        server = run / "server"
        paths = server / "world/habitrain_lottery/records/matches"
        paths.mkdir(parents=True)
        ids = []
        for n, buyer in enumerate(("pair_one", "pair_two"), 1):
            record = match(n, buyer)
            ids.append(record["matchId"])
            write(paths / (record["matchId"] + ".json"), record)
            (server / f"purchase{n}").write_text("doctor 1 50")
        self.assertEqual(recovery.purchases(run, ids)["spent"], 100)
        proof = {"purchases": recovery.purchases(run, ids)}
        self.assertEqual(recovery.check_purchases(run, proof, ids), proof["purchases"])
        with self.assertRaisesRegex(ValueError, "Changed purchase"):
            recovery.check_purchases(run, {}, ids)
        for i in (1, 2):
            (server / f"purchase{i}").unlink()
        with self.assertRaisesRegex(ValueError, "without purchase evidence"):
            recovery.check_purchases(run, {}, ids)
        for i in (1, 2):
            (server / f"purchase{i}").write_text("doctor 1 50")
        with self.assertRaisesRegex(ValueError, "shop buyer"):
            recovery.purchases(run, ids[::-1])
        (server / "purchase1").write_text("doctor 1 0")
        with self.assertRaisesRegex(ValueError, "purchase marker"):
            recovery.purchases(run, ids)
        for count, cost in ((1, 0), (2, 50), (1, 49)):
            record["events"][5] = event("pair_two", SUMMARY, 50, 0, 0, 1, 50, 0, 0, count, cost, 0, 50 - cost)
            with self.subTest(count=count, cost=cost), self.assertRaisesRegex(ValueError, "shop buyer"):
                recovery.payment_rows(record, "pair_two")

    def test_shop_receipts_match_summary_even_without_expected_buyer(self):
        key = "habitrain_lottery.records.event.shop_payment"
        payment = event("pair_one", key, 50)
        clean = match(1, "pair_one")
        self.assertEqual(clean["events"].pop(), payment)
        for extra in ([], [payment, payment], [event("pair_two", key, 50)], [event("pair_one", key, 49)],
                      [dict(payment, hidden=False)], [dict(payment, actorName="pair_two")],
                      [event("pair_one", key, 0)], [event("pair_one", key, 49), event("pair_one", key, 1)]):
            changed = dict(clean, events=clean["events"] + extra)
            for buyer in (None, "pair_one"):
                with self.subTest(extra=extra, buyer=buyer), self.assertRaises(ValueError):
                    recovery.payment_rows(changed, buyer)
        wrong = match(1)
        wrong["events"].append(payment)
        with self.assertRaises(ValueError):
            recovery.payment_rows(wrong, no_shop=True)

    def test_missing_duplicate_or_conflicting_credits_and_matches(self):
        for pos in range(3):
            for duplicate in (False, True):
                data = read_json(self.record)
                if duplicate:
                    data["events"].append(data["events"][pos])
                else:
                    data["events"].pop(pos)
                with self.subTest(pos=pos, duplicate=duplicate), self.edit(self.record, data), self.assertRaises(ValueError):
                    recovery.ledger(self.world)
        for pos, field, value in ((1, 1, "11"), (2, 11, "20"), (2, 1, "19"), (2, 4, "2"), (2, 0, "other")):
            data = read_json(self.record)
            event = data["events"][pos]
            payload = json.loads(event["textJson"])
            payload["with"][field]["text"] = value
            event["textJson"] = json.dumps(payload)
            with self.edit(self.record, data), self.assertRaises(ValueError):
                recovery.ledger(self.world)
        first = self.index.read_text().splitlines()[0] + "\n"
        for value in (first, self.index.read_text() + first, self.index.read_text().replace("civilian", "other")):
            with self.edit(self.index, value), self.assertRaises(ValueError):
                recovery.ledger(self.world)
        with self.edit(self.record, None), self.assertRaises((ValueError, OSError)):
            recovery.ledger(self.world)

    def test_unresolved_operations_and_duplicate_receipts(self):
        account = read_json(self.player)
        for field in ("dailyTaskPending", "pendingRewardReceipts", "pendingCrateDebits", "pendingCardUses",
                      "rewardReceipts", "recentGrants", "paidShopPurchases", "dailyTaskClaims", "crateOpenHistory"):
            bad = dict(account, **{field: {"order": {}} if field == "pendingCardUses" else ["id", "id"]})
            with self.subTest(field=field), self.edit(self.player, bad), self.assertRaises(ValueError):
                recovery.ledger(self.world)
        for folder in ("mail/players", "reward-deliveries/actor", "faction-refunds/actor"):
            with self.subTest(folder=folder), self.edit(self.base / folder / "order.json", {}), self.assertRaises(ValueError):
                recovery.ledger(self.world)
        for filename, bad in (("config/crates.json", {"pendingOpens": {"id": {}}}),
                              ("backpack/players/" + self.actor, {"factionCardsPendingJoin": True})):
            with self.subTest(file=filename), self.edit(self.base / filename, bad), self.assertRaises(ValueError):
                recovery.ledger(self.world)

    def test_changed_assets_never_disappear_into_restored_baseline(self):
        self.candidate()
        source = self.failed / "server/world"
        changed = source / "habitrain_lottery"
        before = recovery.ledger(self.world)
        for filename, updates in (("players/" + self.actor, dict(greenApples=13)),
                                  ("players/" + self.actor, dict(systemItems={"item": 3})),
                                  ("players/" + self.actor, dict(ownedSkinCounts={"example": 2})),
                                  ("players/" + self.actor, dict(unlocked={"hat": {"test": True}})),
                                  ("players/" + self.actor, dict(dailyTaskProgress={"other": 1})),
                                  ("players/" + self.actor, dict(unrecognizedAsset="value")),
                                  ("titles/players/" + self.actor, dict(current="new")),
                                  ("backpack/players/" + self.actor, dict(cards={"card": 2})),
                                  ("config/crates.json", dict(weeklyUsed={"pool": 1}))):
            path = changed / filename
            with self.subTest(path=filename, field=list(updates)), self.edit(path, dict(read_json(path), **updates)):
                target = self.root / ("scratch-" + next(iter(updates)))
                recovery.safe_tree(self.world, target)
                with self.preserve(self.old, self.backup, self.failed), self.assertRaises(ValueError):
                    recovery.merge_records(before, source, target, [match_id(3), match_id(4)])

    def test_backup_pins_and_changed_installation(self):
        self.backup_old()
        with self.assertRaises(ValueError):
            recovery.verify_backup(self.backup, "0" * 64)
        for item in ("index.json", "world/level.dat", "checkpoint.json", "pair/files.json", "pair/client/config/test.json"):
            with self.subTest(item=item), self.edit(self.backup / item, "changed"), self.assertRaises(ValueError):
                recovery.verify_backup(self.backup, self.sha)
        inputs = read_json(self.side / "inputs.json")
        expected = recovery.files(self.backup / "pair/server/mods")
        for filename in ("main.jar", "probe.jar"):
            with self.subTest(jar=filename), self.edit(self.side / "mods" / filename, "replaced"), self.assertRaises(ValueError):
                recovery.verify_installation(inputs["mods"], expected, self.side)

    def test_replay_and_ledger_must_agree_on_both_clients(self):
        for item in ("server/match1", "pair_one/replay1", "pair_two/replay2"):
            with self.subTest(item=item), self.edit(self.old / item, "wrong"), self.assertRaises(ValueError):
                recovery.check_pair(self.old, recovery.ledger(self.world))
        with self.edit(self.old / "pair_two/replay2", "wrong"), self.assertRaises(ValueError):
            pair.catalog(self.old)

    def test_finish_does_not_trust_changed_seed_or_new_installation(self):
        self.candidate()
        self.recover()
        seed = self.restored / "recovery.json"
        with self.edit(seed, dict(read_json(seed), backupSha256="0" * 64)), self.assertRaises(ValueError):
            recovery.finish(self.restored, "b02", self.sha)
        for file in ("restored/client/config/test.json", "pair_two/mods/main.jar", "server/mods/core.jar"):
            with self.subTest(file=file), self.edit(self.restored / file, "changed"), self.assertRaises(ValueError):
                recovery.finish(self.restored, "b02", self.sha)
        self.assertFalse((self.restored / "reconciled.json").exists())

    def test_reject_noncanonical_json_roster_and_sequence(self):
        for text in (self.player.read_text().replace('"greenApples":', '"greenApples": 1,"greenApples":'),
                     dict(read_json(self.player), greenApples=True), dict(read_json(self.player), pendingCardUses=None)):
            with self.edit(self.player, text), self.assertRaises(ValueError):
                recovery.ledger(self.world)
        rows = self.index.read_text().splitlines(keepends=True)
        for text in ("".join(reversed(rows)), "".join(rows).rstrip(), "".join(rows).replace("winner", "stale")):
            with self.edit(self.index, text), self.assertRaises(ValueError):
                recovery.ledger(self.world)
        for uid in (PEOPLE["pair_two"], str(UUID(int=3))):
            data = read_json(self.record)
            data["players"][0]["uuid"] = uid
            with self.edit(self.record, data), self.assertRaises(ValueError):
                recovery.ledger(self.world)
        for path, value in ((self.player, None), (self.player.with_name(str(UUID(int=3)) + ".json"), read_json(self.player))):
            with self.edit(path, value), self.assertRaises(ValueError):
                recovery.ledger(self.world)

    def test_wrong_credit_metadata_and_signed_values(self):
        for index, values in ((1, {"actorName": "pair_two"}), (2, {"hidden": False}),
                              (2, {"type": "CUSTOM_EVENT"}), (1, {"type": "ECON_SUMMARY"})):
            data = read_json(self.record)
            data["events"][index].update(values)
            with self.edit(self.record, data), self.assertRaises(ValueError):
                recovery.ledger(self.world)
        data = read_json(self.record)
        # The arithmetic still balances if a negative gain cancels an extra coin.
        data["events"][2] = event("pair_one", SUMMARY, 15, 6, -1, 1, 10, 0, 0, 0, 0, 0, 15)
        with self.edit(self.record, data), self.assertRaises(ValueError):
            recovery.ledger(self.world)

    def test_only_monotonic_account_saves_and_recognized_backup_rotations_are_allowed(self):
        self.candidate(rotate=True)
        with self.preserve(self.old, self.backup, self.failed):
            self.recover()
            restored_player = self.restored / self.player.relative_to(self.old)
            self.assertEqual(read_json(restored_player)["updatedAt"], 10)
            write(restored_player, dict(read_json(restored_player), updatedAt=18))
            recovery.finish(self.restored, "b02", self.sha)
        report = read_json(self.restored / "reconciled.json")
        key = "players/" + self.actor
        self.assertEqual(report["recoveryChanges"]["timestampChanges"], {key: [10, 14]})
        self.assertEqual(report["changes"]["timestampChanges"], {key: [10, 18]})
        self.assertEqual(report["recoveryChanges"]["backupRotations"], [key + ".bak", "records/index.jsonl.bak"])

    def test_reversed_clock_stale_fallback_and_card_reservations_block(self):
        before = recovery.ledger(self.world)
        play(self.old, 3)
        account = read_json(self.player)
        backup = self.player.with_suffix(".json.bak")
        forces = self.base / "cards/active_forces.json"
        for path, value in ((self.player, dict(account, updatedAt=7)), (backup, dict(account, updatedAt=15)),
                            (backup, dict(account, greenApples=50)), (backup, dict(account, dailyTaskPending=["q"])),
                            (forces, dict(factionForces={}, selfSelectForces={"q": {}})),
                            (forces, dict(factionForces={"q": {}}, selfSelectForces={})),
                            (self.index.with_suffix(".jsonl.bak"), self.index.read_text().replace("civilian", "stale"))):
            with self.subTest(file=path.name), self.edit(path, value), self.assertRaises(ValueError):
                recovery.delta(before, recovery.ledger(self.world), [match_id(3), match_id(4)])

    def test_game_test_markers_reconnect_and_xml_are_read_in_place(self):
        state = recovery.ledger(self.world)
        for item in ("pair_two/rejoined", "pair_one/initial", "pair_two/passed", "server/passed", "pair_two/mods/main.jar"):
            with self.edit(self.old / item, "wrong"), self.assertRaises(ValueError):
                recovery.check_pair(self.old, state)
        xml = self.old / "server/reports/pair.xml"
        for case, tag in (("pairserver.play", "skipped"), ("pairserver.play", "failure"), ("different", "ok")):
            with self.edit(xml, f'<testsuite><testcase name="{case}"><{tag}/></testcase></testsuite>'):
                proof = read_json(self.old / "summary.json")
                proof["test"].update(xml=digest(xml), name=case)
                with self.edit(self.old / "summary.json", proof), self.assertRaises(ValueError):
                    recovery.check_pair(self.old, state)

    def test_changed_failed_reconciliation_and_unreviewed_mail_never_reach_target(self):
        self.candidate()
        seed = self.failed / "recovery.json"
        report = self.failed / "reconciled.json"
        mail = self.failed / "server/world/habitrain_lottery/mail/players" / self.actor
        changed = read_json(seed)
        changed["loaded"]["players"][PEOPLE["pair_one"]]["systemItems"] = {}
        for path, value in ((report, None), (report, dict(read_json(report), added=[])), (seed, changed),
                            (mail, {"delivery": "pending"}), (self.failed / "pair_two/replay1", "wrong")):
            with self.edit(path, value), self.preserve(self.old, self.backup, self.failed):
                with self.assertRaises((ValueError, FileNotFoundError)):
                    recovery.load_seed(self.restored, "b02", self.sha, self.failed.name)
                self.assertFalse(self.restored.exists())

    def test_forged_loaded_ledger_cannot_hide_old_record_or_failed_world_changes(self):
        self.candidate()
        self.recover()
        seed = self.restored / "recovery.json"
        values = read_json(seed)
        filename = self.restored / self.record.relative_to(self.old)
        with self.edit(filename, dict(read_json(filename), alternate="history")):
            forged = deepcopy(values)
            forged["loaded"]["matches"][match_id(1)] = digest(filename)
            with self.edit(seed, forged), self.assertRaises(ValueError):
                recovery.finish(self.restored, "b02", self.sha)
        for key, value in (("failed", None), ("failed", "../candidate"), ("failedFiles", {}), ("recoveryChanges", None)):
            with self.edit(seed, dict(values, **{key: value})), self.assertRaises(ValueError):
                recovery.finish(self.restored, "b02", self.sha)
        with self.edit(self.failed / "server/world/level.dat", "changed"), self.assertRaises(ValueError):
            recovery.finish(self.restored, "b02", self.sha)
        self.assertFalse((self.restored / "reconciled.json").exists())

    def test_overlay_preflight_is_non_destructive(self):
        self.candidate()
        server = self.restored / "server"
        install(server, "base", EXTRAS, server=True)
        recovery.load_seed(self.restored, "b02", self.sha, self.failed.name)
        with self.preserve(self.old, self.backup, self.failed):
            for extras in (EXTRAS[:1], [*EXTRAS, "probe.jar"], [*EXTRAS, "main.jar"], ["../probe.jar"]):
                with self.preserve(server), self.assertRaises(ValueError):
                    recovery.apply_restore(self.restored, server, "server", extras)
            with self.edit(server / "config/test.json", {}), self.preserve(server), self.assertRaises(ValueError):
                recovery.apply_restore(self.restored, server, "server", EXTRAS)
            recovery.apply_restore(self.restored, server, "server", EXTRAS)
            with self.preserve(server), self.assertRaises(ValueError):
                recovery.apply_restore(self.restored, server, "server", EXTRAS)

    def test_linked_sources_shared_index_and_nested_destinations_are_refused(self):
        self.candidate()
        with self.preserve(self.old, self.backup, self.failed):
            linked = self.root / "link"
            linked.symlink_to(self.world, target_is_directory=True)
            with self.assertRaises(ValueError):
                recovery.ledger(linked)
            with self.assertRaises(ValueError):
                recovery.safe_tree(self.world, self.world / "nested")
            target = self.root / "temporary"
            recovery.safe_tree(self.world, target)
            shared = target / self.index.relative_to(self.world)
            shared.unlink()
            shared.hardlink_to(self.index)
            with self.assertRaises(ValueError):
                recovery.merge_records(recovery.ledger(self.world), self.failed / "server/world", target,
                                       [match_id(3), match_id(4)])

    def test_copy_failure_does_not_touch_sources_or_mark_a_partial_restore_loaded(self):
        self.candidate()
        original = Path.open

        def interrupt(path, mode="r", *args, **kwargs):
            if mode == "xb" and path.name == match_id(4) + ".json":
                raise OSError("synthetic write fault")
            return original(path, mode, *args, **kwargs)

        with self.preserve(self.old, self.backup, self.failed):
            with patch.object(Path, "open", interrupt), self.assertRaisesRegex(OSError, "synthetic write fault"):
                recovery.load_seed(self.restored, "b02", self.sha, self.failed.name)
            self.assertFalse((self.restored / "recovery.json").exists())
            self.assertFalse((self.restored / "reconciled.json").exists())
            with self.assertRaises(ValueError):
                recovery.load_seed(self.restored, "b02", self.sha, self.failed.name)


if __name__ == "__main__":
    unittest.main()
