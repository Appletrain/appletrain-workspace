"""Run a T34 rehearsal in fresh directories under the isolated QA account.

Stage alongside pair.py, client.py, release.py, release_plan.py and build_order.py. No
request goes to a payment service. Never write to the previous or failed world.
"""
import argparse
from collections import Counter
import json
import math
import shutil
import time
from uuid import UUID
import xml.etree.ElementTree as ET
import zipfile

from client import name, require, root, setup
from pair import catalog, summary
from release import archive, restore, tree
from release_plan import compare, digest, save

SIDES = {"client": ("pair_one", "pair_two"), "server": ("server",)}
ACCOUNTS = {"pair_one", "pair_two"}
TASK = "habitrain_lottery.records.event.task_done"
PAYMENT = "habitrain_lottery.records.event.quest_payment"
SHOP_PAYMENT = "habitrain_lottery.records.event.shop_payment"
SUMMARY = "habitrain_lottery.records.player_summary"


def decode(text):
    def unique(pairs):
        data = dict(pairs)
        require(len(data) == len(pairs), "Duplicate JSON key")
        return data

    def invalid(_):
        raise ValueError("Invalid numeric literal")

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def real(path):
    require(path.absolute() == path.resolve(), "Linked or noncanonical path")
    return path


def read_json(path):
    return decode(real(path).read_bytes())


def same(a, b):
    """Python otherwise treats JSON true as 1, and 1.0 as 1."""
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def files(folder):
    require(real(folder).is_dir(), "Invalid source")
    result = {}
    for path in sorted(folder.rglob("*")):
        require(not path.is_symlink() and (path.is_file() or path.is_dir()), "Unsupported world entry")
        if path.is_file():
            result[path.relative_to(folder).as_posix()] = digest(path)
    return result


def payment_rows(record, buyer=None, *, no_shop=False):
    """The pair fixture has one completed task per actor and round."""
    earned, summary = {}, {}
    purchases, spent, expected = Counter(), Counter(), {}
    completed = Counter()
    for entry in record["events"]:
        if entry["type"] not in ("CUSTOM_EVENT", "ECON_SUMMARY"):
            continue
        text = decode(entry["textJson"])
        key = text.get("translate") if isinstance(text, dict) else None
        require((entry["type"] == "ECON_SUMMARY") == (key == SUMMARY), "Mislabeled summary")
        if key not in (TASK, PAYMENT, SHOP_PAYMENT, SUMMARY):
            continue
        row = text["with"]
        require(entry.get("hidden") is True and len(row) == (12 if key == SUMMARY else 2), "Invalid ledger event")
        owner = row[0]["text"]
        require(owner in ACCOUNTS and entry.get("actorName", owner) == owner, "Mismatched actor")
        if key == TASK:
            completed[owner] += 1
            continue
        coins = [int(v["text"]) for v in row[1:]]
        require(all(c >= 0 and str(c) == v["text"] for c, v in zip(coins, row[1:])), "Invalid amount")
        if key == PAYMENT:
            require(owner not in earned and coins[0] > 0, "Duplicate or invalid quest credit")
            earned[owner] = coins[0]
        elif key == SHOP_PAYMENT:
            require(coins[0] > 0, "Invalid shop receipt amount")
            purchases[owner] += 1
            spent[owner] += coins[0]
        else:
            require(owner not in summary and entry.get("actorName") == owner, "Duplicate or mismatched summary")
            require(coins[3] == 1, "Expected a single completed task")
            if no_shop:
                require(coins[7:9] == [0, 0], "Shop spending without purchase evidence")
            if buyer is not None:
                require(buyer in ACCOUNTS and coins[7:9] == ([1, 50] if owner == buyer else [0, 0])
                        and coins[4] == 50 and coins[9] == 0, "Unexpected shop buyer, price or debit")
            require(coins[0] == sum(coins[i] for i in (1, 2, 4, 5, 6)) and
                    coins[-1] == coins[0] - coins[8] - coins[9], "Ledger balance mismatch")
            summary[owner] = coins[4]
            expected[owner] = coins[7:9]
    require(all(expected.get(owner) == [purchases[owner], spent[owner]] for owner in ACCOUNTS),
            "Shop receipts do not match account summaries")
    require(completed == Counter(ACCOUNTS) and set(earned) == ACCOUNTS and earned == summary,
            "Missing task, receipt or account")
    return earned


