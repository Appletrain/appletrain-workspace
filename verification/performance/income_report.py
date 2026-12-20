"""Compare loop timings at passive income, the fixed scan, and ordinary 20-tick boundaries."""

import argparse
from pathlib import Path
from statistics import median
import tempfile

if __package__:
    from . import income_probe, probe_report, steady, view_report, views
else:
    import income_probe
    import probe_report
    import steady
    import view_report
    import views


def event_group(server, period):
    if server % 6000 == 0:
        return "save"
    scans, pays = server % 300 == 0, server % period == 0
    if scans and pays:
        return "both"
    if scans:
        return "scanOnly"
    return "incomeOnly" if pays else "regular"


def group(rows, ticks, first, players, period):
    if [row["server"] for row in rows] != [t for t in range(first, first + 6000) if t % 20 == 0]:
        raise ValueError("Missing 20-tick boundary")
    slow = {i for i in sorted(range(6000), key=lambda i: (-ticks[i]["mspt_ns"], i))[:60]}
    groups = {}
    for row in rows:
        server = row["server"]
        index = server - first
        expected_delta = 5 * (players // 4) if server % period == 0 else 0
        if (row["world"] != server or row["period"] != period or row["delta"] != expected_delta
                or not 0 < row["wall_ns"] <= ticks[index]["mspt_ns"] or row["cpu_ns"] < 0 or row["allocated"] < 0):
            raise ValueError(f"Unexpected payout or incomplete loop timing at {server}")
        groups.setdefault(event_group(server, period), []).append(dict(
            engineNs=ticks[index]["mspt_ns"], loopNs=row["wall_ns"], loopCpuNs=row["cpu_ns"],
            loopBytes=row["allocated"], previousRowBytes=ticks[index - 1]["server_bytes"],
            coins=row["delta"], tail=index in slow, viewPackets=ticks[index]["view_packets"]))
    return {group: dict(count=len(samples), slowest60=sum(s["tail"] for s in samples),
                        viewPackets=sum(s["viewPackets"] for s in samples), coins=sum(s["coins"] for s in samples),
                        **{k: median(s[k] for s in samples) for k in ("engineNs", "loopNs", "loopCpuNs",
                                                                      "loopBytes", "previousRowBytes")})
            for group, samples in groups.items()}


def report(batch, previous, pins):
    plan = view_report.read(batch / "plan.json")
    inputs = view_report.read(batch / "inputs.json")
    reference = view_report.read(previous / "inputs.json")
    with tempfile.TemporaryDirectory() as directory:
        script = income_probe.fixture(Path(directory) / "fixture")
    drivers = ("income_probe.py", "window_probe.py", "steady.py", "run.py", "views.py")
    if (plan != dict(diagnosticOnly=True, script=script, warmup=steady.WARMUP, ticks=6000, releasePins=pins,
                     jobs=[list(j) for j in income_probe.jobs()],
                     driver={k: views.run.digest(steady.HERE / k) for k in drivers})
            or script != views.tree_hash(batch / "fixture")):
        raise ValueError("Changed income probe enrollment")
    for version in ("old", "new"):
        data = inputs[version]
        sre = batch / version / views.SRE
        if (data["dist"] != pins[version]["files"] or any(data[k] != reference[version][k] for k in
                ("dist", "dev", "l1Dev", "vendor", "mods"))
                or views.tree_hash(sre / "build/classes/java/main") != reference[version]["l1Classes"]
                or data["cp"] != views.run.digest(batch / version / "server.args")
                or data["fixture"] != views.fixture_inputs(sre)
                or data["income"] != views.run.digest(
                    sre / "build/classes/java/gametest" / views.GAME_PACKAGE / "IncomeProbe.class")
                or any(inputs["old"][k] != inputs["new"][k] for k in ("fixture", "income"))):
            raise ValueError("Different release, runtime or probe")
    windows = []
    for players, seconds, version in income_probe.jobs():
        settings = dict(plan, worldPhase=1,
                        vmFlags=[*views.run.VM_DEFAULTS, *views.SERVER_FLAGS, f"-Dperf.incomeSeconds={seconds}"])
        data = view_report.window(batch, inputs, settings, players, seconds, version)
        target = view_report.read(previous / f"{players}-1-{version}-none/summary.json")
        if any(data[k] != target[k] for k in ("phase", "world", "loadedIdsSha256", "rosterSha256")):
            raise ValueError("Changed permission workload, world or mods")
        folder = batch / f"{players}-{seconds}-{version}-none"
        ticks = probe_report.rows(folder, "ticks.csv")
        first = probe_report.rows(folder, "clocks.csv")[0]["server"]
        if not 12600 < first < 13200 or first % 20 != 1:
            raise ValueError("Unexpected clock")
        rows = [r for r in probe_report.rows(folder, "income.csv") if first <= r["server"] < first + 6000]
        data["digests"]["income.csv"] = views.run.digest(folder / "income.csv")
        data.update(firstServer=first, intervalSeconds=seconds, groups=group(rows, ticks, first, players, 20 * seconds))
        windows.append(data)
    return dict(diagnosticOnly=True, releaseApproved=False, windows=windows,
                releases={v: pin["sha256"] for v, pin in pins.items()},
                digests={k: views.run.digest(batch / k) for k in ("plan.json", "inputs.json")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("batch", "previous", "old-manifest", "new-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    pins = {"old": views.release_pin(args.old_manifest), "new": views.release_pin(args.new_manifest)}
    result = report(args.batch, args.previous, pins)
    views.write(args.out, result)
    print(len(result["windows"]), "income diagnostics verified", views.run.digest(args.out))


if __name__ == "__main__":
    main()
