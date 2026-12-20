"""Check the six extended old-build profiles. Segment boundaries are diagnostic, never budget windows."""

import argparse
import csv
from hashlib import sha256
import re
from pathlib import Path
import tempfile

if __package__:
    from . import views, view_report, window_probe
else:
    import views
    import view_report
    import window_probe


def rows(folder, name):
    with (folder / name).open(encoding="ascii") as stream:
        return [{k: int(v) for k, v in r.items()} for r in csv.DictReader(stream)]


def check_counters(spans, counters):
    if (len(spans) != 18000 or len(counters) != 181 or
            any(s["tick"] != n or min(s["wall_ns"], s["cpu_ns"]) <= 0 for n, s in enumerate(spans))):
        raise ValueError("Incomplete Fabric CPU and wall spans")
    for i, c in enumerate(counters):
        if c["tick"] != i * 100 or any(c[k] < 0 for k in ("uptime_ms", "jit_ms", "process_ns")):
            raise ValueError("Missing diagnostic counters")
        if i:
            prev = counters[i - 1]
            if (any(c[k] <= prev[k] for k in ("time_ns", "uptime_ms"))
                    or any(c[k] < prev[k] for k in ("jit_ms", "process_ns"))):
                raise ValueError("Non-monotonic diagnostic counters")


def segment(ticks, spans, start, end, events, save, players):
    offset = start["tick"]
    normalized = [dict(row, tick=row["tick"] - offset) for row in ticks]
    coverage = views.coverage(normalized, players, 6000)
    expected = dict(checks=12000, hits=1200, denied=6000, grants=300, shown=300, withdrawn=300, leaks=0,
                    view_packets=600, view_bytes=95400, provider_calls={20: 863550, 40: 3059550}[players])
    if end["tick"] != offset + 6000 or any(coverage[k] != v for k, v in expected.items()):
        raise ValueError("Changed segment load")
    calls = ",".join(str(t["provider_calls"]) for t in ticks)
    engine = sorted(t["mspt_ns"] for t in ticks)
    ordered = sorted(range(6000), key=lambda i: (-ticks[i]["mspt_ns"], i))
    cpu = sorted(s["cpu_ns"] for s in spans)
    gap = sorted(s["wall_ns"] - s["cpu_ns"] for s in spans)
    elapsed = end["time_ns"] - start["time_ns"]
    subset = [duration for at, duration in events
              if start["uptime_ms"] * 1000000 <= at < end["uptime_ms"] * 1000000]
    # Compilation time is cumulative across compiler threads. Safepoint totals may include GC.
    return dict(firstSample=offset, engineP95Ns=engine[5699], engineP99Ns=engine[5939],
                fabricCpuP95Ns=cpu[5699], fabricCpuP99Ns=cpu[5939], fabricWallMinusCpuP99Ns=gap[5939],
                elapsedNs=elapsed, jitMs=end["jit_ms"] - start["jit_ms"],
                processCpuNs=end["process_ns"] - start["process_ns"], safepoints=len(subset),
                safepointTotalNs=sum(subset), safepointMaxNs=max(subset, default=0),
                marksInSlowest60=sum(i % 100 == 0 for i in ordered[:60]),
                engineFirstTickNs=ticks[0]["mspt_ns"], save=save, coverage=coverage,
                providerSchedule=sha256(calls.encode("ascii")).hexdigest())


