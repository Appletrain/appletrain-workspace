"""Profile three consecutive 6000-tick segments. Never enroll these instrumented runs in the budget."""

import argparse
import json
import shutil
from pathlib import Path

if __package__:
    from . import views
else:
    import views


HERE = Path(__file__).resolve().parent
LOG = "-Xlog:jit+compilation=debug,gc=info,safepoint=info:file=vm.log:uptimenanos,level,tags:filecount=0"
SAMPLES = 18000
WARMUP = 600


def replace_once(text, match, replacement):
    if text.count(match) != 1:
        raise ValueError(f"Changed benchmark anchor: {match}")
    return text.replace(match, replacement)


def fixture(folder):
    shutil.copytree(HERE / "views", folder)
    source = folder / "java/RoleViewBenchmark.java"
    text = replace_once(source.read_text(encoding="utf-8"), "timeoutTicks = 12000", "timeoutTicks = 23000")
    text = replace_once(text, "class Window {", "var probe = new WindowProbe(samples);\n        class Window {")
    text = replace_once(text, "var times = server.getTickTimesNanos();",
                        "probe.mark(n);\n                        var times = server.getTickTimesNanos();")
    text = replace_once(text, 'gc(gcCsv, "end");', 'gc(gcCsv, "end");\n                    probe.write();')
    source.write_text(text, encoding="utf-8")
    shutil.copyfile(HERE / "probe/WindowProbe.java", folder / "java/WindowProbe.java")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("old", "old-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--pairs", type=int, default=2, choices=range(1, 9))
    args = parser.parse_args()
    old = args.old.resolve()
    out = args.out.resolve()
    if old in out.parents or old == out:
        parser.error("Keep diagnostics outside the source")
    out.mkdir(parents=True)
    fixture(out / "probe")
    stage = out / "old"
    pin = views.release_pin(args.old_manifest.resolve())
    jobs = [(p, n) for n in range(1, args.pairs + 1) for p in ((20, 40) if n % 2 else (40, 20))]
    views.write(out / "plan.json", dict(diagnosticOnly=True, jobs=jobs, warmup=WARMUP, ticks=SAMPLES,
                                        driver=views.run.digest(HERE / "window_probe.py"), log=LOG,
                                        source=views.tree_hash(out / "probe"), pin=pin))
    mods, dist, dev = views.stage_sources(old, stage, pin)
    sre = stage / views.SRE
    cp = views.run.prepare(stage, False, sre=sre, source=out / "probe")
    jar, = (old / views.SRE / "build/devlibs").glob("*-dev.jar")
    views.write(out / "inputs.json", dict(dist=dist, dev=dev, l1Dev=views.check_l1(sre, jar),
                                          fixture=views.fixture_inputs(sre), probe=views.run.digest(
                                              sre / "build/classes/java/gametest" / views.GAME_PACKAGE / "WindowProbe.class"),
                                          vendor=views.tree_hash(stage / "shared-libs")))
    for players, number in jobs:
        folder = out / f"{players}-{number}"
        folder.mkdir()
        print(f"Profiling {folder.name}", flush=True)
        (folder / "loopback.hosts").write_text(views.HOSTS, encoding="ascii")
        flags = [*views.SERVER_FLAGS, LOG, f"-Dperf.players={players}", f"-Dperf.warmup={WARMUP}",
                 f"-Dperf.ticks={SAMPLES}", "-Dperf.fault=none"]
        views.write(folder / "launch.json", dict(flags=[*views.run.VM_DEFAULTS, *flags], gameArgs=["nogui"],
                                                 classpathSha256=views.run.digest(cp)))
        views.run.run_java(folder, cp, False, flags, ["nogui"], False, sre=sre)
        result = views.analyze(folder, players, SAMPLES, [m["mod_id"] for m in mods])
        result["phase"] = views.scan_phase(folder, players, SAMPLES)
        views.write(folder / "summary.json", result)
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
