"""Read-only H04 evidence review. A successful check never authorizes a release."""
from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, timezone
import hashlib
import io
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import subprocess
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

import release
from build_order import build_order
from release_plan import PROFILES, check_scope, compare
import role_boundaries

PHASES = "ABCDEFGH"
TASKS = {f"{p}{i:02}" for p in PHASES for i in range(1, 6 if p == "A" else 5)}
TESTS = {f"{key}-{i}" for key in TASKS for i in (1, 2)}
RECORDS = ("E04", "F", "G", "H01", "H02", "H03", "H04", "T33", "T34")
COMPAT = {"SRE", "SRE + Core", "SRE + Lottery", "全量奖励链", "旧插件 + 新上游", "旧客户端 + 新服",
          "新客户端 + 旧服", "旧档 + 新目录", "L4 单装", "L3 单装", "合装与逆序", "撤装", *PROFILES, "旧组合恢复"}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def text(value, label):
    require(isinstance(value, str) and value.strip() and value == value.strip(), f"{label}: missing text")
    return value


def keys(values, label):
    require(isinstance(values, list), f"{label}: expected list")
    result = {text(value, label) for value in values}
    require(len(result) == len(values), f"{label}: duplicate key")
    return result


def passed(record, checks, label):
    for name in checks.split():
        require(record.get(name) is True, f"{label}: missing or failed {name}")


def unique_pairs(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, f"Duplicate JSON key {name}")
        result[name] = value
    return result


def decode(data, label):
    try:
        obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_pairs)
    except ValueError as exc:
        raise ValueError(f"{label}: {exc}") from exc
    require(isinstance(obj, dict) and obj, f"{label}: expected nonempty JSON object")
    return obj


def relative_path(name, label):
    text(name, label)
    path = PurePosixPath(name)
    require(path.parts and name == path.as_posix() and not path.is_absolute() and ".." not in path.parts
            and not PureWindowsPath(name).drive and "\\" not in name and ":" not in name and "\x00" not in name,
            f"{label}: unsafe relative path {name}")
    return path


def read_file(root, name, label):
    """Do not follow directory links, absolute paths or alternate Windows path spellings."""
    file = root / relative_path(name, label)
    require(not any(p.is_symlink() for p in (file, *file.parents))
            and file.resolve().is_relative_to(root.resolve()) and file.is_file(),
            f"{label}: missing or linked file {name}")
    data = file.read_bytes()
    require(data.removeprefix(b"\xef\xbb\xbf").strip() and data.decode("utf-8-sig", errors="replace").strip(),
            f"{label}: empty file {name}")
    return data


def pinned(data, sha, label):
    require(hashlib.sha256(data).hexdigest() == sha, f"{label}: SHA-256 mismatch")


class Evidence:
    def __init__(self, root, index, expected):
        self.root = root
        data = read_file(root, index, "H04 index")
        pinned(data, expected, "H04 index")
        self.index = decode(data, "H04 index")
        require(type(self.index.get("schema")) is int and self.index["schema"] == 1, "H04 index schema")
        self.combo = text(self.index.get("combination"), "E04 combination")
        self.files = self.index.get("files")
        require(isinstance(self.files, dict) and self.files, "H04: missing evidence file digests")
        self.checked = set()

    def read(self, name, label):
        text(name, label)
        require(name in self.files, f"{label}: unpinned evidence {name}")
        data = read_file(self.root, name, label)
        pinned(data, self.files[name], f"{label} {name}")
        self.checked.add(name)
        return data

    def proof(self, name, label):
        require(text(name, label).startswith("evidence/"), f"{label}: expected evidence/ path")
        return self.read(name, label)

    def rows(self, name, key, expected=None):
        stream = io.StringIO(self.read(name, name).decode("utf-8-sig"), newline="")
        records = {}
        reader = csv.DictReader(stream, strict=True)
        require(reader.fieldnames and len(reader.fieldnames) == len(set(reader.fieldnames)),
                f"{name}: missing or duplicate columns")
        for row in reader:
            require(None not in row and None not in row.values(), f"{name}: malformed row")
            row = {k: v.strip() for k, v in row.items()}
            value = text(row.get(key), name)
            require(value not in records, f"{name}: duplicate {value}")
            records[value] = row
        if expected is not None:
            require(records.keys() == set(expected), f"{name}: missing or extra {sorted(records.keys() ^ set(expected))}")
        return records


