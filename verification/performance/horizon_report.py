"""Diagnostic precision study. Keep all ten periods, including startup, saves and the slowest events."""

import argparse
import csv
from hashlib import sha256
from pathlib import Path
from statistics import median
import tempfile

if __package__:
    from . import horizon, pilot_report, split_pilot, steady, view_budget, view_report, views
else:
    import horizon
    import pilot_report
    import split_pilot
    import steady
    import view_budget
    import view_report
    import views


def quantiles(ns):
    if not ns or len(ns) % 6000 or min(ns) <= 0:
        raise ValueError("Incomplete 6000-tick period")
    values = sorted(ns)
    return {f"p{percent}Ns": values[len(values) * percent // 100 - 1] for percent in (50, 95, 99)}


def periods(raw, p, phase):
    blocks, ns = [], []
    with (raw / "ticks.csv").open(encoding="ascii") as stream:
        reader = csv.DictReader(stream)
        for i in range(10):
            rows = [{k: int(v) for k, v in next(reader).items()} for _ in range(6000)]
            counters = views.coverage([dict(r, tick=r["tick"] - i * 6000) for r in rows], p, 6000)
            calls = ",".join(str(r["provider_calls"]) for r in rows)
            if (sha256(calls.encode("ascii")).hexdigest() != phase["schedule"]
                    or counters["view_packets"] != 600 or counters["view_bytes"] != 95400):
                raise ValueError("Period workload differs from reference")
            times = [r["mspt_ns"] for r in rows]
            blocks.append(dict(quantiles(times), first=i * 6000, elapsedNs=sum(r["elapsed_ns"] for r in rows),
                               mainBytes=sum(r["server_bytes"] for r in rows), jvmBytes=sum(r["jvm_bytes"] for r in rows)))
            ns.extend(times)
        if next(reader, None) is not None:
            raise ValueError("Unexpected extra tick")
    return dict(periods=blocks, prefixes={str(n): quantiles(ns[:n * 6000]) for n in (1, 2, 5, 10)})


def comparison(windows):
    values = {(w["players"], w["version"], w["pair"]): w["prefixes"] for w in windows}
    if len(windows) != len(values) or len(values) != 16:
        raise ValueError("Incomplete or duplicated controls")
    result = {}
    for p in (20, 40):
        pairs = result[str(p)] = {}
        for n in ("1", "2", "5", "10"):
            entry = pairs[n] = {}
            for field in ("p50Ns", "p95Ns", "p99Ns"):
                changes = [view_budget.change(values[p, v, k][n][field], values[p, v, k + 1][n][field])
                           for v in ("old", "new") for k in (9, 11)]
                entry[field] = dict(changesPct=list(map(float, changes)),
                                    medianAbsPct=float(median(map(abs, changes))))
    return result


def report(batch, previous, pins):
    batch = batch.resolve()
    plan = view_report.read(batch / "plan.json")
    inputs = view_report.read(batch / "inputs.json")
    views.validate_inputs(inputs)
    stock = view_report.read(previous / "inputs.json")
    with tempfile.TemporaryDirectory() as tmp:
        source = horizon.fixture(Path(tmp) / "fixture")
    if (plan["script"] != source or views.tree_hash(batch / "fixture") != source
            or plan["jobs"] != horizon.jobs() or plan["diagnosticOnly"] is not True or plan["releasePins"] != pins
            or (plan["warmup"], plan["ticks"], plan["block"], plan["worldPhase"]) != (12600, 60000, 6000, 1)
            or plan["driver"] != {k: views.run.digest(steady.HERE / k) for k in horizon.DRIVERS}
            or plan["vmFlags"] != [*views.run.VM_DEFAULTS, *views.SERVER_FLAGS,
                                    *split_pilot.vm_options(plan["layout"], plan["heap"])]):
        raise ValueError("Changed horizon study inputs")
    for v in ("old", "new"):
        pilot_report.original_inputs(inputs[v], stock[v])
        steady.verify_runtime(batch / v, inputs[v])
        if pins[v]["files"] != inputs[v]["dist"]:
            raise ValueError("Release hashes differ")
    windows = []
    for p, n, v, _ in plan["jobs"]:
        raw = batch / f"{p}-{n}-{v}-none"
        window = view_report.window(batch, inputs, plan, p, n, v)
        window["affinity"] = pilot_report.verify_split(raw, plan["layout"])
        window["digests"]["affinity.json"] = views.run.digest(raw / "affinity.json")
        reference = view_report.read(previous / f"{p}-1-{v}-none/summary.json")
        if any(window[k] != reference[k] for k in ("world", "loadedIdsSha256", "rosterSha256")):
            raise ValueError("Workload changed")
        window.update(periods(raw, p, reference["phase"]))
        windows.append(window)
    return dict(diagnosticOnly=True, releaseApproved=False, windows=windows, noise=comparison(windows),
                releases={v: pin["sha256"] for v, pin in pins.items()},
                digests={k: views.run.digest(batch / k) for k in ("plan.json", "inputs.json")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("batch", "previous", "old-manifest", "new-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    pins = {v: views.release_pin(getattr(args, v + "_manifest")) for v in ("old", "new")}
    results = report(args.batch, args.previous, pins)
    views.write(args.out, results)
    print(len(results["windows"]), "diagnostic horizons verified", views.run.digest(args.out))


if __name__ == "__main__":
    main()
