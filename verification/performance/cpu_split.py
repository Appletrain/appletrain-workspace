"""Give the preheated GameTest server its own guest CPU, leaving JVM workers on other CPUs."""

from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from contextlib import contextmanager
import os
from pathlib import Path
import threading
import time

if __package__:
    from . import guest_cpu, views
else:
    import guest_cpu
    import views


def masks(cpu):
    available = sorted(os.sched_getaffinity(0))
    if cpu not in available:
        raise ValueError("Guest CPU is not available")
    topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/core_cpus_list")
    if not topology.exists():
        topology = topology.with_name("thread_siblings_list")
    siblings = set()
    for item in topology.read_text(encoding="ascii").strip().split(","):
        low, _, high = item.partition("-")
        siblings.update(range(int(low), int(high or low) + 1))
    workers = sorted(set(available) - siblings)
    if cpu not in siblings or len(workers) < 4:
        raise ValueError("Insufficient separate workers or missing guest topology")
    return dict(available=available, workers=workers, serverCpu=cpu)


def shared_threads(thread, layout):
    """Count other threads of this JVM that can run on a reserved logical CPU."""
    counts = Counter()
    for other in thread.parent.iterdir():
        if other == thread:
            continue
        try:
            if os.sched_getaffinity(int(other.name)).difference(layout["workers"]):
                name = (other / "comm").read_text(encoding="ascii", errors="replace")
                tag = next((prefix for prefix in ("C1 Compiler", "C2 Compiler", "GC Thread", "G1", "Worker",
                                                 "ForkJoinPool", "sre-replay", "Netty", "IO-Worker", "Thread-")
                            if name.startswith(prefix)), "other")
                counts[tag] += 1
        except (ProcessLookupError, FileNotFoundError):
            continue
    return counts


def bind(folder, layout, done):
    cpu = layout["serverCpu"]
    if sorted(os.sched_getaffinity(0)) != layout["workers"]:
        raise ValueError("Observer CPU mask overlaps server reservation")
    log = folder / "run.log"
    while not done.wait(0.1):
        if log.exists() and b"Running test batch 'defaultBatch:0'" in log.read_bytes():
            break
    else:
        raise ValueError("Missing test startup marker")
    thread = guest_cpu.child_server(folder)
    if thread is None or sorted(os.sched_getaffinity(int(thread.name))) != layout["workers"]:
        raise ValueError("Missing dedicated child or wrong inherited CPU mask")
    if thread != guest_cpu.child_server(folder):
        raise ValueError("Server thread identity changed")
    tid = int(thread.name)
    os.sched_setaffinity(tid, {cpu})
    if os.sched_getaffinity(tid) != {cpu} or b"game true started" in log.read_bytes():
        raise ValueError("Late CPU binding")
    while not done.wait(0.1):
        if b"game true started" in log.read_bytes():
            break
    else:
        raise ValueError("Missing ACTIVE marker")
    start = guest_cpu.migrations(thread)
    shared_start = shared_threads(thread, layout)
    before = time.monotonic_ns()
    if (folder / "clocks.csv").exists() or os.sched_getaffinity(tid) != {cpu}:
        raise ValueError("Missing evidence before measurement")
    while not done.wait(0.2):
        if (folder / "clocks.csv").exists():
            break
    else:
        raise ValueError("Missing evidence after measurement")
    elapsed = time.monotonic_ns() - before
    if (thread != guest_cpu.child_server(folder) or os.sched_getaffinity(tid) != {cpu}
            or guest_cpu.migrations(thread) != start):
        raise ValueError("Changed thread or CPU affinity")
    shared_end = shared_threads(thread, layout)
    views.write(folder / "affinity.json", dict(layout=layout, beforeActive=True, afterMeasurement=True,
                                              observedNs=elapsed, migrations=0, sharedBefore=sum(shared_start.values()),
                                              sharedAfter=sum(shared_end.values()), groupsBefore=shared_start,
                                              groupsAfter=shared_end))


@contextmanager
def isolated(folder, layout):
    """Limit the direct child during launch. Restore the Python launcher even if GameTest fails."""
    if folder.exists() or layout != masks(layout["serverCpu"]):
        raise ValueError("Unexpected output directory or changed Linux CPU topology")
    done = threading.Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            os.sched_setaffinity(0, layout["workers"])
            future = pool.submit(bind, folder.resolve(), layout, done)
            yield
        finally:
            os.sched_setaffinity(0, layout["available"])
            done.set()
        future.result()
