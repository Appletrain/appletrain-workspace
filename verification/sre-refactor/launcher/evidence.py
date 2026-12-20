"""Verify completed QA runs in place. Export aggregates and build fingerprints only."""
import argparse
from collections import Counter
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET

from client import digest, name, require, root

SUITES = {"challengeserver.challenge": "challenge", "pairserver.play": "pair",
          "shopserver.shop": "shop", "reverseserver.legacyserver": "reverse", "viewserver.checkviews": "views"}
OBSERVER = ("clean marked expired again extended refreshed veto won cast leave rejoined lost death dead "
            "swap_marked swap_lost swap_clean target_marked target_away target_back "
            "world_marked world_away world_back world_clean").split()
MIXED = ["clean", "mixed_cast", *OBSERVER[1:]]
SUPPORT = ("g_initial g_cast g_bound g_cancelled g_spent g_timed g_expired g_other_hit g_target_changed g_owner_changed "
           "g_target_dead g_owner_dead g_owner_leave g_rejoined g_reverse_target_leave g_reverse_rejoined g_clean").split()


def read(path):
    return json.loads(path.read_bytes())


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inputs(path, groups):
    data = read(path / "inputs.json")
    staged = {p.name: digest(p) for p in (path / "mods").glob("*.jar")}
    require(staged == data["mods"] and staged, "Staged mods differ")
    require(data["preset"] in {"CLASSIC", "PRODUCTION_V5"}, "Unknown preset")
    require(re.fullmatch(r'openjdk version "[0-9.+a-zA-Z-]+" [0-9-]+( LTS)?', data["java"]), "Unknown runtime")
    result = {"preset": data["preset"], "java": data["java"], "fixture": data["fixture"]}
    for field in ("config", "mods", "libraries"):
        values = data[field]
        require(values and all(re.fullmatch(r"[\w+.()@ /-]+", key) and ".." not in key and not key.startswith("/")
                               and re.fullmatch("[0-9a-f]{64}", value) for key, value in values.items()), field)
        key = fingerprint(values)
        groups[key] = values
        result[field] = key
    return result


def challenge(path):
    """Do not copy free-form server/client text, player identifiers or chat."""
    text = (path / "observed.txt").read_text()
    steps = re.findall(r"^step=([a-z0-9_]{1,32}) ", text, re.M)
    require(steps and len(set(steps)) == len(steps), "Duplicate or missing checkpoint")
    result = {"steps": steps, "sha256": digest(path / "observed.txt")}
    for tag in ("wire", "sent"):
        frames = re.findall(r"^" + tag + r"=(probe_[abz]:\w+|null) rev=\d+ snap=(\d+)$", text, re.M)
        if frames:
            result[tag] = dict(Counter(slot for slot, _ in frames))
            result["snapshots"] = len({n for _, n in frames if n != "0"})
    result["acceptedFrames"] = len(re.findall(r"^packet=probe_[abz]:progress owner=true removed=false ", text, re.M))
    result["reconnects"] = len(re.findall(r"^disconnectedClean=true ticks=\d+$", text, re.M))
    result["transitions"] = [line for line in text.splitlines() if line.startswith(("armed=", "disconnectDeath "))]
    for event in ("offlineTravel", "earlyRejoin"):
        result[event] = [int(n) for n in re.findall(r"^" + event + r"=true remaining=(\d+)$", text, re.M)]
    deaths = [line for line in text.splitlines() if line.startswith("disconnectDeath ")]
    if deaths:
        result["disconnects"] = []
        for number, line in enumerate(deaths, 1):
            match = re.fullmatch(rf"disconnectDeath main=true number={number} victim=true step=([a-z_]+)", line)
            require(match, "Unexpected thread, participant or disconnect number")
            result["disconnects"].append(match[1])
    result["checkTimes"] = [int(t) for t in re.findall(r"^t=(\d+) ", text, re.M)]
    result["offers"] = [{"provider": provider, "id": offer, "price": int(price), "paid": int(old) - int(new)}
                        for provider, offer, price, old, new in re.findall(
                            r"^buy=(probe_[abz]:watch)/(\w+) price=(\d+) balance=(\d+)->(\d+)$", text, re.M)]
    result["order"] = re.findall(r"^order=(server|client|common) (probe_[abz](?:,probe_[abz])?)$", text, re.M)
    result["events"] = dict(Counter(re.findall(r"^feedback=((?:bound|triggered)[.](?:owner|target))$", text, re.M)))
    result["hud"] = []
    result["gameplayFrames"] = []
    result["markFrames"] = []
    for line in text.splitlines():
        if line.startswith("readyFrames="):
            ready = re.fullmatch(r"readyFrames=(\d+) role=(\d+) world=(\d+) hidden=(?:true|false) "
                                 r"noRender=(?:true|false) screen=(?:true|false) ticks=(\d+)", line)
            require(ready and int(ready[1]) >= 3 and int(ready[2]) <= int(ready[1]) and int(ready[4]) <= 300,
                    "No gameplay frames before mark")
            result["gameplayFrames"].append({"frames": int(ready[1]), "owner": int(ready[2]), "ticks": int(ready[4])})
        if line.startswith("frames="):
            fields = re.fullmatch(r"frames=(\d+) role=(\d+) bound=(\d+) visible=(\d+) draws=(\d+) "
                                  r"timers=(\d+) first=(\d+) last=(\d+) ticks=(\d+)", line)
            require(fields, "Malformed HUD frame counts")
            frames, role, bound, visible, draws, timers, start, end, ticks = map(int, fields.groups())
            require(frames >= role >= bound >= visible >= draws >= timers >= 2 and start > end > 0 and ticks <= 50,
                    "Invalid HUD frame counts")
            result["markFrames"].append({"frames": frames, "visible": visible, "progress": draws, "timers": timers,
                                         "firstTicks": start, "lastTicks": end, "waitTicks": ticks})
        if not line.startswith("hud="):
            continue
        match = re.fullmatch(r"hud=(marked|swap_marked) progress=1 seconds=([1-5])->([1-4])", line)
        require(match and int(match[2]) > int(match[3]), "Invalid HUD countdown")
        result["hud"].append({"step": match[1], "first": int(match[2]), "last": int(match[3])})
    return result