def ledgers(ev, modules):
    phases = ev.rows("PHASES.csv", "阶段", PHASES)
    tasks = ev.rows("TASKS.csv", "编号", TASKS)
    tests = ev.rows("TESTS.csv", "用例", TESTS)
    mods = ev.rows("MODULES.csv", "仓库", modules)
    for key, row in phases.items():
        require(row.get("决定") == "通过" and row.get("复核人"), f"{key}: phase review incomplete")
        ev.proof(row.get("证据"), key)
    for key, row in tasks.items():
        owner = text(row.get("负责人"), key)
        reviewer = text(row.get("复核人"), key)
        require(row.get("状态") == "完成" and owner.casefold() != reviewer.casefold()
                and row.get("阶段") == phases[key[0]]["名称"]
                and row["用例"].split() == [key + "-1", key + "-2"], f"{key}: task or independent review incomplete")
        ev.proof(row.get("交付证据"), key)
    for key, row in tests.items():
        task = key[:-2]
        require(row.get("任务") == task and row.get("结果") == "通过" and row.get("组合编号")
                and all(row.get(f) for f in ("步骤", "预期", "环境")), f"{key}: acceptance incomplete")
        if task == "E04" or task[0] in "FGH":
            require(row["组合编号"] == ev.combo, f"{key}: wrong freeze")
        ev.proof(row.get("证据"), key)
    for key, row in mods.items():
        mod = modules[key]
        require(row.get("状态") == "通过" and row.get("责任人") and row.get("模组ID") == mod["mod_id"]
                and row.get("版本") == mod["version"] and row.get("层") == f"L{mod['layer']}"
                and row.get("构建前置") == (" ".join(mod["depends_on"]) or "-"), f"{key}: module review mismatch")
        ev.proof(row.get("证据"), key)
    require(tasks["F01"]["负责人"].casefold() != tasks["G01"]["负责人"].casefold(),
            "F01/G01: challenges need different authors")
    return tasks


def candidate_inputs(folder, pair, index):
    root = folder / "workspace"
    require(not pair.is_symlink(), "H01: linked pair")
    modules = build_order(decode(read_file(root, release.MANIFEST, "A02"), "A02"))
    check_scope(modules, decode(read_file(root, release.PRESETS, "A02"), "A02"))
    recorded = read_file(folder, "candidate.json", "H01 candidate")
    pinned(recorded, index.get("candidateSha256"), "H01 candidate")
    actual = release.candidate(folder, pair)
    compare(decode(recorded, "H01 candidate"), actual, "H01 candidate")
    require(actual["local"] == "local-pass" and actual["release"] == "blocked"
            and actual["T33"] == actual["T34"] == "pending", "H01: expected local-pass with release blocked")
    pinned(read_file(root, "build/closeout/acceptance.json", "H01 acceptance"), actual["acceptance"], "H01 acceptance")
    for side in ("client", "server"):
        require(any(name.startswith(side + "/config/") for name in actual["files"]), f"H01: empty {side} config")
    data = {}
    for name in ("inputs.json", "outputs.json", "build.log", "workspace.log", "audit.log", "tests.log"):
        raw = read_file(folder, name, "H01")
        pinned(raw, actual["evidence"][name], name)
        if name.endswith(".json"):
            data[name] = decode(raw, name)
    return {m["id"]: m for m in modules}, data["inputs.json"], data["outputs.json"]


def upstream(ev, modules, inputs, outputs):
    name = ev.index.get("upstream")
    snapshot = decode(ev.proof(name, "E04"), "E04")
    require(type(snapshot.get("schema")) is int and snapshot["schema"] == 1, "E04: unknown freeze schema")
    artifacts = {}
    for repo, short in (("star-rail-express", "sre"), ("habitrain-core", "core")):
        mod = modules[repo]
        source = snapshot["sources"][repo]
        require(source.get("commit") == inputs["commits"][repo] and re.fullmatch("[0-9a-f]{64}", source["sha256"])
                and type(source.get("count")) is int and source["count"] > 0, f"E04: source mismatch {repo}")
        artifacts[short + ".jar"] = outputs["mods"][repo]["sha256"]
        _, artifact, version = mod["maven"].split(":")
        for classifier in (("api", "role-api") if short == "sre" else ("api",)):
            path = f"{mod['dir']}/build/libs/{artifact}-{version}-{classifier}.jar"
            artifacts[f"{short}-{classifier}.jar"] = outputs["api"][path]
    require(len(set(artifacts.values())) == 5, "E04: expected five distinct artifacts")
    compare(artifacts, snapshot["artifacts"], "E04 upstream")
    return ev.files[name]