def asset(path, kind):
    data = read_json(path)
    require(isinstance(data, dict), "Invalid asset file")
    if kind == "config/crates.json":
        require(data.get("pendingOpens") == {}, "Pending crate opening")
    elif kind == "cards/active_forces.json":
        require(data.get("factionForces") == data.get("selfSelectForces") == {}, "Unsettled card force")
    else:
        fields = ["rewardReceipts"]
        if kind == "players":
            require(all(data.get(k) == [] for k in ("pendingCrateDebits", "dailyTaskPending", "pendingRewardReceipts"))
                    and data.get("pendingCardUses") == {}, "Pending account operation must be held")
            require(type(data.get("greenApples")) is int and data["greenApples"] >= 0, "Invalid balance")
            fields += ["recentGrants", "paidShopPurchases", "dailyTaskClaims", "crateOpenHistory", "cancelledCrateOpens"]
        elif kind == "backpack/players":
            require(data.get("factionCardsPendingJoin") is False, "Backpack join unresolved")
        for field in fields:
            receipts = data.get(field)
            require(isinstance(receipts, list) and all(isinstance(x, str) and x.strip() for x in receipts)
                    and len(set(receipts)) == len(receipts), "Duplicate or malformed account receipt")
    stamp = None
    if kind in ("players", "titles/players"):
        stamp = data.pop("updatedAt", None)
        require(type(stamp) is int and stamp >= 0, "Invalid save timestamp")
    return data, stamp


def inventory(directory, manifest, ids, rows):
    """Include new fields by default. Retain all metadata only inside the private test directory."""
    players, assets, updates, backups = {}, {}, {}, {}
    for filename, sha in manifest.items():
        primary = filename.removesuffix(".bak")
        folder, _, basename = primary.rpartition("/")
        require(primary in manifest, "Orphan backup requires review")
        require(primary.split("/")[0] not in ("mail", "reward-deliveries", "faction-refunds"),
                "Unreviewed mail, delivery or refund must be held")
        if folder == "records/matches" or primary == "records/index.jsonl":
            if filename != primary:
                require(primary == "records/index.jsonl", "Alternate match requires review")
                previous = index_rows(directory / filename)
                require(same(previous, rows[:len(previous)]), "Conflicting fallback index")
                backups[filename] = sha
            continue
        if folder in ("players", "titles/players", "backpack/players"):
            require(basename in {uid + ".json" for uid in ids}, "Unexpected account")
            kind = folder
        elif primary in ("config/crates.json", "cards/active_forces.json"):
            kind = primary
        else:
            assets[filename] = sha
            continue
        data, stamp = asset(directory / filename, kind)
        if filename != primary:
            # A rotated fallback can be older than its primary. Recheck pending operations
            # above, and later allow rotation only to the same verified account contents.
            main, saved = asset(directory / primary, kind)
            require(stamp is None or stamp <= saved, "Fallback newer than primary")
            backups[filename] = {"sha256": sha, "matchesPrimary": same(main, data)}
        else:
            if stamp is not None:
                updates[filename] = stamp
            if kind == "players":
                players[basename.removesuffix(".json")] = data
            else:
                assets[filename] = data
    require(set(players) == ids, "Missing or extra account")
    return dict(players=players, assets=assets, updates=updates, backups=backups, pending=0, mail=0)


def index_rows(path):
    data = path.read_bytes()
    require(data.endswith(b"\n"), "Missing or incomplete index")
    return [decode(line) for line in data.splitlines()]


