"""Prepare a longer preheat without changing the registered FR07 benchmark or the server binaries."""

import os
import shutil
from pathlib import Path

if __package__:
    from . import views
else:
    import views


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "views"
WARMUP = 12600
TICKS = 6000
TIMEOUT = 23000


def fixture(destination):
    """Only extend the GameTest timeout. Exercise two complete extra cycles before measurement."""
    shutil.copytree(SOURCE, destination)
    test = destination / "java/RoleViewBenchmark.java"
    original = test.read_bytes()
    anchor = b"timeoutTicks = 12000"
    if original.count(anchor) != 1:
        raise ValueError("Changed GameTest timeout")
    test.write_bytes(original.replace(anchor, f"timeoutTicks = {TIMEOUT}".encode("ascii")))
    return views.tree_hash(destination)


def test_classes(sre):
    root = sre / "build/classes/java/gametest"
    return {file.relative_to(root).as_posix(): views.run.digest(file)
            for file in root.rglob("*") if file.is_file()}


def verify_runtime(stage, inputs):
    """Check actual runtime contents, including entry order and directory outputs, against the staged record."""
    sre = stage / views.SRE
    entries = (stage / "server.args").read_text(encoding="utf-8").splitlines()
    if len(entries) != 2 or entries[0] != "-classpath" or not entries[1].startswith('"') or not entries[1].endswith('"'):
        raise ValueError("Unexpected server argument file")
    for path, expected in zip(entries[1][1:-1].split(os.pathsep), inputs["runtime"], strict=True):
        file = Path(path)
        if "dir" in expected:
            if (file != sre / expected["dir"]
                    or (file.exists() if expected.get("noSource") else
                        not file.is_dir() or views.tree_hash(file) != expected["sha256"])):
                raise ValueError(f"Changed runtime directory {file.name}")
        elif file.name != expected["name"] or views.run.digest(file) != expected["sha256"]:
            raise ValueError(f"Changed runtime JAR {file.name}")
    if views.fixture_inputs(sre) != inputs["fixture"]:
        raise ValueError("Changed fixture classes")


def stage(workspace, destination, pin, source):
    """Retain the stock runner's artifact checks. Verify that only the annotated test class changes."""
    inputs = views.stage(workspace, destination, pin)
    sre = destination / views.SRE
    before = test_classes(sre)
    (destination / "prepare.log").rename(destination / "stock-prepare.log")
    (destination / "server.args").rename(destination / "stock.args")
    cp = views.run.prepare(destination, False, sre=sre, source=source)
    if cp.read_bytes() != (destination / "stock.args").read_bytes():
        raise ValueError("The timeout change altered the runtime classpath")
    after = test_classes(sre)
    changed = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
    if changed != {(views.GAME_PACKAGE / "RoleViewBenchmark.class").as_posix()}:
        raise ValueError(f"Unexpected changes to test harness: {changed}")
    inputs["fixture"] = views.fixture_inputs(sre)
    tests, = (item for item in inputs["runtime"] if item.get("dir") == "build/classes/java/gametest")
    tests["sha256"] = views.tree_hash(sre / tests["dir"])
    verify_runtime(destination, inputs)
    return inputs


def measure(batch, inputs, players, pair, version, warmup=WARMUP, extra_flags=()):
    folder = batch / f"{players}-{pair}-{version}-none"
    stage_dir = batch / version
    cp = stage_dir / "server.args"
    folder.mkdir()
    print(f"Running {folder.name}", flush=True)
    (folder / "loopback.hosts").write_text(views.HOSTS, encoding="ascii")
    flags = [*views.SERVER_FLAGS, *extra_flags, f"-Dperf.players={players}", f"-Dperf.warmup={warmup}",
             f"-Dperf.ticks={TICKS}", "-Dperf.fault=none"]
    views.write(folder / "launch.json", dict(flags=[*views.run.VM_DEFAULTS, *flags], gameArgs=["nogui"],
                                             classpathSha256=views.run.digest(cp)))
    views.run.run_java(folder, cp, False, flags, ["nogui"], False, sre=stage_dir / views.SRE)
    result = views.analyze(folder, players, TICKS, inputs[version]["mods"])
    result.update(players=players, pair=pair, version=version, phase=views.scan_phase(folder, players, TICKS))
    views.write(folder / "summary.json", result)
    return result
