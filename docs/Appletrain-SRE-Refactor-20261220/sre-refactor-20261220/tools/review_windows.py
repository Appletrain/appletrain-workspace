"""Check the FR07 enrollment and describe sample timing without changing the budget verdict."""
import argparse
from collections import Counter
import csv
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from statistics import median
import sys

import plan
from progress import REGISTERED, check_plan, registered_inputs


EVIDENCE = plan.BASE / "evidence"


def enrollment(views):
    inputs = registered_inputs()
    root = plan.BASE.parents[2]
    for name, expected in inputs["drivers"].items():
        plan.require(views.run.digest(root / name) == expected, f"测量程序变化 {name}")
    plan.require(views.tree_hash(views.HERE / "views") == inputs["benchmark"]
                 and views.ISOLATION_BUDGET == inputs["budget"], "负载或预算变化")
    return inputs


def sample_stats(rows):
    samples = [(int(row["tick"]), int(row["mspt_ns"]), int(row["view_packets"])) for row in rows]
    plan.require(len(samples) == 6000 and all(i == n and ns > 0 and packets >= 0
                                            for n, (i, ns, packets) in enumerate(samples)), "采样丢失或乱序")
    ordered = sorted(samples, key=lambda row: (-row[1], row[0]))
    result = Counter(windows=1, samples=len(samples), withView=sum(p > 0 for _, _, p in samples))
    for count in (300, 60):
        selected = ordered[:count]
        result[f"slow{count}"] = count
        result[f"slow{count}FirstHalf"] = sum(i < 3000 for i, _, _ in selected)
        result[f"slow{count}WithView"] = sum(p > 0 for _, _, p in selected)
    # Nearest ranks 5700 and 5940, indexed from the slowest sample.
    return result, {"p95Ms": ordered[300][1], "p99Ms": ordered[60][1]}


def describe(trial, folder):
    counts, timings = {}, {}
    for window in trial["windows"]:
        size, number, version = (window[key] for key in ("players", "pair", "version"))
        raw = folder / f"{size}-{number}-{version}-none/ticks.csv"
        data = raw.read_bytes()
        plan.require(sha256(data).hexdigest() == window["digests"]["ticks.csv"], "原始时间序列变化")
        window_counts, durations = sample_stats(csv.DictReader(data.decode("ascii").splitlines()))
        counts.setdefault(str(size), {}).setdefault(version, Counter()).update(window_counts)
        timings[size, number, version] = durations
    order = {}
    for size in (20, 40):
        for metric in ("p95Ms", "p99Ms"):
            changes = []
            for n in range(1, 9):
                old, new = (timings[size, n, tag][metric] for tag in ("old", "new"))
                changes.append(Fraction(100 * (new - old), old))
            order.setdefault(str(size), {})[metric] = dict(oldFirstPct=float(median(changes[::2])),
                                                          newFirstPct=float(median(changes[1::2])))
    return {"trialTailCounts": counts, "trialStartOrder": order}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("performance", "old-manifest", "new-manifest", "out"):
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(plan.BASE.parents[2]))
    from verification.performance import views, view_budget, view_report
    inputs = enrollment(views)
    pins = {"old": args.old_manifest, "new": args.new_manifest}
    paths = {tag: args.performance / f"h03-{tag}" for tag in ("06", "07")}
    view_budget.shared_conditions(paths["06"], paths["07"])
    reports = {}
    for tag, path in paths.items():
        measured = view_report.read(path / "plan.json")
        check_plan(measured, inputs, tag)
        reports[tag] = view_report.report(path, pins)
        plan.require(reports[tag] == view_report.read(EVIDENCE / f"perf-fr07-{tag}.json"), "批次摘要不符")
    details = describe(reports["07"], paths["07"])
    result = view_budget.assess(*(view_budget.unrounded(paths[tag], reports[tag]) for tag in ("06", "07")))
    plan.require(result == view_report.read(EVIDENCE / "budget-fr07.json"), "预算判定与重新计算结果不符")
    views.write(args.out, dict(registeredSha256=REGISTERED, combination=inputs["combination"],
                               budgetSha256=views.run.digest(EVIDENCE / "budget-fr07.json"),
                               diagnosticOnly=True, releaseApproved=False, **details))
    print(result["decision"], views.run.digest(args.out))


if __name__ == "__main__":
    main()