def ledger(world):
    require(real(world / "level.dat").is_file() and (world / "level.dat").stat().st_size, "No world metadata")
    directory = world / "habitrain_lottery"
    manifest = files(directory)
    records = directory / "records"
    matches, credits = {}, {}
    rows = index_rows(records / "index.jsonl")
    ids = {}
    last = 0
    for row in rows:
        key = str(UUID(row["matchId"]))
        require(key not in matches and key == row["matchId"], "Duplicate or malformed match ID")
        item = records / "matches" / (key + ".json")
        data = read_json(item)
        fields = ("matchId", "createdAt", "winningTeam", "playerCount", "winningTitleJson")
        require(same(row, {k: data[k] for k in fields if k in data}) and data.get("winningTeam")
                and type(data.get("createdAt")) is int and data["createdAt"] >= last
                and type(data.get("playerCount")) is int, "Index and match differ or are out of order")
        last = data["createdAt"]
        roster = {p["name"]: str(UUID(p["uuid"])) for p in data["players"]}
        require(set(roster) == ACCOUNTS and len(data["players"]) == data["playerCount"] == len(set(roster.values())) == 2
                and all(roster[p["name"]] == p["uuid"] for p in data["players"]), "Unexpected roster")
        require(not ids or roster == ids, "Unexpected account replacement")
        ids = roster
        matches[key] = digest(item)
        for actor, amount in payment_rows(data).items():
            credits[f"{key}/{ids[actor]}/quest"] = amount
    require(matches and {p.name for p in (records / "matches").iterdir()} == {k + ".json" for k in matches},
            "Orphan match")
    return dict(matches=matches, credits=credits, order=list(matches), **inventory(directory, manifest, set(ids.values()), rows))


def purchases(run, keys):
    require(len(set(keys)) == len(keys) == 2, "Expected two separate shop rounds")
    for n, (key, actor) in enumerate(zip(keys, ("pair_one", "pair_two")), 1):
        require(real(run / "server" / f"purchase{n}").read_text() == "doctor 1 50", "Missing purchase marker")
        record = read_json(run / "server/world/habitrain_lottery/records/matches" / (str(UUID(key)) + ".json"))
        require(record["matchId"] == key, "Mismatched purchase record")
        payment_rows(record, actor)
    return {"roleChanges": 2, "purchases": 2, "items": 2, "spent": 100}


def verify_tax_control(run, keys):
    require(len(set(keys)) == len(keys) == 2, "Expected two tax control rounds")
    for n, (key, doctor) in enumerate(zip(keys, ("pair_one", "pair_two")), 1):
        require(real(run / "server" / f"tax{n}").read_text() == "doctor 37 civilian 50", "Missing tax control")
        record = read_json(run / "server/world/habitrain_lottery/records/matches" / (str(UUID(key)) + ".json"))
        require(record["matchId"] == key, "Mismatched tax record")
        amounts = payment_rows(record, no_shop=True)
        require(amounts == {actor: 37 if actor == doctor else 50 for actor in ACCOUNTS}, "Wrong taxed task credit")
    return {"taxed": 2, "standard": 2, "credited": 174}


def check_purchases(run, proof, keys):
    if "purchases" in proof or any((run / "server" / f"purchase{n}").exists() for n in (1, 2)):
        actual = purchases(run, keys)
        require(same(proof.get("purchases"), actual), "Changed purchase results")
        return actual
    # Historical runs without the purchase probe are valid only if their records also have no purchases.
    for key in keys:
        record = read_json(run / "server/world/habitrain_lottery/records/matches" / (str(UUID(key)) + ".json"))
        require(record["matchId"] == key, "Mismatched purchase record")
        payment_rows(record, no_shop=True)
    return None


