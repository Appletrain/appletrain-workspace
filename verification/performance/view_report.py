"""Recompute one pinned Role View batch and retain per-window counters and file digests."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re

if __package__:
    from . import views
else:
    import views


def read(path):
    return json.loads(path.read_bytes())


def schedule(plan):
    jobs = plan["jobs"]
    pairs = len(jobs) // 4
    expected = [[p, n, v, "none"] for p, n, v in views.schedule([20, 40], pairs)]
    diagnostic = plan.get("diagnosticOnly", False)
    traced = plan.get("traceComponents", False)
    controls = plan.get("repeatControls", False)
    if controls:
        if not diagnostic or traced:
            raise ValueError("Repeat controls need a dedicated diagnostic run")
        pairs = 8
        expected = [[*job, "none"] for job in views.control_schedule()]
    flags = [*views.run.VM_DEFAULTS, *views.SERVER_FLAGS]
    if traced:
        if not diagnostic:
            raise ValueError("Component traces are diagnostic only")
        flags.append("-Dperf.diagnostics=true")
    if (plan["smoke"] or pairs < 3 or jobs != expected or plan["ticks"] != 6000
            or plan["warmup"] != (3600 if diagnostic and not traced and not controls else 600)):
        raise ValueError("Incomplete or reordered benchmark")
    if (plan["vmFlags"] != flags or plan["hosts"] != views.HOSTS
            or plan["profile"] != views.run.GAME_PROFILE or not plan["bothReleasesPinned"]
            or plan["approvedBudget"] is not False or plan["investigationThresholdPct"] != 5):
        raise ValueError("Unexpected profile, VM flags, threshold or release pins")
    if ("worldPhase" in plan and plan["worldPhase"] != 1) or (diagnostic and "worldPhase" not in plan):
        raise ValueError("Unknown clock alignment")
    if "isolationBudget" in plan and (plan["isolationBudget"] != views.ISOLATION_BUDGET or pairs != 8
                                     or plan.get("worldPhase") != 1 or traced or diagnostic != controls):
        raise ValueError("Changed or inapplicable isolated budget")
    return pairs


def trace_summary(raw):
    def rows(file):
        with (raw / file).open(encoding="ascii") as stream:
            return list(csv.DictReader(stream))

    start = int(rows("clocks.csv")[0]["server"])
    ticks = rows("ticks.csv")
    totals = [Counter() for _ in ticks]
    by_key = {}
    shop_ticks = Counter()
    for frame in rows("components.csv"):
        index, size, ticket = (int(frame[k]) for k in ("tick", "bytes", "ticket"))
        key = frame["key"]
        if (not 0 <= index < len(ticks) or not re.fullmatch("[a-z0-9_.-]+:[a-z0-9_./-]+", key)
                or size < 0 or ticket not in (0, 1) or ticket and key != "starrailexpress:shop"):
            raise ValueError("Invalid component trace")
        totals[index].update(cca_packets=1, cca_bytes=size)
        if key == "starrailexpress:roles":
            totals[index].update(view_packets=1, view_bytes=size)
        if key == "starrailexpress:shop":
            shop_ticks[(index % 600, size, ticket)] += 1
        by_key.setdefault(key, Counter()).update(packets=1, bytes=size, tickets=ticket)
    for i, tick in enumerate(ticks):
        if any(totals[i][k] != int(tick[k]) for k in ("cca_packets", "cca_bytes", "view_packets", "view_bytes")):
            raise ValueError(f"Component and tick counters differ at {i}")
    saves = rows("saves.csv")
    if len(saves) != 1:
        raise ValueError("Expected one periodic save in the sampled window")
    save = saves[0]
    index = int(save["server"]) - start
    wall, cpu = int(save["wall_ns"]), int(save["cpu_ns"])
    if (not 0 <= index < len(ticks) or int(save["server"]) != 6000
            or not 0 < wall <= int(ticks[index]["mspt_ns"]) or cpu < 0):
        raise ValueError("Save does not fit the recorded server tick")
    return {"components": by_key, "shop": [[*k, v] for k, v in sorted(shop_ticks.items())],
            "save": {"server": int(save["server"]), "sample": index, "wallNs": wall,
                     "threadCpuNs": cpu, "tickNs": int(ticks[index]["mspt_ns"])}}


def window(folder, inputs, plan, players, number, version):
    raw = folder / f"{players}-{number}-{version}-none"
    args = folder / version / "server.args"
    flags = [*plan["vmFlags"], f"-Dperf.players={players}", f"-Dperf.warmup={plan['warmup']}",
             f"-Dperf.ticks={plan['ticks']}", "-Dperf.fault=none"]
    if read(raw / "launch.json") != dict(flags=flags, gameArgs=["nogui"], classpathSha256=views.run.digest(args)):
        raise ValueError(f"Changed launch inputs in {raw.name}")
    actual = views.analyze(raw, players, plan["ticks"], inputs[version]["mods"])
    actual.update(players=players, pair=number, version=version)
    files = ["reports/perf.xml", "launch.json", "summary.json", "ticks.csv", "gc.csv", "world.txt",
             "roster.csv", "loopback.hosts", "loaded.txt", "config/starrailexpress.json", "run.log"]
    if ("worldPhase" in plan) != (raw / "clocks.csv").is_file():
        raise ValueError(f"Missing or unexpected clock evidence in {raw.name}")
    if "worldPhase" in plan:
        actual["phase"] = views.scan_phase(raw, players, plan["ticks"])
        files.append("clocks.csv")
    if actual != read(raw / "summary.json"):
        raise ValueError(f"Summary does not match raw evidence in {raw.name}")
    if plan.get("traceComponents"):
        actual["diagnostics"] = trace_summary(raw)
        files.extend(("components.csv", "saves.csv"))
    return dict(actual, digests={file: views.run.digest(raw / file) for file in files})


def report(folder, manifests):
    plan = read(folder / "plan.json")
    pairs = schedule(plan)
    inputs = read(folder / "inputs.json")
    views.validate_inputs(inputs)
    pins = {name: views.release_pin(path) for name, path in manifests.items()}
    if plan["releasePins"] != pins or any(inputs[k]["dist"] != pins[k]["files"] for k in ("old", "new")):
        raise ValueError("Build digests do not match the independently supplied versions")
    windows = [window(folder, inputs, plan, p, n, v) for p, n, v, _ in plan["jobs"]]
    controls = plan.get("repeatControls", False)
    comparison = views.compare_controls(windows) if controls else views.compare(windows, [20, 40], pairs)
    if comparison != read(folder / "comparison.json"):
        raise ValueError("Paired statistics do not match the measured windows")
    return {"windows": windows, "comparison": comparison, "pairsPerSize": pairs,
            **({"isolationBudget": plan["isolationBudget"]} if "isolationBudget" in plan else {}),
            **({"sameVersionPairsPerSize": 4} if controls else {}),
            "warmup": plan["warmup"], "samplesPerWindow": plan["ticks"],
            "diagnosticOnly": plan.get("diagnosticOnly", False), "aligned": "worldPhase" in plan,
            "approvedBudget": False, "investigationThresholdPct": 5,
            "releases": {k: v["sha256"] for k, v in pins.items()},
            "digests": {f: views.run.digest(folder / f) for f in ("plan.json", "inputs.json", "comparison.json")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    for name in ("old", "new"):
        parser.add_argument(f"--{name}-manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = report(args.batch, {"old": args.old_manifest, "new": args.new_manifest})
    views.write(args.out, result)
    print(len(result["windows"]), "windows verified,", views.run.digest(args.out))


if __name__ == "__main__":
    main()
