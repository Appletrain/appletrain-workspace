"""Old-build diagnostic with separate guest CPUs for the Java workers and the game loop."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import threading

if __package__:
    from . import cpu_split, steady, views, warmup_pilot
else:
    import cpu_split
    import steady
    import views
    import warmup_pilot


DRIVERS = ("steady.py", "split_pilot.py", "cpu_split.py", "guest_cpu.py", "warmup_pilot.py", "run.py", "views.py")


def vm_options(layout, heap):
    # Preserve HotSpot's processor count when reserving the server CPU and its guest sibling.
    options = [f"-XX:ActiveProcessorCount={len(layout['available'])}"]
    if heap == "fixed":
        options += ["-Xms3G", "-XX:+AlwaysPreTouch"]
    elif heap != "default":
        raise ValueError("Unknown heap policy")
    return options


def observe(folder, done, layout):
    os.sched_setaffinity(0, layout["workers"])
    warmup_pilot.observe(folder, done)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("old", "old-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--server-cpu", type=int, required=True)
    parser.add_argument("--heap", choices=("default", "fixed"), required=True)
    args = parser.parse_args()
    old, out = args.old.resolve(), args.out.resolve()
    layout = cpu_split.masks(args.server_cpu)
    if old == out or old in out.parents:
        parser.error("Keep diagnostics outside the source")
    out.mkdir(parents=True)
    pin = views.release_pin(args.old_manifest.resolve())
    jobs = [(p, n, "old") for p, i in ((20, 9), (40, 9), (40, 11), (20, 11)) for n in (i, i + 1)]
    source = steady.fixture(out / "fixture")
    options = vm_options(layout, args.heap)
    views.write(out / "plan.json", dict(diagnosticOnly=True, script=source, warmup=steady.WARMUP, ticks=steady.TICKS,
                                        jobs=jobs, layout=layout, serverCpu=args.server_cpu, pin=pin, heap=args.heap,
                                        extraFlags=options, driver={k: views.run.digest(steady.HERE / k) for k in DRIVERS}))
    inputs = {"old": steady.stage(old, out / "old", pin, out / "fixture")}
    views.write(out / "inputs.json", inputs)
    with ThreadPoolExecutor(max_workers=1) as pool:
        for players, number, version in jobs:
            folder = out / f"{players}-{number}-{version}-none"
            done = threading.Event()
            future = pool.submit(observe, folder, done, layout)
            try:
                with cpu_split.isolated(folder, layout):
                    result = steady.measure(out, inputs, players, number, version, extra_flags=options)
            finally:
                done.set()
            future.result()
            print(players, number, result["p95Ms"], result["p99Ms"], flush=True)
    steady.verify_runtime(out / "old", inputs["old"])


if __name__ == "__main__":
    main()
