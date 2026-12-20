"""Run late elimination and interrupted purchase checks in dedicated server JVMs."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

if __package__:
    from .trial import classpaths, run, views
else:
    from trial import classpaths, run, views

SOURCE = Path(__file__).resolve().with_suffix("")
CHECKS = ("sample99", "sample100", "sample101", "crossDimensionDenied", "clearHidesHistory",
          "fivePassiveRewinds", "activeThenLethal", "secondLethal", "priorSessionIntact", "offlineNoMove",
          "offlineNoSession", "offlineNoCharge", "aliveBeforeExpiry", "resolvedAfterExpiry", "sourceEliminated",
          "sourceDisconnected", "sourceAlive", "sourceMissing", "historyEmpty", "ordinaryDeathControl", "noSkillOnEmptyHistory",
          "noPassiveOnEmptyHistory", "priorGraceCleared")


def check(folder, profile, mods, success):
    """Only report known negative observations after a complete test, never a startup failure."""
    if (folder / "loopback.hosts").read_text(encoding="ascii") != views.HOSTS:
        raise ValueError("Wrong loopback hosts")
    if json.loads((folder / "config/starrailexpress.json").read_bytes())["balanceProfile"] != profile:
        raise ValueError("Wrong profile")
    loaded = (folder / "loaded.txt").read_text(encoding="utf-8").splitlines()
    if (len(set(loaded)) != len(loaded) or not set(mods).issubset(loaded)
            or "appletrain_timegap_reactions" not in loaded or any(name.startswith("probe_") for name in loaded)):
        raise ValueError("Missing or duplicated mod")
    xml = folder / "reports/perf.xml"
    suite = ET.parse(xml).getroot()
    tests = suite.findall(".//testcase")
    if (suite.tag != "testsuite" or len(tests) != 1 or tests[0].get("name") != "timegapreactiontest.lethalwindow"
            or suite.findall(".//error") or suite.findall(".//skipped")
            or len(suite.findall(".//failure")) != (0 if success else 1)):
        raise ValueError("Unexpected reaction GameTest")
    lines = (folder / "checks.txt").read_text(encoding="ascii").splitlines()
    if len(lines) != len(CHECKS) or any(line not in (k + "=true", k + "=false") for k, line in zip(CHECKS, lines)):
        raise ValueError("Incomplete or reordered reaction checks")
    failed = [key for key, line in zip(CHECKS, lines) if line.endswith("=false")]
    if success:
        run.check_gametest(folder, "timegapreactiontest.lethalwindow")
        if failed:
            raise ValueError("False flag on successful exit")
    elif (not failed or len(tests[0]) != 1 or tests[0][0].tag != "failure"
          or not re.fullmatch(r"\(-?\d+, *-?\d+, *-?\d+\) See failed checks\.txt flags",
                              tests[0][0].get("message", ""))):
        raise ValueError("Unexpected server failure, see run.log and perf.xml")
    return dict(profile=profile, passed=success, failed=failed, sha256={
        file: run.digest(folder / file) for file in ("launch.json", "loaded.txt", "checks.txt", "reports/perf.xml",
                                                    "config/starrailexpress.json", "loopback.hosts", "run.log")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--experimental-timegap-dev", action="append", type=Path, default=[])
    args = parser.parse_args()
    root, out = args.workspace.resolve(), args.out.resolve()
    if out == root or root in out.parents or out.exists():
        parser.error("Supply a fresh output outside the original inputs")
    pin = views.release_pin(args.manifest)
    mods, dist, dev = views.stage_sources(root, out, pin)
    sre = out / views.SRE
    cp = run.prepare(out, False, sre=sre, source=SOURCE)
    original, = (root / views.SRE / "build/devlibs").glob("*-dev.jar")
    jobs = {}
    for index, trial in enumerate([None, *args.experimental_timegap_dev]):
        target = out / (f"trial-{index}" if trial else "original")
        target.mkdir()
        path = classpaths(target, cp, dev, trial)[True]
        jobs[target.name] = dict(experimental=bool(trial), classpath=run.digest(path),
                                 replacement=run.digest(trial) if trial else None)
    inputs = dict(dist=dist, pin=pin["sha256"], dev=dev, l1Dev=views.check_l1(sre, original),
                  fixture=views.tree_hash(SOURCE), driver=run.digest(Path(__file__)),
                  runs=jobs, checks=CHECKS, releaseEligible=False)
    views.write(out / "inputs.json", inputs)
    results = {}
    for index, (label, job) in enumerate(jobs.items()):
        target = out / label
        path = target / "experimental.args" if index else cp
        results[label] = []
        for profile in ("CLASSIC", "PRODUCTION_V5"):
            if job["classpath"] != run.digest(path) or (index and job["replacement"] != run.digest(
                    args.experimental_timegap_dev[index - 1])):
                raise ValueError("Changed input")
            folder = target / profile
            folder.mkdir()
            (folder / "loopback.hosts").write_text(views.HOSTS, encoding="ascii")
            flags = [*views.SERVER_FLAGS, f"-Dtrial.profile={profile}"]
            launch = dict(flags=flags, classpathSha256=job["classpath"])
            views.write(folder / "launch.json", launch)
            print("Running", label, profile, flush=True)
            try:
                run.run_java(folder, path, False, flags, ["nogui"], False, sre=sre, profile=profile)
                success = True
            except subprocess.CalledProcessError:
                success = False
            if json.loads((folder / "launch.json").read_bytes()) != launch or run.digest(path) != job["classpath"]:
                raise ValueError("Launcher or classpath changed")
            result = check(folder, profile, [m["mod_id"] for m in mods], success)
            print("Failed checks", result["failed"], flush=True)
            results[label].append(result)
    if len({r["sha256"]["loaded.txt"] for batch in results.values() for r in batch}) != 1:
        raise ValueError("Inconsistent loaded mod lists")
    views.write(out / "results.json", dict(inputs=run.digest(out / "inputs.json"), results=results))
    if any(not row["passed"] for batch in results.values() for row in batch):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