def check_pair(run, state, previous=()):
    proof = read_json(run / "summary.json")
    xml = real(run / "server/reports/pair.xml")
    cases = ET.parse(xml).findall(".//testcase")
    require(digest(xml) == proof["test"]["xml"] and len(cases) == 1
            and cases[0].get("name") == proof["test"]["name"] == "pairserver.play"
            and not any(x.tag in {"failure", "error", "skipped"} for x in cases[0]), "Invalid GameTest")
    for role in ("server", *ACCOUNTS):
        instance = run / role
        for marker in ("passed", "observed.txt", "declarations.txt", "initial", "changed", "restored",
                       "providers.txt", "rejoined", "replay1", "replay2"):
            real(instance / marker)
        inputs = read_json(instance / "inputs.json")
        require(same(proof[role], summary(run, "pair", role)) and same(inputs["mods"], files(instance / "mods")),
                "Stale inputs, result or changed mod")
    require(same(proof["catalog"], catalog(run)), "Stale pair evidence")
    keys = [real(run / "server" / ("match" + n)).read_text() for n in ("1", "2")]
    require(proof["catalog"]["replays"] == keys and len(set(keys)) == 2, "Replay mismatch")
    check_purchases(run, proof, keys)
    require(not set(previous).intersection(keys) and set(state["matches"]) == set(previous).union(keys)
            and state["order"][-2:] == keys,
            "Missing or replayed business key")
    return keys


def safe_tree(source, target):
    manifest = files(source)
    require(manifest and not real(target).exists() and not target.resolve().is_relative_to(source.resolve()),
            "Expected a new independent destination")
    shutil.copytree(source, target)
    compare(manifest, files(target), "World or installation copy")
    return manifest


def verify_backup(backup, expected):
    index = real(backup / "index.json")
    require(digest(index) == expected, "Untrusted T34 backup")
    data = read_json(index)
    require(same(data["schema"], 1) and digest(real(backup / "pair/files.json")) == data["pairSha256"]
            and digest(real(backup / "checkpoint.json")) == data["checkpointSha256"], "Stale backup")
    compare(data["world"], files(backup / "world"), "Backup world")
    compare(read_json(backup / "pair/files.json"), tree(backup / "pair"), "Backup install")
    require(same(read_json(backup / "checkpoint.json"), ledger(backup / "world")), "Stale backup checkpoint")
    return data


def backup_pair(label, source, upstream):
    start = time.monotonic()
    run = root / "pairs" / name(source)
    seed = run / "server/world"
    backup = real(root / "recovery" / name(label))
    stage = root / "recovery" / (label + "-stage")
    backup.mkdir(parents=True)
    stage.mkdir()
    state = ledger(seed)
    check_pair(run, state)
    # Recreate the initial, sanitized configuration. GameTest files are outside the saved installation.
    for side, roles in SIDES.items():
        setup(stage / side, upstream, [], server=side == "server")
        repeat = read_json(stage / side / "inputs.json")
        for role in roles:
            initial = read_json(run / role / "inputs.json")
            for key in ("config", "preset", "fixture", "java", "libraries"):
                require(repeat[key] == initial[key], f"Baseline {side} {key} changed")
            verify_installation(initial["mods"], repeat["mods"], run / role)
    archive(stage, backup / "pair")
    world = safe_tree(seed, backup / "world")
    save(backup / "checkpoint.json", state)
    index = backup / "index.json"
    save(index, {"schema": 1, "source": source, "world": world,
                 "pairSha256": digest(backup / "pair/files.json"),
                 "checkpointSha256": digest(backup / "checkpoint.json")})
    verify_backup(backup, digest(index))
    print(json.dumps({"backupSha256": digest(index), "backupSeconds": round(time.monotonic() - start, 3),
                      "matches": len(state["matches"]), "credits": len(state["credits"]), "files": len(world)}))


