"""Linux-only isolation of the server thread in one directly launched benchmark JVM."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path
import threading

if __package__:
    from . import views
else:
    import views


def is_server(task):
    try:
        return (task / "comm").read_bytes().strip() == b"Server thread"
    except (FileNotFoundError, ProcessLookupError):
        return False


def child_server(folder):
    """Look only at the launcher's own direct child with the expected test directory and Java main."""
    parent = Path(f"/proc/self/task/{os.getpid()}/children")
    for pid in parent.read_text(encoding="ascii").split():
        root = Path("/proc") / pid
        try:
            if (root / "cwd").resolve() != folder or (root / "comm").read_bytes().strip() != b"java":
                continue
            args = (root / "cmdline").read_bytes().split(b"\0")
            if b"net.fabricmc.devlaunchinjector.Main" not in args or b"-Dfabric-api.gametest" not in args:
                continue
            matches = [task for task in (root / "task").iterdir() if is_server(task)]
            if matches:
                thread, = matches
                return thread
        except (FileNotFoundError, ProcessLookupError):
            continue
    return None


def migrations(thread):
    with (thread / "sched").open(encoding="ascii") as stream:
        return int(next(s for s in stream if s.startswith("se.nr_migrations ")).split(":")[1])


def bind_server(folder, cpu, done):
    """Bind during server startup, then recheck after clocks.csv closes the measured window."""
    while not done.wait(0.1):
        thread = child_server(folder)
        if thread is not None:
            break
    else:
        raise ValueError("No directly owned GameTest server thread found")
    tid = int(thread.name)
    inherited = sorted(os.sched_getaffinity(tid))
    if cpu not in inherited or thread != child_server(folder):
        raise ValueError("Unexpected server identity or inherited affinity")
    os.sched_setaffinity(tid, {cpu})
    if os.sched_getaffinity(tid) != {cpu} or b"tests are now running" in (folder / "run.log").read_bytes():
        raise ValueError("Missing or late affinity setup")
    while not done.wait(0.1):
        if b"tests are now running" in (folder / "run.log").read_bytes():
            break
    else:
        raise ValueError("Missing GameTest startup marker")
    if (folder / "clocks.csv").exists() or os.sched_getaffinity(tid) != {cpu}:
        raise ValueError("Missing pre-window CPU evidence")
    start = migrations(thread)
    while not done.wait(0.2):
        if (folder / "clocks.csv").is_file():
            break
    else:
        raise ValueError("Missing post-window CPU evidence")
    if thread != child_server(folder) or os.sched_getaffinity(tid) != {cpu}:
        raise ValueError("Changed server thread or CPU mask")
    end = migrations(thread)
    if start != end:
        raise ValueError("Unexpected migration during fixed-CPU execution")
    views.write(folder / "affinity.json", dict(inherited=inherited, serverCpu=cpu, beforeGameTest=True,
                                              afterMeasurement=True, migrations=end - start))


@contextmanager
def isolated(folder, cpu):
    if cpu not in os.sched_getaffinity(0) or folder.exists():
        raise ValueError("Unavailable guest CPU or existing window")
    done = threading.Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(bind_server, folder.resolve(), cpu, done)
        try:
            yield
        finally:
            done.set()
        future.result()
