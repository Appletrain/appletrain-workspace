"""Recheck the fixed-warmup pilots. Scheduler samples only approximate the measured interval."""

import argparse
import csv
from pathlib import Path
import tempfile

if __package__:
    from . import split_pilot, steady, view_budget, view_report, views
else:
    import split_pilot
    import steady
    import view_budget
    import view_report
    import views


def scheduler(folder, cpu):
    with (folder / "scheduler.csv").open(encoding="ascii") as stream:
        samples = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)]
    with (folder / "ticks.csv").open(encoding="ascii") as stream:
        span = sum(int(r["elapsed_ns"]) for r in csv.DictReader(stream))
    # The callback writes clocks.csv just after collecting the final sample.
    end = (folder / "clocks.csv").stat().st_mtime_ns
    group = [r for r in samples if end - span <= r["epoch_ns"] < end]
    if (len(group) < 2 or group[-1]["mono_ns"] - group[0]["mono_ns"] < span * 0.8 or
            any(b["mono_ns"] <= a["mono_ns"] or b["epoch_ns"] <= a["epoch_ns"]
                or b["involuntary"] < a["involuntary"] or b["migrations"] < a["migrations"]
                for a, b in zip(group, group[1:]))):
        raise ValueError("Missing scheduler interval or changed clock metadata")
    processors = sorted({r["processor"] for r in group})
    migrations = group[-1]["migrations"] - group[0]["migrations"]
    if cpu is not None and (processors != [cpu] or migrations != 0):
        raise ValueError("Scheduler samples disagree with fixed CPU")
    return dict(approximate=True, observations=len(group), processors=processors, migrations=migrations,
                involuntary=group[-1]["involuntary"] - group[0]["involuntary"],
                runqueueNs=group[-1]["runqueue_ns"] - group[0]["runqueue_ns"])


def original_inputs(inputs, original):
    if (views.comparable_runtime(inputs) != views.comparable_runtime(original)
            or any(inputs[k] != original[k] for k in ("l1Classes", "l1Dev", "dev", "mods", "versions", "vendor", "dist"))
            or inputs["fixture"]["connectionSource"] != original["fixture"]["connectionSource"]):
        raise ValueError("Changed FR07 runtime or connection")
    actual, stock = (x["fixture"]["classes"] for x in (inputs, original))
    if (actual.keys() != stock.keys() or {k for k in actual if actual[k] != stock[k]} != {"RoleViewBenchmark.class"}):
        raise ValueError("Expected only the GameTest timeout class to change")


def verify_affinity(folder, cpus, cpu):
    expected = dict(inherited=cpus, serverCpu=cpu, beforeGameTest=True, afterMeasurement=True, migrations=0)
    if cpu not in cpus or view_report.read(folder / "affinity.json") != expected:
        raise ValueError("Guest CPU proof missing or changed")


def verify_split(folder, layout):
    record = view_report.read(folder / "affinity.json")
    with (folder / "ticks.csv").open(encoding="ascii") as stream:
        elapsed = sum(int(r["elapsed_ns"]) for r in csv.DictReader(stream))
    if (record["layout"] != layout or not record["beforeActive"] or not record["afterMeasurement"]
            or record["migrations"] != 0 or record["observedNs"] < elapsed
            or min(record["sharedBefore"], record["sharedAfter"]) < 0):
        raise ValueError("Incomplete CPU separation evidence")
    for phase in ("Before", "After"):
        groups = record.get("groups" + phase)
        if (not isinstance(groups, dict) or any(type(n) is not int or n <= 0 for n in groups.values())
                or type(record["shared" + phase]) is not int or sum(groups.values()) != record["shared" + phase]):
            raise ValueError("Incorrect guest CPU sharing totals")
    return record


def report(batch, previous, old_manifest):
    batch = batch.resolve()
    plan = view_report.read(batch / "plan.json")
    inputs = view_report.read(batch / "inputs.json")
    old = view_report.read(previous / "inputs.json")["old"]
    original_inputs(inputs["old"], old)
    pin = views.release_pin(old_manifest)
    with tempfile.TemporaryDirectory() as directory:
        source = steady.fixture(Path(directory) / "fixture")
    jobs = [[p, n, "old"] for p, i in ((20, 9), (40, 9), (40, 11), (20, 11)) for n in (i, i + 1)]
    cpu = plan.get("serverCpu")
    drivers = ["steady.py", "warmup_pilot.py", "run.py", "views.py"]
    options = []
    if "layout" in plan:
        drivers = split_pilot.DRIVERS
        options = split_pilot.vm_options(plan["layout"], plan["heap"])
        if options != plan["extraFlags"] or cpu != plan["layout"]["serverCpu"]:
            raise ValueError("Mismatched VM options or CPU")
    elif cpu is not None:
        drivers.extend(("guest_cpu.py", "cpu_pilot.py"))
    if (plan["diagnosticOnly"] is not True or plan["jobs"] != jobs or plan["warmup"] != steady.WARMUP
            or plan["ticks"] != 6000 or plan["script"] != source or views.tree_hash(batch / "fixture") != source
            or plan["pin"] != pin or inputs["old"]["dist"] != pin["files"]
            or plan["driver"] != {k: views.run.digest(steady.HERE / k) for k in drivers}):
        raise ValueError("Changed pilot enrollment")
    steady.verify_runtime(batch / "old", inputs["old"])
    settings = dict(plan, vmFlags=[*views.run.VM_DEFAULTS, *views.SERVER_FLAGS, *options], worldPhase=1)
    windows = []
    values = {}
    for p, n, version in jobs:
        raw = batch / f"{p}-{n}-{version}-none"
        window = view_report.window(batch, inputs, settings, p, n, version)
        reference = view_report.read(previous / f"{p}-1-old-none/summary.json")
        if any(window[k] != reference[k] for k in ("phase", "world", "rosterSha256", "loadedIdsSha256")):
            raise ValueError("Changed roles, map, workload or server mods")
        if cpu is not None:
            if "layout" in plan:
                window["affinity"] = verify_split(raw, plan["layout"])
            else:
                verify_affinity(raw, plan["affinity"], cpu)
            window["digests"]["affinity.json"] = views.run.digest(raw / "affinity.json")
        window["digests"]["scheduler.csv"] = views.run.digest(raw / "scheduler.csv")
        window["scheduler"] = scheduler(raw, cpu)
        windows.append(window)
        values[p, n] = view_budget.exact_metrics(raw / "ticks.csv", window["digests"]["ticks.csv"])
    changes = {str(p): {k: [float(view_budget.change(values[p, i][k], values[p, i + 1][k])) for i in (9, 11)]
                        for k in views.METRICS} for p in (20, 40)}
    return dict(diagnosticOnly=True, releaseApproved=False, release=pin["sha256"], warmup=plan["warmup"],
                serverCpu=cpu, windows=windows, oldOldChangesPct=changes,
                digests={k: views.run.digest(batch / k) for k in ("plan.json", "inputs.json")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("batch", "previous", "old-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    result = report(args.batch, args.previous, args.old_manifest)
    views.write(args.out, result)
    print(len(result["windows"]), "pilot windows verified", views.run.digest(args.out))


if __name__ == "__main__":
    main()