def verify_installation(actual, expected, instance):
    compare(actual, files(instance / "mods"), "Staged installation")
    compare(expected, {f: actual[f] for f in expected if f in actual}, "Installed baseline")
    extras = set(actual) - set(expected)
    ids = []
    for path in extras:
        file = instance / "mods" / name(path)
        with zipfile.ZipFile(file) as jar:
            ids.append(decode(jar.read("fabric.mod.json"))["id"])
    require(sorted(ids) == ["appletrain_pair_test", "fabric-gametest-api-v1"], "Unexpected installation extras")


def delta(before, after, subsequent):
    """Classify every change. Reject anything except recorded save metadata and exactly two new rounds."""
    for kind in ("players", "assets"):
        require(same(before[kind], after[kind]), f"Changed {kind} require independent review")
    for kind in ("matches", "credits"):
        require(all(after[kind].get(k) == v for k, v in before[kind].items()), f"Changed prior {kind}")
    require(len(subsequent) == len(set(subsequent)) == 2 and after["order"] == before["order"] + list(subsequent),
            "Unexpected delta")
    updates = before["updates"]
    require(updates.keys() == after["updates"].keys() and all(after["updates"][p] >= t for p, t in updates.items()),
            "Save timestamp missing or reversed")
    rotated = []
    require(before["backups"].keys() <= after["backups"].keys(), "Missing fallback")
    for filename, value in after["backups"].items():
        if value != before["backups"].get(filename):
            require(filename == "records/index.jsonl.bak" or value["matchesPrimary"],
                    "Unexplained fallback change requires review")
            rotated.append(filename)
    return {"timestampChanges": {p: [t, after["updates"][p]] for p, t in updates.items() if after["updates"][p] != t},
            "backupRotations": sorted(rotated)}


def merged_state(before, after):
    return dict(before, **{k: after[k] for k in ("matches", "credits", "order")})


def merge_records(backup_state, source, target, subsequent):
    """Append verified test records only. Never copy credits into accounts or dispatch a delivery."""
    before = ledger(target)
    require(same(backup_state, before), "Restored baseline mismatch")
    after = ledger(source)
    delta(before, after, subsequent)
    old = target / "habitrain_lottery/records"
    new = source / "habitrain_lottery/records"
    added = (new / "index.jsonl").read_bytes().splitlines(keepends=True)[-2:]
    # This is a new copy. Keep the old raw index and every existing match file byte-for-byte.
    index = old / "index.jsonl"
    require(index.stat().st_nlink == 1, "Refuse to append to a shared index")
    with index.open("ab") as output:
        for key, row in zip(subsequent, added):
            filename = "matches/" + str(UUID(key)) + ".json"
            with (old / filename).open("xb") as record:
                record.write((new / filename).read_bytes())
            output.write(row)
    result = ledger(target)
    require(same(merged_state(before, after), result), "Reconciled business keys mismatch")
    return result


def reconciliation(folder, expected, loaded, failed=None, source_hash=None, changes=None):
    seed = read_json(folder / "recovery.json")
    require(seed["backupSha256"] == expected and seed["failed"] == failed and seed["failedFiles"] == source_hash
            and same(seed["loaded"], loaded) and same(seed["recoveryChanges"], changes), "Changed recovery inputs")
    seconds = seed["restoreSeconds"]
    require(type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0, "Invalid recovery duration")
    state = ledger(folder / "server/world")
    keys = check_pair(folder, state, loaded["matches"])
    return {"backupSha256": expected, "prior": sorted(loaded["matches"]), "added": keys, "ledger": state,
            "restoreSeconds": seconds, "failed": failed, "changes": delta(loaded, state, keys),
            "recoveryChanges": changes}


def verify_failed(previous, expected, baseline):
    """Derive the failed run from its physical evidence and independently pinned baseline."""
    report = reconciliation(previous, expected, baseline)
    require(same(report, read_json(previous / "reconciled.json")), "Failed run not reconciled or has changed")
    return report