def profile(folder, players, mods, cp):
    expected = views.analyze(folder, players, 18000, mods)
    expected["phase"] = views.scan_phase(folder, players, 18000)
    launch = dict(flags=[*views.run.VM_DEFAULTS, *views.SERVER_FLAGS, window_probe.LOG, f"-Dperf.players={players}",
                         "-Dperf.warmup=600", "-Dperf.ticks=18000", "-Dperf.fault=none"],
                  gameArgs=["nogui"], classpathSha256=views.run.digest(cp))
    if view_report.read(folder / "summary.json") != expected or view_report.read(folder / "launch.json") != launch:
        raise ValueError("Changed profile summary or launch")
    spans, counters = rows(folder, "spans.csv"), rows(folder, "counters.csv")
    check_counters(spans, counters)
    ticks = rows(folder, "ticks.csv")
    clocks = rows(folder, "clocks.csv")
    saves = rows(folder, "save-events.csv")
    first = clocks[0]["server"]
    if (clocks[0]["world"] != first or first % 20 != 1 or not 600 < first < 1200
            or [r["server"] for r in saves] != [6000, 12000, 18000]):
        raise ValueError("Misaligned clocks or saves")
    events = []
    with (folder / "vm.log").open(encoding="utf-8") as stream:
        for line in stream:
            match = re.match(r'\[(\d+)ns\].*Safepoint ".*Total: (\d+) ns$', line)
            if match:
                events.append((int(match[1]), int(match[2])))
    if not events:
        raise ValueError("Missing VM safepoint events")
    parts = []
    for i, save in enumerate(saves):
        begin = i * 6000
        pos = save["server"] - first
        if not (begin <= pos < begin + 6000 and 0 < save["wall_ns"] <= ticks[pos]["mspt_ns"]
                and save["cpu_ns"] > 0):
            raise ValueError("Invalid save interval")
        save = dict(save, sample=pos, engineNs=ticks[pos]["mspt_ns"])
        parts.append(segment(ticks[begin:begin + 6000], spans[begin:begin + 6000], counters[i * 60],
                             counters[(i + 1) * 60], events, save, players))
    files = ("launch.json", "ticks.csv", "spans.csv", "counters.csv", "clocks.csv", "gc.csv", "save-events.csv",
             "vm.log", "summary.json", "reports/perf.xml", "world.txt", "roster.csv", "loaded.txt", "run.log")
    return dict(window=folder.name, firstServerTick=first, players=players, segments=parts, summary=expected,
                digests={f: views.run.digest(folder / f) for f in files})


def report(batch, previous, old_manifest):
    plan = view_report.read(batch / "plan.json")
    inputs = view_report.read(batch / "inputs.json")
    old = view_report.read(previous / "inputs.json")["old"]
    pin = views.release_pin(old_manifest)
    with tempfile.TemporaryDirectory() as directory:
        fixture = Path(directory) / "probe"
        window_probe.fixture(fixture)
        source = views.tree_hash(fixture)
    jobs = [[20, 1], [40, 1], [40, 2], [20, 2], [20, 3], [40, 3]]
    if (plan != dict(diagnosticOnly=True, jobs=jobs, warmup=600, ticks=18000,
                     driver=views.run.digest(Path(window_probe.__file__)), log=window_probe.LOG, source=source, pin=pin)
            or views.tree_hash(batch / "probe") != source or inputs["dist"] != pin["files"]
            or any(inputs[k] != old[k] for k in ("dist", "dev", "l1Dev", "vendor"))):
        raise ValueError("Diagnostic enrollment changed")
    sre = batch / "old" / views.SRE
    if (views.fixture_inputs(sre) != inputs["fixture"]
            or inputs["fixture"]["connectionSource"] != old["fixture"]["connectionSource"]
            or views.tree_hash(sre / "build/classes/java/main") != old["l1Classes"]
            or views.run.digest(sre / "build/classes/java/gametest" / views.GAME_PACKAGE / "WindowProbe.class")
            != inputs["probe"]):
        raise ValueError("Changed profile classes")
    profiles = []
    for p, n in jobs:
        data = profile(batch / f"{p}-{n}", p, old["mods"], batch / "old/server.args")
        reference = view_report.read(previous / f"{p}-1-old-none/summary.json")
        if (any(data["summary"][k] != reference[k] for k in ("world", "loadedIdsSha256", "rosterSha256"))
                or any(s["providerSchedule"] != reference["phase"]["schedule"] for s in data["segments"])):
            raise ValueError("Changed roles, world, mods, or provider cycle")
        profiles.append(data)
    return dict(diagnosticOnly=True, releaseApproved=False, release=pin["sha256"], profiles=profiles,
                digests={k: views.run.digest(batch / k) for k in ("plan.json", "inputs.json")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("batch", "previous", "old-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    result = report(args.batch, args.previous, args.old_manifest)
    views.write(args.out, result)
    print(len(result["profiles"]), "diagnostic profiles verified", views.run.digest(args.out))


if __name__ == "__main__":
    main()
