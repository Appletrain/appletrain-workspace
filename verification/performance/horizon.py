"""Diagnostic only. Measure within-process variation across ten contiguous 6000-tick periods."""

import argparse
from pathlib import Path

if __package__:
    from . import cpu_split, split_pilot, steady, views
else:
    import cpu_split
    import split_pilot
    import steady
    import views


TICKS = 60000
BLOCK = 6000
DRIVERS = ("horizon.py", *split_pilot.DRIVERS)


def fixture(destination):
    steady.fixture(destination)
    file = destination / "java/RoleViewBenchmark.java"
    data = file.read_bytes()
    if data.count(b"24000") != 2 or data.count(b"timeoutTicks = 23000") != 1:
        raise ValueError("Changed round duration or test timeout")
    file.write_bytes(data.replace(b"24000", b"96000").replace(b"timeoutTicks = 23000", b"timeoutTicks = 80000"))
    return views.tree_hash(destination)


def jobs():
    return [[p, n, v, "none"] for p, n, v in views.control_schedule() if n >= 9]


def sample(batch, plan, inputs, p, n, v):
    folder = batch / f"{p}-{n}-{v}-none"
    stage = batch / v
    cp = stage / "server.args"
    print("Measuring", folder.name, flush=True)
    with cpu_split.isolated(folder, plan["layout"]):
        folder.mkdir()
        (folder / "loopback.hosts").write_text(views.HOSTS, encoding="ascii")
        flags = [*plan["vmFlags"], f"-Dperf.players={p}", f"-Dperf.warmup={plan['warmup']}",
                 f"-Dperf.ticks={plan['ticks']}", "-Dperf.fault=none"]
        views.write(folder / "launch.json", dict(flags=flags, gameArgs=["nogui"], classpathSha256=views.run.digest(cp)))
        views.run.run_java(folder, cp, False, flags[len(views.run.VM_DEFAULTS):], ["nogui"], False, sre=stage / views.SRE)
    result = views.analyze(folder, p, TICKS, inputs[v]["mods"])
    result.update(players=p, pair=n, version=v, phase=views.scan_phase(folder, p, TICKS))
    views.write(folder / "summary.json", result)
    print(p, n, v, result["p95Ms"], result["p99Ms"], result["wallSeconds"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("old", "old-manifest", "new", "new-manifest", "out"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--server-cpu", type=int, required=True)
    parser.add_argument("--heap", choices=("default", "fixed"), required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    sources = {v: getattr(args, v).resolve() for v in ("old", "new")}
    if sources["old"] == sources["new"] or any(root == out or root in out.parents for root in sources.values()):
        parser.error("Use two separate inputs and independent output")
    layout = cpu_split.masks(args.server_cpu)
    pins = {v: views.release_pin(getattr(args, v + "_manifest").resolve()) for v in sources}
    out.mkdir(parents=True)
    options = split_pilot.vm_options(layout, args.heap)
    plan = dict(diagnosticOnly=True, script=fixture(out / "fixture"), warmup=steady.WARMUP, ticks=TICKS,
                block=BLOCK, worldPhase=1, jobs=jobs(), layout=layout, releasePins=pins, heap=args.heap,
                vmFlags=[*views.run.VM_DEFAULTS, *views.SERVER_FLAGS, *options],
                driver={k: views.run.digest(steady.HERE / k) for k in DRIVERS})
    views.write(out / "plan.json", plan)
    inputs = {v: steady.stage(root, out / v, pins[v], out / "fixture") for v, root in sources.items()}
    views.validate_inputs(inputs)
    views.write(out / "inputs.json", inputs)
    for p, n, v, _ in plan["jobs"]:
        sample(out, plan, inputs, p, n, v)
    for version in inputs:
        steady.verify_runtime(out / version, inputs[version])


if __name__ == "__main__":
    main()
