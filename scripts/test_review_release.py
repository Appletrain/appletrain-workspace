"""Disposable synthetic H04 evidence. No real acceptance, approvals, players or payments."""
from __future__ import annotations

from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import release
from release_plan import digest, read_json, SCOPE
from review_release import COMPAT, PHASES, RECORDS, TASKS, TESTS, review
from test_release import jar


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
    path.write_text(data, encoding="utf-8")


def table(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def checks(names):
    return {name: True for name in names.split()}


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.rc = self.root / "candidate"
        self.workspace = self.rc / "workspace"
        self.pair = self.root / "pair"
        self.pack = self.root / "package"
        self.index = self.pack / "evidence/release-review.json"
        self.build_candidate()
        self.build_evidence()

    def build_candidate(self):
        # Mock only the Git, Java and wrapper identity lock. Recompute the real release.candidate,
        # ZIP inventory, API digests, acceptance and deployment for every review.
        manifest = read_json(release.ROOT / release.MANIFEST)
        self.modules = {m["id"]: m for m in release.build_order(manifest)}
        self.scope = self.workspace / "scripts/release-scope.json"
        write(self.scope, dict(read_json(SCOPE), approved=True))
        scope = patch("release_plan.SCOPE", self.scope)
        scope.start()
        self.addCleanup(scope.stop)
        write(self.workspace / release.MANIFEST, manifest)
        presets = read_json(release.ROOT / release.PRESETS)
        write(self.workspace / release.PRESETS, presets)
        lock = dict(commits={name: "a" * 40 for name in self.modules})
        write(self.rc / "inputs.json", lock)
        inputs = patch("release.inputs", return_value=lock)
        inputs.start()
        self.addCleanup(inputs.stop)
        for name, mod in self.modules.items():
            jar(self.workspace / "dist", name + ".jar", mod["mod_id"], mod["version"])
        for side in ("server", "client"):
            shutil.copytree(self.workspace / "dist", self.pair / side / "mods")
            write(self.pair / side / "config/profile.json", {"synthetic": True})
        for repo in ("star-rail-express", "habitrain-core", "habitrain-lottery"):
            mod = self.modules[repo]
            _, artifact, version = mod["maven"].split(":")
            build = self.workspace / mod["dir"] / "build"
            write(build / f"libs/{artifact}-{version}-api.jar", repo)
            if repo == "star-rail-express":
                write(build / f"libs/{artifact}-{version}-role-api.jar", "role-api")
                write(build / f"devlibs/{artifact}-{version}-dev.jar", "dev")
        for filename in ("api-consumers.json", "mixin-inventory.json", "release-plan.json", "SHA256SUMS"):
            write(self.workspace / "build/verification" / filename, "fixture")
        for filename in ("build", "tests", "workspace", "audit"):
            write(self.rc / (filename + ".log"), "synthetic " + filename)
        self.acceptance = self.workspace / "build/closeout/acceptance.json"
        local = dict(status="local-pass", artifacts=["fixture"], lifecycle=1, cheese_only=1, cheese_classic=1,
                     client=dict(transitions=10, replays=list("abcdef"), ledger={str(i): 6 for i in range(13)}))
        for preset in presets:
            local[preset] = dict(roles=1, step_four=["T25", "T26", "T27", "T28", "T29"])
            local["core_" + preset] = 1
        write(self.acceptance, local)
        self.outputs = release.outputs(self.workspace)
        write(self.rc / "outputs.json", self.outputs)
        write(self.rc / "candidate.json", release.candidate(self.rc, self.pair))
        self.policy = self.workspace / "scripts/role_edges.json"
        write(self.policy, dict(format=1, groups=[dict(kind="spi", owner="synthetic", expires="9999-12-31",
              removal_test="verify migration", alternative="public API", edges=["example -> fixture"])]))

    def proof(self, name, content=None):
        path = f"evidence/{name}"
        write(self.pack / path, content if content is not None else "synthetic " + name)
        return path

    def build_evidence(self):
        self.combo = "SYNTHETIC-ONLY"
        self.tables = {
            "PHASES.csv": [dict(阶段=n, 名称=n, 决定="通过", 复核人="fixture-review", 证据=self.proof(n + ".md"))
                           for n in PHASES],
            "TASKS.csv": [dict(编号=n, 阶段=n[0], 状态="完成", 负责人="fixture-" + n[0], 复核人="fixture-review",
                               用例=f"{n}-1 {n}-2", 交付证据=self.proof(n + ".md")) for n in sorted(TASKS)],
            "TESTS.csv": [dict(用例=n, 任务=n[:-2], 环境="fixture", 步骤="fixture", 预期="fixture", 结果="通过",
                               证据=self.proof(n + ".md"), 组合编号=self.combo) for n in sorted(TESTS)],
            "MODULES.csv": [dict(仓库=n, 层=f"L{m['layer']}", 模组ID=m["mod_id"], 版本=m["version"],
                                 构建前置=" ".join(m["depends_on"]) or "-", 状态="通过", 责任人="fixture-owner",
                                 证据=self.proof(n + ".log")) for n, m in self.modules.items()]}
        artifacts, sources = {}, {}
        for name, alias in (("star-rail-express", "sre"), ("habitrain-core", "core")):
            sources[name] = dict(commit="a" * 40, count=3, sha256="b" * 64)
            artifacts[alias + ".jar"] = self.outputs["mods"][name]["sha256"]
            for filename, sha in self.outputs["api"].items():
                if filename.startswith("mods/" + name + "/"):
                    artifacts[alias + ("-role-api.jar" if filename.endswith("-role-api.jar") else "-api.jar")] = sha
        self.freeze = self.proof("upstream.json", dict(schema=1, artifacts=artifacts, sources=sources))
        frozen = digest(self.pack / self.freeze)
        compat = "evidence/COMPAT.csv"
        self.tables[compat] = [
            dict(组合=n, 重点="T33" if n in ("PRODUCTION_V5", "CLASSIC") else "T34" if n == "旧组合恢复" else "check",
                 上游摘要=frozen, 下游版本="1", 预设=n, 环境="test", 期望="check", 结果="通过",
                 证据=self.proof(f"compat-{i}.log"), 复核="fixture-review")
            for i, n in enumerate(sorted(COMPAT))]
        for name, rows in self.tables.items():
            write(self.pack / name, table(rows))
        docs = {k: dict(kind=k, combination=self.combo, upstreamSha256=frozen, reviewer="fixture-review",
                        passed=True, evidence=self.proof("record-" + k + ".log")) for k in RECORDS}
        for name, doc in docs.items():
            if name.startswith(("H", "T")):
                doc["candidateSha256"] = digest(self.rc / "candidate.json")
        for challenge in ("F", "G"):
            docs[challenge]["author"] = "fixture-" + challenge
        docs["H01"]["lifecycle"] = {s: self.proof(s + ".xml", f'<testsuite><testcase name="{s}"/></testsuite>')
                                      for s in ("sre", "core", "lottery")}
        docs["H02"].update(worlds=["world1", "world2"], singleplayer=True, visibility=True, cleanup=True,
                           headless=self.proof("headless.log"), graphical=self.proof("graphical.log"))
        docs["H03"].update(withinBudget=True, budget=self.proof("budget.txt"),
                           pairs={s: [dict(visibilityHits=12, evidence=self.proof(f"perf-{s}-{n}.csv"))
                                      for n in range(3)] for s in ("20", "40")})
        docs["H04"].update(changes=self.proof("changes.md"), rollout=self.proof("rollout.md"),
                           stopConditions=self.proof("stop.md"))
        docs["T33"]["profiles"] = {p: dict(restart="restart-" + p, restartEvidence=self.proof("restart-" + p + ".log"),
            humans=["test-a", "test-b"], rounds=[dict(number=i, match=f"{p}-{i}", settlements=1,
            evidence=self.proof(f"{p}-{i}.log"), **checks("vote map tasks skills shop reconnect visibility ledger "
            "replay voice nextRound")) for i in (1, 2)]) for p in ("CLASSIC", "PRODUCTION_V5")}
        backup = self.proof("backup.json", dict(schema=1, source="synthetic-old", checkpointSha256="c" * 64,
                            pairSha256="d" * 64, world={"level.dat": "a" * 64,
                                                        "habitrain_lottery/records/index.jsonl": "b" * 64}))
        self.backup_sha = digest(self.pack / backup)
        ledger = dict(confirmed=["tx-1", "tx-2"], awards=["reward-2"], pending=["tx-3"], queue=["mail-4"])
        docs["T34"].update(backupIndex=backup, lastConfirmed="tx-1", before=ledger, after=ledger,
                           quarantined=["tx-3", "mail-4"], pendingReview=self.proof("pending.md"),
                           reconciliation=self.proof("reconciliation.csv"),
                           **checks("paused oldWorldReadable newWritesPreserved reconciled login roleChange purchase "
                                    "tasks mail assets settlement replay nextRound"))
        self.records = {key: self.proof(f"record-{key}.json", doc) for key, doc in docs.items()}
        self.files = {f.relative_to(self.pack).as_posix(): digest(f) for f in self.pack.rglob("*") if f.is_file()}
        self.metadata = dict(schema=1, combination=self.combo, files=self.files, upstream=self.freeze,
                             candidateSha256=digest(self.rc / "candidate.json"), rolePolicySha256=digest(self.policy),
                             compatibility=compat, exceptions=[], records=self.records)
        self.pin()

    def pin(self):
        write(self.index, self.metadata)
        self.index_sha = digest(self.index)

    def check(self):
        return review(self.rc, self.pair, self.pack, self.index_sha, self.backup_sha)

    @contextmanager
    def change(self, name, value, *, repin=True):
        file = self.pack / name
        old = file.read_bytes()
        try:
            if value is None:
                file.unlink()
            else:
                write(file, value)
                if repin:
                    self.files[name] = digest(file)
                    self.pin()
            yield
        finally:
            file.write_bytes(old)
            self.files[name] = digest(file)
            self.pin()

    def reject_doc(self, key, edit, reason):
        path = self.records[key]
        doc = read_json(self.pack / path)
        edit(doc)
        with self.change(path, doc), self.assertRaisesRegex(ValueError, reason):
            self.check()

    def reject_row(self, filename, key, value, reason, **fields):
        rows = [dict(r, **fields) if r[key] == value else r for r in self.tables[filename]]
        with self.change(filename, table(rows)), self.assertRaisesRegex(ValueError, reason):
            self.check()

    def test_complete_materials_are_read_only_and_blocked(self):
        def hashes():
            return {p: digest(p) for p in self.root.rglob("*") if p.is_file()}
        before = hashes()
        self.assertEqual(self.check(), dict(combination=self.combo, checkedFiles=len(self.files), release="blocked"))
        self.assertEqual(before, hashes())
        self.assertEqual(len(self.tables["PHASES.csv"]), 8)
        self.assertEqual(len(self.tables["TASKS.csv"]), 33)
        self.assertEqual(len(self.tables["TESTS.csv"]), 66)
        self.assertEqual(len(self.tables["MODULES.csv"]), len(self.modules))

    def test_real_scope_gate_and_consistency_with_candidate(self):
        write(self.scope, dict(read_json(self.scope), approved=False))
        with self.assertRaisesRegex(ValueError, "awaits review"):
            self.check()
        write(self.scope, dict(read_json(self.scope), approved=True))
        recorded = self.rc / "candidate.json"
        actual = read_json(recorded)
        write(recorded, dict(actual, release="approved"))
        with self.assertRaisesRegex(ValueError, "H01 candidate.*SHA"):
            self.check()
        self.metadata["candidateSha256"] = digest(recorded)
        self.pin()
        with self.assertRaisesRegex(ValueError, "H01 candidate mismatch.*release"):
            self.check()
        write(self.acceptance, dict(read_json(self.acceptance), status="headless-only"))
        write(recorded, release.candidate(self.rc, self.pair))
        self.metadata["candidateSha256"] = digest(recorded)
        self.pin()
        with self.assertRaisesRegex(ValueError, "expected local-pass"):
            self.check()

    def test_modified_pair_jar_classifier_and_logs(self):
        for path, expected in ((self.pair / "client/config/profile.json", "candidate mismatch.*files"),
                               (self.rc / "build.log", "candidate mismatch.*evidence"),
                               (self.workspace / next(iter(self.outputs["api"])), "candidate outputs.*api"),
                               (self.acceptance, "candidate mismatch.*acceptance")):
            old = path.read_bytes()
            path.write_bytes(old + b" ")
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, expected):
                self.check()
            path.write_bytes(old)
        jar(self.pair / "server/mods", "timegap.jar", "other", "2")
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_physical_review_and_acceptance_files(self):
        for key in ("F04-1", "G01-1", "H02-1", "H04-1", "H03", "A", "B01"):
            with self.subTest(key=key), self.change(f"evidence/{key}.md", None), self.assertRaisesRegex(ValueError, key):
                self.check()
        for key in RECORDS:
            for path in (self.records[key], f"evidence/record-{key}.log"):
                with self.subTest(path=path), self.change(path, None), self.assertRaisesRegex(ValueError, key):
                    self.check()

    def test_deleting_each_required_row_or_record_blocks_even_after_repin(self):
        for name, rows in self.tables.items():
            with self.subTest(table=name), self.change(name, table(rows[1:])), self.assertRaisesRegex(ValueError, "missing"):
                self.check()
            with self.subTest(table=name), self.change(name, table(rows + rows[:1])), self.assertRaisesRegex(ValueError, "duplicate"):
                self.check()
        for name in RECORDS:
            self.metadata["records"] = {k: v for k, v in self.records.items() if k != name}
            self.pin()
            with self.subTest(key=name), self.assertRaisesRegex(ValueError, name):
                self.check()

    def test_empty_unpinned_or_modified_evidence_and_stale_index(self):
        key = "evidence/F04-1.md"
        for content in ("", " \t\n", "\ufeff\u3000"):
            with self.subTest(content=content), self.change(key, content), self.assertRaisesRegex(ValueError, "F04-1.*empty"):
                self.check()
        with self.change(key, "replacement", repin=False), self.assertRaisesRegex(ValueError, "F04-1.*SHA"):
            self.check()
        del self.files[key]
        self.pin()
        with self.assertRaisesRegex(ValueError, "F04-1.*unpinned"):
            self.check()
        write(self.index, dict(self.metadata, combination="changed"))
        with self.assertRaisesRegex(ValueError, "index.*SHA"):
            self.check()

    def test_directory_escape_and_symlinks(self):
        for unsafe in ("evidence/../../outside.txt", "evidence/C:/outside.txt", "evidence/../TESTS.csv",
                       "evidence/dir\\..\\outside.txt", "/outside.txt"):
            self.files[unsafe] = "0" * 64
            self.pin()
            with self.subTest(path=unsafe), self.assertRaisesRegex(ValueError, "unsafe"):
                self.check()
            del self.files[unsafe]
        self.pin()
        file = self.pack / "evidence/F04-1.md"
        other = self.root / "outside.txt"
        file.rename(other)
        try:
            file.symlink_to(other)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaisesRegex(ValueError, "F04-1.*linked"):
            self.check()
        file.unlink()
        other.rename(file)
        directory = self.pack / "evidence"
        directory.rename(self.root / "outside")
        directory.symlink_to(self.root / "outside", target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "index.*linked"):
            self.check()

    def test_wrong_combination_author_reviewer_and_failed_ledger(self):
        for key in ("E04-1", "F04-1", "G01-1", "H01-1", "H02-1", "H03-1", "H04-2"):
            with self.subTest(key=key):
                self.reject_row("TESTS.csv", "用例", key, key + ".*wrong freeze", 组合编号="different")
        self.reject_row("TASKS.csv", "编号", "G01", "F01/G01", 负责人="Fixture-F")
        self.reject_row("TASKS.csv", "编号", "G01", "independent", 复核人="fixture-G")
        self.reject_row("TASKS.csv", "编号", "F04", "F04", 状态="待复核")
        self.reject_row("TESTS.csv", "用例", "G01-1", "G01-1", 结果="失败")
        self.reject_row("PHASES.csv", "阶段", "H", "H.*incomplete", 决定="待审")
        self.reject_row("MODULES.csv", "仓库", "timegap", "timegap", 版本="old")
        self.reject_doc("G", lambda d: d.update(author="fixture-F"), "wrong author")
        self.reject_doc("H04", lambda d: d.update(reviewer="fixture-H"), "self review")
        self.reject_doc("F", lambda d: d.update(evidence="evidence/record-G.log"), "F/G")
        self.reject_doc("F", lambda d: d.update(evidence=self.records["F"]), "own evidence")

    def test_all_records_and_artifacts_bound_to_freeze_and_candidate(self):
        for name in RECORDS:
            with self.subTest(record=name):
                self.reject_doc(name, lambda d: d.update(upstreamSha256="0" * 64), name + ".*freeze")
                self.reject_doc(name, lambda d: d.update(combination="OLD"), name + ".*freeze")
                self.reject_doc(name, lambda d: d.update(passed=False), name + ".*failed")
                if name.startswith(("H", "T")):
                    self.reject_doc(name, lambda d: d.update(candidateSha256="0" * 64), name + ".*candidate")
        original = read_json(self.pack / self.freeze)
        for jar in original["artifacts"]:
            wrong = dict(original, artifacts={**original["artifacts"], jar: "0" * 64})
            with self.subTest(jar=jar), self.change(self.freeze, wrong), self.assertRaisesRegex(ValueError, "E04 upstream"):
                self.check()
        original["sources"]["habitrain-core"]["commit"] = "c" * 40
        with self.change(self.freeze, original), self.assertRaisesRegex(ValueError, "source mismatch"):
            self.check()

    def test_h01_to_h04_require_complete_distinct_proofs(self):
        for xml in ("<bad>", "<testsuite/>", '<testsuite skipped="1"><testcase/></testsuite>',
                    "<testsuite><testcase><failure/></testcase></testsuite>",
                    "<testsuite><testcase><error/></testcase></testsuite>",
                    "<testsuite><testcase><skipped/></testcase></testsuite>"):
            with self.subTest(xml=xml), self.change("evidence/core.xml", xml), self.assertRaisesRegex(ValueError, "H01"):
                self.check()
        self.reject_doc("H01", lambda d: d["lifecycle"].pop("lottery"), "H01.*incomplete")
        self.reject_doc("H01", lambda d: d["lifecycle"].update(lottery=d["lifecycle"]["core"]), "H01.*repeated")
        self.reject_doc("H02", lambda d: d.update(worlds=["one"]), "H02.*world switch")
        self.reject_doc("H02", lambda d: d.update(visibility=False), "H02.*visibility")
        self.reject_doc("H02", lambda d: d.update(graphical=d["headless"]), "H02.*repeated")
        self.reject_doc("H03", lambda d: d["pairs"]["40"].pop(), "H03.*missing 40")
        self.reject_doc("H03", lambda d: d["pairs"]["20"][1].update(visibilityHits=0), "H03.*hits")
        self.reject_doc("H03", lambda d: d["pairs"].update({"40": d["pairs"]["40"][:1] * 3}), "H03.*repeated")
        self.reject_doc("H03", lambda d: d.update(withinBudget=False), "H03.*Budget")
        for field in ("changes", "rollout", "stopConditions"):
            self.reject_doc("H04", lambda d: d.pop(field), "H04 " + field)

    def test_t33_two_restarts_two_humans_two_unique_matches_each(self):
        for preset in ("CLASSIC", "PRODUCTION_V5"):
            def reject_group(edit, reason):
                self.reject_doc("T33", lambda d: edit(d["profiles"][preset]), "T33.*" + reason)

            with self.subTest(preset=preset):
                self.reject_doc("T33", lambda d: d["profiles"].pop(preset), "T33.*profiles")
                reject_group(lambda g: g.pop("restartEvidence"), "restart")
                reject_group(lambda g: g.update(humans=["one", "ONE"]), "humans")
                reject_group(lambda g: g["rounds"].pop(), "rounds")
                reject_group(lambda g: g["rounds"][1].update(number=3), "nonconsecutive")
                reject_group(lambda g: g["rounds"][0].update(match=g["rounds"][1]["match"]), "duplicate")
                for count in (0, 2, True):
                    reject_group(lambda g: g["rounds"][0].update(settlements=count), "one settlement")
                for field in ("vote", "map", "tasks", "skills", "shop", "reconnect", "visibility", "ledger",
                              "replay", "voice", "nextRound", "evidence"):
                    reject_group(lambda g: g["rounds"][0].pop(field), "round 1")
        self.reject_doc("T33", lambda d: d["profiles"]["CLASSIC"].update(restart="restart-PRODUCTION_V5"),
                        "T33.*separate restarts")
        with self.change("evidence/CLASSIC-2.log", None), self.assertRaisesRegex(ValueError, "T33 CLASSIC round 2"):
            self.check()

    def test_t34_backup_has_independent_pin_and_real_world_manifest(self):
        name = "evidence/backup.json"
        raw = read_json(self.pack / name)
        with self.change(name, dict(raw, source="wrong")), self.assertRaisesRegex(ValueError, "independent backup"):
            self.check()
        for bad in ({}, dict(raw, world={"level.dat": "a" * 64}), dict(raw, source=""), dict(raw, schema=True),
                    dict(raw, pairSha256="invalid"), dict(raw, checkpointSha256=""),
                    dict(raw, world={**raw["world"], "../outside": "d" * 64}),
                    dict(raw, world={**raw["world"], "extra": "bad"})):
            with self.subTest(backup=bad), self.change(name, bad), self.assertRaisesRegex(ValueError, "T34"):
                self.backup_sha = digest(self.pack / name)
                self.check()

    def test_t34_no_missing_orders_duplicate_rewards_or_unexplained_queue(self):
        self.reject_doc("T34", lambda d: d.update(lastConfirmed="unknown"), "T34.*checkpoint")
        self.reject_doc("T34", lambda d: d["after"]["awards"].append("reward-2"), "T34.*duplicate")
        self.reject_doc("T34", lambda d: d.update(quarantined=["tx-3"]), "T34.*pending entries")
        self.reject_doc("T34", lambda d: d.update(reconciliation=d["backupIndex"]), "T34.*separate")
        for field in ("confirmed", "awards", "pending", "queue"):
            self.reject_doc("T34", lambda d: d["after"][field].pop(), "T34.*lost or replayed " + field)
        for field in ("backupIndex", "pendingReview", "reconciliation", "reconciled", "newWritesPreserved",
                      "oldWorldReadable", "paused", "login", "roleChange", "purchase", "tasks", "mail",
                      "assets", "settlement", "replay", "nextRound"):
            self.reject_doc("T34", lambda d: d.pop(field), "T34")
        for name in ("backup.json", "pending.md", "reconciliation.csv"):
            with self.change("evidence/" + name, None), self.assertRaisesRegex(ValueError, "T34"):
                self.check()
        path = self.records["T34"]
        doc = read_json(self.pack / path)
        doc.pop("pendingReview")
        doc.update(quarantined=[])
        for section in ("before", "after"):
            doc[section].update(pending=[], queue=[])
        with self.change(path, doc):
            self.assertEqual(self.check()["release"], "blocked")

    def test_compatibility_matrix_and_expired_exceptions(self):
        compat = self.metadata["compatibility"]
        self.reject_row(compat, "组合", "SRE", "compatibility row", 结果="失败")
        self.reject_row(compat, "组合", "撤装", "compatibility row", 上游摘要="0" * 64)
        self.reject_row(compat, "组合", "CLASSIC", "T33", 预设="PRODUCTION_V5")
        self.reject_row(compat, "组合", "旧组合恢复", "T34", 重点="T33")
        today = datetime.now(timezone.utc).date().isoformat()
        extra = dict(owner="fixture", expires="9999-12-31", removalTest="remove", evidence="evidence/G03.md")
        self.metadata["exceptions"] = [extra]
        self.pin()
        self.assertEqual(self.check()["release"], "blocked")
        for field in ("owner", "removalTest", "evidence", "expires"):
            self.metadata["exceptions"] = [{k: v for k, v in extra.items() if k != field}]
            self.pin()
            with self.assertRaisesRegex(ValueError, "H04 exception"):
                self.check()
        self.metadata["exceptions"] = [dict(extra, expires=today)]
        self.pin()
        with self.assertRaisesRegex(ValueError, "H04.*expired"):
            self.check()
        self.metadata["exceptions"] = []
        policy = read_json(self.policy)
        policy["groups"][0]["expires"] = today
        write(self.policy, policy)
        self.pin()
        with self.assertRaisesRegex(ValueError, "G03.*SHA"):
            self.check()
        self.metadata["rolePolicySha256"] = digest(self.policy)
        self.pin()
        with self.assertRaisesRegex(ValueError, "G03.*Expired"):
            self.check()

    def compare_plan(self):
        """Opt-in historical comparison. Normal release test discovery does not require the planning package."""
        source = release.ROOT / "docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220"
        (self.pack / "tools").mkdir()
        for name in ("plan.py", "scope.json"):
            shutil.copyfile(source / "tools" / name, self.pack / "tools" / name)
        script = self.pack / "tools/plan.py"
        self.assertEqual(digest(script), "74c1b8ef8f4a08fe7d1ae2812be2a5c80a3dc650be72dad077b46079f9c0e026")
        for name in ("PHASES.csv", "TASKS.csv", "TESTS.csv", "MODULES.csv"):
            key = next(iter(self.tables[name][0]))
            synthetic = {row[key]: row for row in self.tables[name]}
            with (source / name).open(encoding="utf-8-sig", newline="") as stream:
                merged = [{**row, **synthetic[row[key]]} for row in csv.DictReader(stream)]
            write(self.pack / name, table(merged))
            self.files[name] = digest(self.pack / name)
        for row in self.tables["TASKS.csv"]:
            write(self.pack / "cards" / (row["编号"] + ".md"), "synthetic placeholder")
        self.pin()
        cmd = [sys.executable, "-B", str(script), "gate", "H"]
        subprocess.run(cmd, check=True, capture_output=True)
        self.assertEqual(self.check()["release"], "blocked")
        for name in ("F04-1.md", "G01-1.md", "H02-1.md", "H04-1.md", "record-F.json", "record-G.json",
                     "record-H02.json", "record-T33.json", "record-T34.json", "CLASSIC-2.log", "backup.json",
                     "pending.md", "reconciliation.csv"):
            with self.subTest(name=name), self.change("evidence/" + name, None):
                subprocess.run(cmd, check=True, capture_output=True)
                with self.assertRaisesRegex(ValueError, "missing or linked file evidence/" + name):
                    self.check()


if __name__ == "__main__":
    unittest.main()
