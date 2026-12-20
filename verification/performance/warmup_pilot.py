"""One-factor old/old diagnostic with the stock JVM. Check the guest CPU used by this process's server."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import threading
import time

if __package__:
    from . import steady, views
else:
    import steady
    import views


def observe(folder, done):
    """Read Linux scheduler counters only for the Java child launched in this window."""
    children = Path(f"/proc/self/task/{os.getpid()}/children")
    thread = None
    observations = []
    while not done.wait(0.15):
        try:
            if thread is None:
                for pid in children.read_text(encoding="ascii").split():
                    root = Path("/proc") / pid
                    if (root / "cwd").resolve() != folder or (root / "comm").read_bytes().strip() != b"java":
                        continue
                    thread = next((t for t in (root / "task").iterdir()
                                   if (t / "comm").read_bytes().strip() == b"Server thread"), None)
            if thread is not None:
                fields = (thread / "stat").read_text(encoding="ascii").rsplit(")", 1)[1].split()
                cpu, wait, slices = (thread / "schedstat").read_text(encoding="ascii").split()
                sched = {k.strip(): v.strip() for line in (thread / "sched").read_text(encoding="ascii").splitlines()
                         if ":" in line for k, v in [line.split(":", 1)]}
                observations.append((time.time_ns(), time.monotonic_ns(), fields[36], cpu, wait, slices,
                                     sched["se.nr_migrations"], sched["nr_involuntary_switches"]))
        except (FileNotFoundError, ProcessLookupError):
            if thread is not None:
                break
    with (folder / "scheduler.csv").open("x", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["epoch_ns", "mono_ns", "processor", "runtime_ns", "runqueue_ns", "slices",
                         "migrations", "involuntary"])
        writer.writerows(observations)
    if not observations:
        raise ValueError("No server thread trace")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("old", "old-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--warmup", type=int, required=True, choices=(600, steady.WARMUP))
    args = parser.parse_args()
    old, out = args.old.resolve(), args.out.resolve()
    if old == out or old in out.parents:
        parser.error("Keep diagnostics outside the source")
    out.mkdir(parents=True)
    pin = views.release_pin(args.old_manifest.resolve())
    jobs = [(p, n, "old") for p, i in ((20, 9), (40, 9), (40, 11), (20, 11)) for n in (i, i + 1)]
    source = steady.fixture(out / "fixture")
    schedstats = Path("/proc/sys/kernel/sched_schedstats")
    views.write(out / "plan.json", dict(diagnosticOnly=True, script=source, warmup=args.warmup, ticks=steady.TICKS,
                                        schedstats=schedstats.is_file() and schedstats.read_bytes().strip() == b"1",
                                        jobs=jobs, affinity=sorted(os.sched_getaffinity(0)), pin=pin,
                                        driver={k: views.run.digest(steady.HERE / k) for k in
                                                ("steady.py", "warmup_pilot.py", "run.py", "views.py")}))
    inputs = {"old": steady.stage(old, out / "old", pin, out / "fixture")}
    views.write(out / "inputs.json", inputs)
    with ThreadPoolExecutor(max_workers=1) as pool:
        for players, number, version in jobs:
            folder = out / f"{players}-{number}-{version}-none"
            done = threading.Event()
            future = pool.submit(observe, folder, done)
            try:
                result = steady.measure(out, inputs, players, number, version, args.warmup)
            finally:
                done.set()
            future.result()
            print(players, number, result["p95Ms"], result["p99Ms"], flush=True)
    steady.verify_runtime(out / "old", inputs["old"])


if __name__ == "__main__":
    main()
