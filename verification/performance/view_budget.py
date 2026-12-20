"""Check the isolated role-view criteria against two independently retained measurement batches."""

import argparse
import csv
from fractions import Fraction
from pathlib import Path
from statistics import median

if __package__:
    from . import view_report, views
else:
    import view_report
    import views


def shared_conditions(control, trial):
    """The schedule differs. The workload, versions and runtime must agree."""
    plans = [view_report.read(folder / "plan.json") for folder in (control, trial)]
    for plan in plans:
        view_report.schedule(plan)
    if (not plans[0].get("repeatControls") or plans[1].get("diagnosticOnly")
            or not all(p.get("isolationBudget") == views.ISOLATION_BUDGET for p in plans)):
        raise ValueError("Expected one repeat batch and one independent pre-budgeted trial")
    ignored = {"jobs", "diagnosticOnly", "repeatControls"}
    a, b = [{k: v for k, v in p.items() if k not in ignored} for p in plans]
    if a != b:
        raise ValueError("Conditions changed between controls and measurement")
    stages = [view_report.read(folder / "inputs.json") for folder in (control, trial)]
    for version in ("old", "new"):
        a, b = (stage[version] for stage in stages)
        if (views.comparable_runtime(a) != views.comparable_runtime(b)
                or any(a[k] != b[k] for k in ("dist", "dev", "l1Dev", "l1Classes", "fixture", "vendor",
                                               "mods", "versions"))):
            raise ValueError(f"Changed {version} artifacts or fixture")


def exact_metrics(raw, expected):
    """Compare integer ns, allocation totals and packet totals. All windows are 6000 ticks."""
    with raw.open(encoding="ascii") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 6000 or views.run.digest(raw) != expected:
        raise ValueError("Changed raw measurement")
    times = sorted(int(r["mspt_ns"]) for r in rows)
    return dict(p95Ms=times[5699], p99Ms=times[5939],
                serverThreadBytesPerTick=sum(int(r["server_bytes"]) for r in rows),
                jvmBytesPerTick=sum(int(r["jvm_bytes"]) for r in rows),
                view_packets=sum(int(r["view_packets"]) for r in rows),
                view_bytes=sum(int(r["view_bytes"]) for r in rows))


def change(a, b):
    if min(a, b) <= 0:
        raise ValueError("Non-positive measurement")
    return Fraction(100 * (b - a), a)


def unrounded(folder, batch):
    """Never decide at the threshold using the rounded columns in summary.json."""
    values = {}
    for row in batch["windows"]:
        p, n, v = row["players"], row["pair"], row["version"]
        raw = folder / f"{p}-{n}-{v}-none" / "ticks.csv"
        values[p, n, v] = exact_metrics(raw, row["digests"]["ticks.csv"])
    for players in (20, 40):
        for name in views.METRICS:
            field = batch["comparison"][str(players)][name]
            if batch["diagnosticOnly"]:
                noise = [abs(change(values[players, n, v][name], values[players, n + 1, v][name]))
                         for v in ("old", "new") for n in (9, 11)]
                field.update(sameVersionMedianAbsPct=median(noise))
            else:
                pairs = [change(values[players, n, "old"][name], values[players, n, "new"][name])
                         for n in range(1, 9)]
                center = median(pairs)
                field.update(medianPct=center, madPct=median(abs(x - center) for x in pairs),
                             rangePct=[min(pairs), max(pairs)])
    return batch


def assess(control, trial):
    budget = views.ISOLATION_BUDGET
    if (not control["diagnosticOnly"] or trial["diagnosticOnly"] or control.get("sameVersionPairsPerSize") != 4
            or any(r.get("isolationBudget") != budget or r["pairsPerSize"] != 8 or r["approvedBudget"]
                   for r in (control, trial)) or control["releases"] != trial["releases"]):
        raise ValueError("Unpinned control or trial")
    metrics, noisy, excess = {}, [], []
    for players in (20, 40):
        groups = [[w for w in r["windows"] if w["players"] == players] for r in (control, trial)]
        if list(map(len, groups)) != [24, 16]:
            raise ValueError("Missing measurement window")
        rows = groups[0] + groups[1]
        for row in rows:
            if (row["leaks"] != 0 or row["checks"] != 12000 or row["hits"] != 1200 or row["denied"] != 6000
                    or row["shown"] != 300 or row["withdrawn"] != 300 or row["grants"] != 300):
                raise ValueError("Permissions or visibility coverage failed")
            if any(row[k] != rows[0][k] for k in ("rosterSha256", "world", "loadedIdsSha256", "phase")):
                raise ValueError("Changed scan clock, roster or world")
        size = str(players)
        metrics[size] = {}
        for key in budget["metrics"]:
            repeat = control["comparison"][size][key]
            result = trial["comparison"][size][key]
            noise = repeat["sameVersionMedianAbsPct"]
            delta = result["medianPct"]
            uncertain = noise > budget["sameVersionMedianAbsLimitPct"]
            above = delta > budget["medianLimitPct"]
            verdict = "review" if uncertain else "fail" if above else "pass"
            if uncertain:
                noisy.append([players, key])
            if above:
                excess.append([players, key])
            metrics[size][key] = dict(noiseMedianAbsPct=float(noise), medianPct=float(delta),
                                      noiseFraction=str(noise), medianFraction=str(delta),
                                      madPct=float(result["madPct"]), rangePct=list(map(float, result["rangePct"])),
                                      decision=verdict)
    decisions = {m["decision"] for data in metrics.values() for m in data.values()}
    decision = "fail" if "fail" in decisions else "review" if "review" in decisions else "pass"
    return dict(isolationBudget=budget, metrics=metrics, noisy=noisy, aboveLimit=excess, decision=decision,
                permissionErrors=0, releases=control["releases"], releaseApproved=False,
                control=control["digests"], trial=trial["digests"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("control", "trial", "old-manifest", "new-manifest", "out"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    shared_conditions(args.control, args.trial)
    pins = {"old": args.old_manifest, "new": args.new_manifest}
    result = assess(*(unrounded(folder, view_report.report(folder, pins)) for folder in (args.control, args.trial)))
    views.write(args.out, result)
    print(result["decision"], views.run.digest(args.out))
    if result["decision"] != "pass":
        raise SystemExit(2 if result["decision"] == "review" else 1)


if __name__ == "__main__":
    main()