def load_seed(folder, label, expected, failed=None):
    start = time.monotonic()
    backup = root / "recovery" / name(label)
    info = verify_backup(backup, expected)
    state = read_json(backup / "checkpoint.json")
    target = real(folder / "server/world")
    require(not target.exists() and not (folder / "recovery.json").exists(), "Use a new run")
    source_hash = changes = None
    if failed:
        previous = root / "pairs" / name(failed)
        source = previous / "server/world"
        source_hash = files(source)
        report = verify_failed(previous, expected, state)
        changes = report["changes"]
        restore(backup / "pair", real(folder / "restored"), manifest_sha256=info["pairSha256"])
    safe_tree(backup / "world", target)
    if failed:
        state = merge_records(state, source, target, report["added"])
        compare(source_hash, files(source), "Failed world must be retained")
    save(folder / "recovery.json", {"backupSha256": expected, "failed": failed, "loaded": state,
                                   "restoreSeconds": round(time.monotonic() - start, 3),
                                   "failedFiles": source_hash, "recoveryChanges": changes})
    return sorted(state["matches"])


def apply_restore(folder, instance, side, extras):
    """Only replace the otherwise unused installation in this freshly created run."""
    require(side in SIDES and instance in (folder / role for role in SIDES[side]), "Wrong target")
    original = folder / "restored" / side
    inputs = read_json(instance / "inputs.json")
    baseline = files(original / "mods")
    verify_installation(inputs["mods"], baseline, instance)
    require(len(extras) == len(set(extras)) and {name(e) for e in extras} == set(inputs["mods"]) - baseline.keys(),
            "Incorrect verification overlays")
    compare(inputs["config"], files(instance / "config"), "Changed preflight config")
    compare(inputs["config"], files(original / "config"), "Unexpected recovery preset")
    require(all(not real(instance / (s + "-initial")).exists() for s in ("mods", "config")), "Repeated restore")
    for section in ("mods", "config"):
        initial = instance / (section + "-initial")
        (instance / section).rename(initial)
        safe_tree(original / section, instance / section)
    for extra in extras:
        src = instance / "mods-initial" / name(extra)
        target = instance / "mods" / extra
        require(src.is_file() and not target.exists(), "Unexpected test overlay")
        shutil.copyfile(src, target)
    compare(inputs["mods"], files(instance / "mods"), "Restored preflight")


def verify_run(folder, label, expected):
    """Rebuild the report from the pinned backup and the retained run, without writing either."""
    seed = read_json(folder / "recovery.json")
    backup = root / "recovery" / name(label)
    info = verify_backup(backup, expected)
    loaded = read_json(backup / "checkpoint.json")
    failed = seed["failed"]
    source_hash = changes = None
    if failed is not None:
        previous = root / "pairs" / name(failed)
        source_hash = files(previous / "server/world")
        report = verify_failed(previous, expected, loaded)
        changes = report["changes"]
        loaded = merged_state(loaded, report["ledger"])
        restored = folder / "restored"
        require(digest(real(restored / "files.json")) == info["pairSha256"], "Changed restore manifest")
        compare(read_json(backup / "pair/files.json"), tree(restored), "Restored installation")
        for side, roles in SIDES.items():
            expected_files = files(restored / side / "mods")
            for role in roles:
                instance = folder / role
                inputs = read_json(instance / "inputs.json")
                verify_installation(inputs["mods"], expected_files, instance)
                compare(files(restored / side / "config"), inputs["config"], "Restored config")
                compare(inputs["config"], files(instance / "config-initial"), "Original config")
                compare(inputs["mods"], files(instance / "mods-initial"), "Original mods")
    return reconciliation(folder, expected, loaded, failed, source_hash, changes)


def finish(folder, label, expected):
    result = verify_run(folder, label, expected)
    save(folder / "reconciled.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", type=name)
    parser.add_argument("source", type=name)
    parser.add_argument("upstream")
    args = parser.parse_args()
    backup_pair(args.label, args.source, args.upstream)
