"""Observe old/old controls with a fixed guest CPU and a preheated, uninstrumented GameTest."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import threading

if __package__:
    from . import guest_cpu, steady, views, warmup_pilot
else:
    import guest_cpu
    import steady
    import views
    import warmup_pilot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("old", "old-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--server-cpu", type=int, required=True)
    args = parser.parse_args()
    old, out = args.old.resolve(), args.out.resolve()
    cpus = sorted(os.sched_getaffinity(0))
    if args.server_cpu not in cpus or old == out or old in out.parents:
        parser.error("Use an available guest CPU and keep diagnostics outside the source")
    out.mkdir(parents=True)
    pin = views.release_pin(args.old_manifest.resolve())
    jobs = [(p, n, "old") for p, i in ((20, 9), (40, 9), (40, 11), (20, 11)) for n in (i, i + 1)]
    source = steady.fixture(out / "fixture")
    views.write(out / "plan.json", dict(diagnosticOnly=True, script=source, warmup=steady.WARMUP, ticks=steady.TICKS,
                                        jobs=jobs, affinity=cpus, serverCpu=args.server_cpu, pin=pin,
                                        driver={k: views.run.digest(steady.HERE / k) for k in (
                                            "steady.py", "cpu_pilot.py", "guest_cpu.py", "warmup_pilot.py",
                                            "run.py", "views.py")}))
    inputs = {"old": steady.stage(old, out / "old", pin, out / "fixture")}
    views.write(out / "inputs.json", inputs)
    with ThreadPoolExecutor(max_workers=1) as pool:
        for players, number, version in jobs:
            folder = out / f"{players}-{number}-{version}-none"
            done = threading.Event()
            future = pool.submit(warmup_pilot.observe, folder, done)
            try:
                with guest_cpu.isolated(folder, args.server_cpu):
                    result = steady.measure(out, inputs, players, number, version)
            finally:
                done.set()
            future.result()
            print(players, number, result["p95Ms"], result["p99Ms"], flush=True)
    steady.verify_runtime(out / "old", inputs["old"])


if __name__ == "__main__":
    main()