def marker(path):
    require(path.absolute() == path.resolve() and path.is_file(), "Missing or linked marker " + path.name)
    return path


def support_offline(path):
    """Keep only the two measured disconnect intervals, never arbitrary observations."""
    prefixes = ("step=g_owner_leave ", "step=g_reverse_target_leave ", "step=g_rejoined ",
                "step=g_reverse_rejoined ", "step=g_clean ", "armed=", "disconnectDeath ",
                "departed=", "ownerOffline=", "emptyTicks=")
    events = [line for line in marker(path).read_text().splitlines() if line.startswith(prefixes)]
    require(len(events) == 14, "Missing or repeated offline observations")

    def numbers(pattern):
        match = re.fullmatch(pattern, events.pop(0))
        require(match, "Unexpected offline event or order")
        return tuple(map(int, match.groups()))

    windows = []
    previous = -1
    for n, (step, back) in enumerate((("g_owner_leave", "g_rejoined"),
                                      ("g_reverse_target_leave", "g_reverse_rejoined")), 1):
        leave, = numbers(rf"step={step} t=(\d+)")
        numbers(f"armed={step}")
        numbers(f"disconnectDeath main=true number={n} victim=true step={step}")
        pre, elapsed, post = numbers(rf"departed={n} pre=(\d+) elapsed=(\d+) post=(\d+)")
        offline, deadline = numbers(r"ownerOffline=true t=(\d+) deadline=(\d+)")
        rejoin, = numbers(rf"step={back} t=(\d+)")
        require(pre in (n - 1, n) and elapsed == 5 and post == n and deadline == offline
                and previous < leave and leave + elapsed <= offline < rejoin < leave + 80,
                "Invalid disconnect interval or expired support")
        windows.append(dict(leave=leave, pre=pre, elapsed=elapsed, post=post, offline=offline, rejoin=rejoin))
        previous = rejoin
    clean, = numbers(r"step=g_clean t=(\d+)")
    quiet, = numbers(r"emptyTicks=(\d+)")
    require(clean > previous and quiet == 40, "Missing support shutdown interval")
    return dict(windows=windows, clean=clean, emptyTicks=quiet)


