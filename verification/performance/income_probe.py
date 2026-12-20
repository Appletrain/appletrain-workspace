"""Separate the 300-tick scan from passive income in disposable GameTests. Exclude from acceptance."""

import argparse
import shutil
from pathlib import Path

if __package__:
    from . import steady, views, window_probe
else:
    import steady
    import views
    import window_probe


def jobs():
    for players in (20, 40):
        for version in ("old", "new"):
            for seconds in ((15, 17) if (players == 20) == (version == "old") else (17, 15)):
                yield players, seconds, version


def fixture(folder):
    steady.fixture(folder)
    source = folder / "java/RoleViewBenchmark.java"
    text = window_probe.replace_once(source.read_text(encoding="utf-8"), "new SREMurderGameMode(", "new IncomeProbe(")
    text = window_probe.replace_once(text, 'gc(gcCsv, "end");', 'gc(gcCsv, "end");\n                    IncomeProbe.write();')
    source.write_text(text, encoding="utf-8")
    shutil.copyfile(steady.HERE / "probe/IncomeProbe.java", folder / "java/IncomeProbe.java")
    return views.tree_hash(folder)


def stage(root, target, pin, source):
    mods, dist, dev = views.stage_sources(root, target, pin)
    sre = target / views.SRE
    cp = views.run.prepare(target, False, sre=sre, source=source)
    jar, = (root / views.SRE / "build/devlibs").glob("*-dev.jar")
    return dict(mods=sorted(m["mod_id"] for m in mods), dist=dist, dev=dev, l1Dev=views.check_l1(sre, jar),
                fixture=views.fixture_inputs(sre), income=views.run.digest(
                    sre / "build/classes/java/gametest" / views.GAME_PACKAGE / "IncomeProbe.class"),
                vendor=views.tree_hash(target / "shared-libs"), cp=views.run.digest(cp))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("old", "old-manifest", "new", "new-manifest", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    sources = {"old": args.old.resolve(), "new": args.new.resolve()}
    out = args.out.resolve()
    if any(root == out or root in out.parents for root in sources.values()) or sources["old"] == sources["new"]:
        parser.error("Use two distinct sources and separate diagnostic output")
    pins = {v: views.release_pin(getattr(args, v + "_manifest").resolve()) for v in sources}
    out.mkdir(parents=True)
    script = fixture(out / "fixture")
    views.write(out / "plan.json", dict(diagnosticOnly=True, script=script, warmup=steady.WARMUP, ticks=steady.TICKS,
                                        jobs=list(jobs()), releasePins=pins,
                                        driver={k: views.run.digest(steady.HERE / k) for k in (
                                            "income_probe.py", "window_probe.py", "steady.py", "run.py", "views.py")}))
    inputs = {v: stage(root, out / v, pins[v], out / "fixture") for v, root in sources.items()}
    if any(inputs["old"][k] != inputs["new"][k] for k in ("mods", "fixture", "income", "vendor")):
        raise ValueError("Different probe classes, inputs or roster")
    views.write(out / "inputs.json", inputs)
    for players, seconds, version in jobs():
        result = steady.measure(out, inputs, players, seconds, version, extra_flags=[f"-Dperf.incomeSeconds={seconds}"])
        print(players, version, seconds, result["p95Ms"], result["p99Ms"], flush=True)


if __name__ == "__main__":
    main()
