"""Match the in-place QA evidence to an independently prepared set of launch inputs."""
import argparse
import json
from pathlib import Path
import re

from client import digest, name, require, root
from evidence import discovery, fingerprint, marker


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "Duplicate key")
    return dict(pairs)


def load(path, expected):
    require(re.fullmatch("[0-9a-f]{64}", expected) and digest(marker(path)) == expected,
            "Unexpected input or evidence digest")
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def compare(evidence, plan):
    """The digest covers the fixture, JVM, preset, libraries, config and every staged JAR."""
    groups, runs = evidence["inputs"], evidence["runs"]
    require(plan and runs.keys() == plan.keys(), "Different run set")
    used = set()
    checked = 0
    for label, expected in plan.items():
        run = runs[label]
        actual = {side: run[side]["inputs"] for side in ("server", "pair_one", "pair_two") if side in run}
        if "inputs" in run:
            require(not actual, "Ambiguous evidence")
            actual = {"single": run["inputs"]}
        require(actual and expected.keys() == actual.keys(), "Unexpected peer set")
        for side, info in actual.items():
            require(expected[side] == fingerprint(info), "Inputs differ for " + label + " " + side)
            for field in ("mods", "config", "libraries"):
                key = info[field]
                require(key in groups and key == fingerprint(groups[key]), "Changed input group")
                used.add(key)
            checked += 1
    require(used == groups.keys(), "Unreferenced input group")
    return checked


def verify_discovery(report, labels):
    """AB and BA can have the same installed files. Bind each order to a distinct run in each preset."""
    runs = report["runs"]
    require(len(labels) == len(set(labels)) == 6 and set(labels) == {
        label for label, run in runs.items() if run.get("test") == "challengeserver.challenge"
        and run["variant"].startswith("both_")}, "Expected all six discovery runs")
    for i, label in enumerate(labels):
        run = runs[label]
        profile = "CLASSIC" if i < 3 else "PRODUCTION_V5"
        require(run["variant"] == ("both_ab", "both_ba", "both_late")[i % 3]
                and all(run[s]["inputs"]["preset"] == profile for s in ("server", "pair_one", "pair_two")),
                "Wrong challenge order or preset for " + label)
        discovery(run)


def verify_recovery(report, labels, backup, pairs):
    """Bind the two rehearsals and two tax controls to their independently pinned launch labels."""
    require(len(labels) == len(set(labels)) == 4 and set(labels) <= report["runs"].keys(),
            "Expected four distinct recovery and tax labels")
    require(re.fullmatch("[0-9a-f]{64}", backup), "Invalid baseline digest")
    candidate, rollback, new_tax, old_tax = labels
    runs = report["runs"]
    for primary, control in ((candidate, new_tax), (rollback, old_tax)):
        trial = runs[primary]
        tax = runs[control]
        restored = primary == rollback
        require(all(trial[s]["inputs"] == tax[s]["inputs"] for s in ("server", "pair_one", "pair_two")),
                "Tax control ran on different inputs")
        require("taxControl" not in trial and "recovery" in trial and "purchases" in trial
                and "taxControl" in tax and "recovery" not in tax and "purchases" not in tax
                and tax["variant"] == "tax_control" and trial["variant"] != "tax_control", "Swapped rehearsal labels")
        require(tax["taxControl"] == dict(taxed=2, standard=2, credited=174)
                and trial["purchases"] == dict(roleChanges=2, purchases=2, items=2, spent=100),
                "Tax or purchase control changed")
        record = trial["recovery"]
        count = 6 if restored else 4
        require(record["backupSha256"] == backup and record["restored"] is restored
                and [record[k] for k in ("prior", "added", "matches", "credits", "credited", "pending", "mail")]
                == [count - 2, 2, count, 2 * count, 100 * count, 0, 0], "Recovery baseline or receipts changed")
        for file in ("recovery.json", "reconciled.json"):
            saved = json.loads(marker(pairs / name(primary) / file).read_bytes(), object_pairs_hook=unique)
            require(saved["backupSha256"] == backup and saved["failed"] == (candidate if restored else None),
                    "Wrong recovery predecessor")
        ticks = record["playbackTicks"]
        require(ticks["start"] < ticks["first"] < ticks["second"] and ticks["legacyWaitEnabled"] is restored
                and ticks["earlierFirstAnchor"] is (not restored)
                and (ticks["previous"] < ticks["start"] if restored else ticks["first"] < ticks["previous"]),
                "Missing earlier replay or legacy wait control")
    require(runs[candidate]["recovery"]["playbackTicks"]["previous"]
            == runs[rollback]["recovery"]["playbackTicks"]["previous"], "Different prior replay")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--t34", nargs=4, type=name, metavar=("CANDIDATE", "ROLLBACK", "NEW_TAX", "OLD_TAX"))
    parser.add_argument("--backup-sha256")
    parser.add_argument("--g02", nargs=6, type=name,
                        metavar=("CLASSIC_AB", "CLASSIC_BA", "CLASSIC_BZ", "V5_AB", "V5_BA", "V5_BZ"))
    args = parser.parse_args()
    plan = load(args.plan, args.plan_sha256)
    report = load(args.report, args.report_sha256)
    checked = compare(report, plan)
    if args.g02:
        verify_discovery(report, args.g02)
        print("Verified six discovery labels, presets and state orders")
    require(bool(args.t34) == (args.backup_sha256 is not None), "Supply both --t34 and --backup-sha256")
    if args.t34:
        verify_recovery(report, args.t34, args.backup_sha256, root / "pairs")
        print("Verified recovery labels, purchases, tax controls and replay clocks")
    print("Verified", checked, "launch inputs across", len(plan), "runs")


if __name__ == "__main__":
    main()
