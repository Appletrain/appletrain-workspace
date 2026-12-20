"""Run the timegap addition and removal in separate, disposable dedicated-server JVMs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from verification.performance import run, views


def classpaths(output, cp, dev, experiment=None):
    """Drop exactly one pinned development JAR. Refuse ambiguous or stale inputs."""
    args = cp.read_text(encoding="utf-8").splitlines()
    if len(args) != 2 or args[0] != "-classpath" or not args[1].startswith('"') or not args[1].endswith('"'):
        raise ValueError("Unexpected Loom classpath")
    entries = args[1][1:-1].split(os.pathsep)
    for name, digest in dev.items():
        hits = [Path(e) for e in entries if Path(e).name == name]
        if len(hits) != 1 or run.digest(hits[0]) != digest:
            raise ValueError(f"Missing, duplicated or changed development JAR {name}")
    removed = [e for e in entries if Path(e).name in dev and views.mod_identity(Path(e))[0] == "timegap"]
    if len(removed) != 1:
        raise ValueError("Expected one timegap development JAR")
    def write_args(name, items):
        target = output / name
        target.write_text('-classpath\n"' + os.pathsep.join(items) + '"\n', encoding="utf-8")
        return target

    with_mod = cp
    if experiment is not None:
        retained = Path(removed[0])
        experiment = experiment.resolve(strict=True)
        if (experiment.name != retained.name or any(c in str(experiment) for c in (os.pathsep, '"', '\n', '\r'))
                or views.mod_identity(experiment) != views.mod_identity(retained)
                or run.digest(experiment) == dev[retained.name]):
            raise ValueError("Expected a distinct timegap development build matching the pinned ID and version")
        with_mod = write_args("experimental.args", (str(experiment) if e == removed[0] else e for e in entries))
    without = write_args("without.args", (e for e in entries if e not in removed))
    return {True: with_mod, False: without}


def verify(folder, profile, installed, mods):
    run.check_gametest(folder, "migrationgametest.extensionlifecycle")
    loaded = (folder / "loaded.txt").read_text(encoding="utf-8").splitlines()
    expected = set(mods) if installed else set(mods) - {"timegap"}
    if len(loaded) != len(set(loaded)) or set(loaded) & set(mods) != expected:
        raise ValueError("Unexpected mod roster in server")
    actual = (folder / "catalogue.txt").read_text(encoding="utf-8").split()
    count = (258 if profile == "CLASSIC" else 260) + (2 if installed else 0)
    if actual != [profile, str(count), "4" if installed else "0"]:
        raise ValueError("Unexpected role or item catalogue")
    config = json.loads((folder / "config/starrailexpress.json").read_text(encoding="utf-8"))
    if config["balanceProfile"] != profile or (folder / "loopback.hosts").read_text(encoding="ascii") != views.HOSTS:
        raise ValueError("Preset or local hostname configuration changed")
    return {"profile": profile, "timegap": installed, "roles": count, "items": int(actual[2]),
            "workspaceMods": len(expected), "loadedSha256": run.digest(folder / "loaded.txt"),
            "xmlSha256": run.digest(folder / "reports/perf.xml")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--check-boundaries", action="store_true",
                        help="Check immediate next-round rewinds and failed purchases in both presets")
    parser.add_argument("--experimental-timegap-dev", type=Path,
                        help="Substitute a trial dev JAR only at runtime. Results are ineligible for the pinned set.")
    args = parser.parse_args()
    root, out = args.workspace.resolve(), args.out.resolve()
    if out == root or root in out.parents or out.exists():
        parser.error("Use a fresh directory outside the input workspace")
    pin = views.release_pin(args.manifest)
    mods, dist, dev = views.stage_sources(root, out, pin)
    sre = out / views.SRE
    cp = run.prepare(out, False, sre=sre, source=HERE)
    experiment = args.experimental_timegap_dev
    paths = classpaths(out, cp, dev, experiment)
    l1_jar, = (root / views.SRE / "build/devlibs").glob("*-dev.jar")
    inputs = {"dist": dist, "pin": pin["sha256"], "dev": dev, "l1Dev": views.check_l1(sre, l1_jar),
              "java": views.tree_hash(HERE / "java"), "resources": views.tree_hash(HERE / "resources"),
              "script": run.digest(Path(__file__)), "shared": views.tree_hash(out / "shared-libs")}
    if experiment:
        inputs["experiment"] = {"jar": experiment.name, "pinned": dev[experiment.name],
                                "replacement": run.digest(experiment), "releaseEligible": False}
    views.write(out / "inputs.json", inputs)
    results, failed = [], []
    for profile in ("CLASSIC", "PRODUCTION_V5"):
        for installed, path in paths.items():
            if args.check_boundaries and not installed:
                continue
            if experiment and run.digest(experiment) != inputs["experiment"]["replacement"]:
                raise ValueError("Changed timegap experiment")
            folder = out / (profile + ("-installed" if installed else "-removed"))
            print(folder.name, flush=True)
            folder.mkdir()
            (folder / "loopback.hosts").write_text(views.HOSTS, encoding="ascii")
            flags = [*views.SERVER_FLAGS, f"-Dtrial.installed={str(installed).lower()}", f"-Dtrial.profile={profile}"]
            if args.check_boundaries:
                flags.append("-Dtrial.boundaries=true")
            views.write(folder / "launch.json", dict(flags=flags, classpathSha256=run.digest(path)))
            try:
                run.run_java(folder, path, False, flags, ["nogui"], False, sre=sre, profile=profile)
            except subprocess.CalledProcessError:
                if not args.check_boundaries:
                    raise
                failed.append(profile)
                continue
            results.append(verify(folder, profile, installed, [m["mod_id"] for m in mods]))
    if failed:
        raise ValueError(f"Failed boundary checks in {failed}, see each reports/perf.xml and run.log")
    views.write(out / "results.json", {"inputs": run.digest(out / "inputs.json"), "results": results,
                                       "boundaries": args.check_boundaries, "experimental": bool(experiment)})
    print("Verified boundary checks" if args.check_boundaries else "Verified both presets with and without timegap")


if __name__ == "__main__":
    main()