def discovery(result):
    """Fabric discovery can differ from the order in which the host commits role state."""
    variant = result["variant"]
    observer = "probe_z" if variant == "both_late" else "probe_a"
    found = "probe_a,probe_b" if variant == "both_ab" else "probe_b," + observer
    committed = ",".join(sorted((observer, "probe_b")))
    for side in ("server", "pair_one", "pair_two"):
        expected = [("server", found), ("common", committed)] if side == "server" else [("client", found)]
        order = [tuple(item) for item in result[side]["challenge"]["order"]]
        require(order == (expected if variant.startswith("both_") else []), "Incorrect discovery or state order")


def replay_clocks(server, legacy):
    def tick(key):
        file = marker(server / key)
        require(1 <= file.stat().st_size <= 19, "Invalid playback anchor length")
        raw = file.read_bytes()
        require(re.fullmatch(rb"0|[1-9][0-9]{0,18}", raw) and int(raw) <= (1 << 63) - 1,
                "Malformed playback anchor")
        return int(raw)

    previous, start, first, second = map(tick, ("anchor-prior", "anchor-start", "anchor1", "anchor2"))
    require(start < first < second, "Invalid publication order")
    require(not legacy or start > previous, "Old binary started before clock catch-up")
    return {"previous": previous, "start": start, "first": first, "second": second,
            "earlierFirstAnchor": first < previous, "legacyWaitEnabled": legacy}


def recovery_timing(path, restore_seconds=0):
    keys = ("seeded", "listening", "joined", "catalog", "vote", "first", "second", "reconciled")

    def milestones(items):
        require(len(items) == len(keys), "Missing or repeated recovery milestone")
        return dict(items)

    marks = json.loads(marker(path / "timing.json").read_bytes(), object_pairs_hook=milestones)
    require(isinstance(marks, dict) and marks.keys() == set(keys), "Missing recovery milestone")
    times = [marks[key] for key in keys]
    require(all(type(t) in (int, float) and math.isfinite(t) and t >= 0 for t in times)
            and times == sorted(times) and times[-1] > times[0], "Invalid recovery timeline")
    # load_seed saves its inner measurement to three decimals before returning to the launcher.
    require(type(restore_seconds) in (int, float) and 0 <= restore_seconds <= round(marks["seeded"], 3),
            "Restore duration exceeds seed time")
    return {key: round(marks[key], 3) for key in keys}


def recovery(path, seed, backup_sha256):
    from recovery import read_json, same, verify_run

    report = verify_run(path, seed, backup_sha256)
    require(same(report, read_json(path / "reconciled.json")), "Reconciliation mismatch")
    state = report["ledger"]
    clocks = replay_clocks(path / "server", report["failed"] is not None)
    if report["failed"] is not None:
        # verify_run has already rechecked the referenced candidate's original ledger and report.
        previous = path.parent / name(report["failed"])
        recovery_timing(previous, read_json(previous / "reconciled.json")["restoreSeconds"])
        prior = replay_clocks(previous / "server", False)
        require(prior["previous"] == clocks["previous"], "Restored board does not match candidate baseline")
    return {"backupSha256": report["backupSha256"], "restoreSeconds": report["restoreSeconds"],
            "playbackTicks": clocks, "elapsedSeconds": recovery_timing(path, report["restoreSeconds"]),
            "prior": len(report["prior"]), "added": len(report["added"]), "matches": len(state["matches"]),
            "credits": len(state["credits"]), "credited": sum(state["credits"].values()),
            "pending": state["pending"], "mail": state["mail"], "restored": bool(report["failed"])}


def has_recovery(path, report):
    # Unseeded pair tests also write anchor1/anchor2 and server/restored.
    traces = ("recovery.json", "reconciled.json", "timing.json", "restored", "server/anchor-prior",
              "server/anchor-start", "server/purchase1", "server/purchase2",
              "pair_one/prior-board", "pair_two/prior-board", "server/mods-initial", "server/config-initial")
    return "purchases" in report or any(p.exists() or p.is_symlink() for p in (path / t for t in traces))