def records(ev, tasks, freeze):
    paths = ev.index.get("records", {})
    require(set(paths) == set(RECORDS), f"H04: missing or extra records {sorted(set(paths) ^ set(RECORDS))}")
    result = {}
    for key in RECORDS:
        doc = decode(ev.proof(paths[key], key), key)
        require(doc.get("kind") == key and doc.get("combination") == ev.combo
                and doc.get("upstreamSha256") == freeze, f"{key}: wrong record or freeze")
        owner = {"T33": "H02", "T34": "H04", "F": "F01", "G": "G01"}.get(key, key)
        reviewer = text(doc.get("reviewer"), key)
        require(reviewer.casefold() != tasks[owner]["负责人"].casefold(), f"{key}: self review")
        if key in ("F", "G"):
            require(doc.get("author") == tasks[owner]["负责人"], f"{key}: wrong author")
        if key.startswith(("H", "T")):
            require(doc.get("candidateSha256") == ev.index["candidateSha256"], f"{key}: wrong candidate")
        passed(doc, "passed", key)
        ev.proof(doc.get("evidence"), key)
        result[key] = doc
    review_digests = {ev.files[name] for name in paths.values()}
    for key, doc in result.items():
        require(ev.files[doc["evidence"]] not in review_digests, f"{key}: review cannot be its own evidence")
    require(ev.files[result["F"]["evidence"]] != ev.files[result["G"]["evidence"]],
            "F/G: expected independent challenge evidence")
    return result


def check_h(ev, docs):
    reports = docs["H01"].get("lifecycle", {})
    require(set(reports) == {"sre", "core", "lottery"}, "H01: incomplete lifecycle reports")
    for suite, name in reports.items():
        try:
            xml = ET.fromstring(ev.proof(name, "H01 " + suite))
        except ET.ParseError as exc:
            raise ValueError(f"H01: invalid XML for {suite}") from exc
        require(xml.tag in ("testsuite", "testsuites") and xml.findall(".//testcase")
                and not any(xml.findall(".//" + tag) for tag in ("failure", "error", "skipped"))
                and all(node.get(k, "0") == "0" for node in xml.iter() for k in ("failures", "errors", "skipped")),
                f"H01: failed, skipped or empty {suite}")
    require(len({ev.files[path] for path in reports.values()}) == 3, "H01: repeated lifecycle report")
    h02 = docs["H02"]
    passed(h02, "singleplayer visibility cleanup", "H02")
    require(len(keys(h02.get("worlds"), "H02 worlds")) >= 2, "H02: missing world switch")
    for mode in ("headless", "graphical"):
        ev.proof(h02.get(mode), "H02 " + mode)
    require(ev.files[h02["headless"]] != ev.files[h02["graphical"]], "H02: repeated closeout evidence")
    h03 = docs["H03"]
    passed(h03, "withinBudget", "H03")
    ev.proof(h03.get("budget"), "H03 budget")
    for size in ("20", "40"):
        pairs = h03.get("pairs", {}).get(size)
        require(isinstance(pairs, list) and len(pairs) >= 3, f"H03: missing {size}-player pairs")
        for pair in pairs:
            require(type(pair.get("visibilityHits")) is int and pair["visibilityHits"] > 0, f"H03: no hits for {size}")
            ev.proof(pair.get("evidence"), f"H03 {size}")
        require(len({ev.files[p["evidence"]] for p in pairs}) >= 3, f"H03: repeated {size}-player pairs")
    for field in ("changes", "rollout", "stopConditions"):
        ev.proof(docs["H04"].get(field), "H04 " + field)


def sessions(ev, doc):
    profiles = doc.get("profiles", {})
    require(set(profiles) == PROFILES, "T33: expected both profiles")
    restarts, matches = set(), set()
    for profile, group in profiles.items():
        restart = text(group.get("restart"), f"T33 {profile} restart")
        require(restart not in restarts, "T33: expected separate restarts")
        restarts.add(restart)
        ev.proof(group.get("restartEvidence"), f"T33 {profile} restart")
        people = keys(group.get("humans"), f"T33 {profile} humans")
        rounds = group.get("rounds")
        require(len({p.casefold() for p in people}) >= 2 and isinstance(rounds, list) and len(rounds) >= 2,
                f"T33 {profile}: need at least two humans and two rounds")
        for number, session in enumerate(rounds, 1):
            label = f"T33 {profile} round {number}"
            match = text(session.get("match"), label)
            require(match not in matches and type(session.get("number")) is int and session["number"] == number,
                    f"{label}: duplicate or nonconsecutive match")
            matches.add(match)
            require(type(session.get("settlements")) is int and session["settlements"] == 1,
                    f"{label}: expected one settlement")
            passed(session, "vote map tasks skills shop reconnect visibility ledger replay voice", label)
            if number < len(rounds):
                passed(session, "nextRound", label)
            ev.proof(session.get("evidence"), label)


def recovery(ev, doc, backup_sha256):
    index = ev.proof(doc.get("backupIndex"), "T34 backup")
    pinned(index, backup_sha256, "T34 independent backup index")
    backup = decode(index, "T34 backup")
    require(type(backup.get("schema")) is int and backup["schema"] == 1, "T34: unknown backup schema")
    text(backup.get("source"), "T34 backup source")
    for name in ("pairSha256", "checkpointSha256"):
        require(re.fullmatch("[0-9a-f]{64}", text(backup.get(name), "T34 " + name)), f"T34: invalid {name}")
    world = backup.get("world")
    require(isinstance(world, dict) and {"level.dat", "habitrain_lottery/records/index.jsonl"} <= world.keys(),
            "T34: missing world or match records")
    for name, sha in world.items():
        relative_path(name, "T34 world")
        require(re.fullmatch("[0-9a-f]{64}", text(sha, "T34 world")), f"T34: invalid digest for {name}")
    passed(doc, "paused oldWorldReadable newWritesPreserved reconciled login roleChange purchase tasks mail "
                "assets settlement replay nextRound", "T34")
    ev.proof(doc.get("reconciliation"), "T34 reconciliation")
    require(ev.files[doc["reconciliation"]] != backup_sha256, "T34: expected separate reconciliation")
    before = doc.get("before", {})
    after = doc.get("after", {})
    for name in ("confirmed", "awards", "pending", "queue"):
        require(keys(before.get(name), f"T34 before {name}") == keys(after.get(name), f"T34 after {name}"),
                f"T34: lost or replayed {name}")
    require(text(doc.get("lastConfirmed"), "T34 checkpoint") in before["confirmed"], "T34: missing checkpoint")
    unresolved = set(before["pending"]) | set(before["queue"])
    require(not set(before["confirmed"]).intersection(before["pending"]), "T34: pending order already confirmed")
    require(keys(doc.get("quarantined"), "T34 quarantine") == unresolved, "T34: unexplained pending entries")
    if unresolved:
        ev.proof(doc.get("pendingReview"), "T34 pending review")


def compatibility(ev, freeze, root):
    table = ev.rows(ev.index.get("compatibility"), "组合")
    require(COMPAT <= table.keys(), f"H04: missing compatibility rows {sorted(COMPAT - table.keys())}")
    for name, row in table.items():
        require(row.get("上游摘要") == freeze and row.get("结果") == "通过"
                and all(row.get(f) for f in ("重点", "下游版本", "预设", "环境", "期望", "复核")),
                f"H04: incomplete compatibility row {name}")
        if name in PROFILES:
            require(row["预设"] == name and row["重点"] == "T33", f"T33: wrong profile {name}")
        if name == "旧组合恢复":
            require(row["重点"] == "T34", "T34: missing compatibility review")
        ev.proof(row.get("证据"), f"H04 compatibility {name}")
    today = datetime.now(timezone.utc).date()
    policy = read_file(root, "scripts/role_edges.json", "G03")
    pinned(policy, ev.index.get("rolePolicySha256"), "G03 role policy")
    errors, _ = role_boundaries.compare(set(), decode(policy, "G03"), today)
    if errors:
        raise ValueError("G03: " + sorted(errors)[0])
    extras = ev.index.get("exceptions")
    require(isinstance(extras, list), "H04: missing exception register")
    for item in extras:
        for field in ("owner", "removalTest", "expires"):
            text(item.get(field), f"H04 exception {field}")
        require(date.fromisoformat(item["expires"]) > today, "H04: expired exception")
        ev.proof(item.get("evidence"), "H04 exception")


def review(folder, pair, package, index_sha256, backup_sha256, index="evidence/release-review.json"):
    ev = Evidence(package, index, index_sha256)
    modules, inputs, outputs = candidate_inputs(folder, pair, ev.index)
    tasks = ledgers(ev, modules)
    freeze = upstream(ev, modules, inputs, outputs)
    docs = records(ev, tasks, freeze)
    check_h(ev, docs)
    sessions(ev, docs["T33"])
    recovery(ev, docs["T34"], backup_sha256)
    compatibility(ev, freeze, folder / "workspace")
    for name in ev.files.keys() - ev.checked:
        ev.read(name, "H04 extra evidence")
    return {"combination": ev.combo, "checkedFiles": len(ev.checked), "release": "blocked"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("candidate", "pair", "package"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--index", default="evidence/release-review.json", help="Relative path inside the task package")
    parser.add_argument("--index-sha256", required=True, help="Independently recorded review index digest")
    parser.add_argument("--backup-sha256", required=True, help="Independently recorded backup index digest")
    args = parser.parse_args()
    try:
        print(json.dumps(review(args.candidate, args.pair, args.package, args.index_sha256, args.backup_sha256, args.index)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error, ET.ParseError,
            subprocess.CalledProcessError, BadZipFile) as exc:
        parser.error(f"Release blocked: {exc}")