def pair(path, groups, *, seed=None, backup_sha256=None, require_hud=False, require_offline=False):
    from pair import catalog, summary

    report = read(path / "summary.json")
    recovering = has_recovery(path, report)
    if recovering:
        require(seed and backup_sha256 and re.fullmatch(r"[0-9a-f]{64}", backup_sha256),
                "T34 export requires --seed and an independently held --backup-sha256")
    xml = path / "server/reports/pair.xml"
    tests = ET.parse(xml).findall(".//testcase")
    require(digest(xml) == report["test"]["xml"] and len(tests) == 1 and
            not any(x.tag in {"failure", "error", "skipped"} for x in tests[0]), "Changed or failed XML")
    result = {"test": name(tests[0].get("name")), "variant": name(report["test"]["variant"]),
              "xml": digest(xml), "summary": digest(path / "summary.json")}
    require(report["test"]["name"] == result["test"], "Test mismatch")
    suite = SUITES[result["test"]]
    require(not recovering or suite == "pair", "Unexpected T34 evidence outside pair test")
    sides = ["server", "pair_one"]
    if (path / "pair_two").is_dir():
        sides.append("pair_two")
    require(("pair_two" in report) == ("pair_two" in sides), "Missing peer report or folder")
    require(suite not in {"views", "challenge", "pair"} or len(sides) == 3, "Missing second client")
    for side in sides:
        folder = path / side
        require(report[side] == summary(path, suite, side), "Missing or changed evidence on " + side)
        result[side] = {"inputs": inputs(folder, groups)}
        if "views" in report[side]:
            result[side]["verifiedViews"] = len(set(report[side]["views"]))
        if suite == "challenge":
            require(report[side].get("observed"), "No challenge observations on " + side)
            result[side]["challenge"] = challenge(folder)
    if suite == "challenge":
        require(result["variant"] in {"f", "f_return", "g", "both_ab", "both_ba", "both_late"}, "Unknown challenge")
        steps = {"f": OBSERVER, "f_return": OBSERVER, "g": SUPPORT}.get(result["variant"], MIXED)
        require(all(result[s]["challenge"]["steps"] == steps for s in sides), "Missing challenge checkpoint")
        discovery(result)
        if require_offline and result["variant"] == "g":
            result["server"]["challenge"]["offline"] = support_offline(path / "server/observed.txt")
        if require_hud:
            wanted = [[], [], []] if result["variant"] == "g" else [[], ["marked"], ["swap_marked"]]
            actual = [[event["step"] for event in result[s]["challenge"]["hud"]] for s in sides]
            require(actual == wanted, "Missing or misplaced HUD observation")
            for side, steps_for_side in zip(sides, wanted):
                probe = result[side]["challenge"]
                ready = probe["gameplayFrames"]
                require(len(ready) == len(probe["markFrames"]) == len(steps_for_side), "Missing HUD frame counts")
                if ready:
                    require(ready[0]["owner"] >= 3 if side == "pair_one" else ready[0]["owner"] == 0,
                            "Wrong HUD owner at first cast")
                    frame, hud = probe["markFrames"][0], probe["hud"][0]
                    require(all((frame[key + "Ticks"] + 19) // 20 == hud[key] for key in ("first", "last")),
                            "HUD seconds differ from rendered ticks")
        expected = ["g_owner_leave", "g_reverse_target_leave"] if result["variant"] == "g" else ["leave"]
        require(result["server"]["challenge"].get("disconnects") == expected, "Wrong disconnect sequence")
        server = result["server"]["challenge"]
        require(server.pop("transitions") == [line for n, step in enumerate(expected, 1) for line in
                (f"armed={step}", f"disconnectDeath main=true number={n} victim=true step={step}")],
                "Missing or misplaced disconnect barrier")
        if result["variant"] == "f_return":
            away, back = server["offlineTravel"], server["earlyRejoin"]
            require(len(away) == len(back) == 1 and 0 < back[0] < away[0] <= 150,
                    "Missing target travel or early rejoin")
        for who in sides[1:]:
            require(not result[who]["challenge"].pop("transitions"), "Client reported server-only event")
        require([result[s]["challenge"]["reconnects"] for s in sides] == [0, len(expected), 0], "Wrong reconnect count")
    if suite == "pair":
        actual = catalog(path)
        require(report["catalog"] == actual, "Stale catalog")
        require(actual["replays"] == [(path / "server" / f"match{i}").read_text() for i in (1, 2)], "Wrong replay")
        result["catalog"] = {"providers": len(actual["providers"]), "declarations": actual["declaration_rows"],
                             "replayCount": len(set(actual["replays"])), "human": False,
                             "revisions": len(set(actual["snapshots"].values())),
                             "clientsIgnoringPriorBoard": sum((path / side / "prior-board").is_file()
                                                              for side in sides[1:])}
        taxed = result["variant"] == "tax_control"
        require(taxed == any((path / "server" / f"tax{i}").exists() for i in (1, 2))
                and not (taxed and recovering), "Unexpected tax control")
        if taxed:
            from recovery import verify_tax_control
            result["taxControl"] = verify_tax_control(path, actual["replays"])
        if recovering:
            result["recovery"] = recovery(path, seed, backup_sha256)
            from recovery import check_purchases
            checked = check_purchases(path, report, actual["replays"])
            if checked:
                result["purchases"] = checked
    return result


def dedicated(path, groups):
    report = read(path / "summary.json")
    require(not report["errors"] and not report["invalid"] and report["roles"] > 0, "Dedicated failed")
    require(report["registry"] == digest(path / "logs/sre-role-registry-report.json"), "Registry changed")
    require(report["inputs"] == read(path / "inputs.json"), "Inputs do not match")
    return {**{k: report[k] for k in ("roles", "probes", "registry", "index", "invalid", "errors")},
            "inputs": inputs(path, groups)}


def solo(path, groups):
    marker, = [p for p in (path / x for x in ("vote-cycle.txt", "world-cycle.txt", "round.txt")) if p.exists()]
    require(marker.read_text().startswith("PASS"), "No client PASS")
    result = {"inputs": inputs(path, groups), "report": marker.name, "status": "PASS", "sha256": digest(marker)}
    if marker.name == "round.txt":
        from closeout_checks import client_result

        require(inputs(path.with_name(path.name + "-host"), groups) == result["inputs"], "Loopback input mismatch")
        stats = client_result((path / "out.log").read_text(errors="replace"), result["inputs"]["preset"])
        stats["replayCount"] = len(set(stats.pop("replays")))
        result["round"] = stats
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=name)
    parser.add_argument("--pairs", nargs="+", default=[], type=name)
    parser.add_argument("--dedicated", nargs="+", default=[], type=name)
    parser.add_argument("--solo", nargs="+", default=[], type=name)
    parser.add_argument("--require-hud", action="store_true", help="Check observer draw calls on both owners")
    parser.add_argument("--require-offline", action="store_true", help="Check both support disconnect timelines")
    parser.add_argument("--seed", type=name, help="Backup label for all T34 pairs in this export")
    parser.add_argument("--backup-sha256", type=str.lower, help="Independently retained T34 index SHA-256")
    args = parser.parse_args()
    require((args.seed is None and args.backup_sha256 is None)
            or (args.seed and args.backup_sha256 and re.fullmatch(r"[0-9a-f]{64}", args.backup_sha256)),
            "Expected --seed and a 64-digit --backup-sha256 together")
    groups, runs = {}, {}
    for parent, labels, function in (("pairs", args.pairs, pair), ("dedicated", args.dedicated, dedicated),
                                     ("solo", args.solo, solo)):
        for label in labels:
            require(label not in runs, "Duplicate label")
            options = (dict(seed=args.seed, backup_sha256=args.backup_sha256, require_hud=args.require_hud,
                            require_offline=args.require_offline)
                       if parent == "pairs" else {})
            runs[label] = function(root / parent / label, groups, **options)
    require(runs, "No completed runs specified")
    require(not args.require_offline or any(result.get("test") == "challengeserver.challenge"
            and result["variant"] == "g" for result in runs.values()), "No support challenge for offline check")
    require(not args.require_hud or any(result.get("test") == "challengeserver.challenge"
            and result["variant"] != "g" for result in runs.values()), "No observer challenge for HUD check")
    require(args.seed is None or any("recovery" in result for result in runs.values()),
            "No T34 run found for supplied backup")
    with (root / name(args.output + ".json")).open("x") as stream:
        json.dump({"inputs": groups, "runs": runs}, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(len(runs), "runs,", len(groups), "unique input sets")


if __name__ == "__main__":
    main()
