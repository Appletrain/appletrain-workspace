"""Pre-register, run and independently recalculate a preheated FR07 pair of batches."""

import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

if __package__:
    from . import cpu_split, pilot_report, split_pilot, steady, view_budget, view_report, views
else:
    import cpu_split
    import pilot_report
    import split_pilot
    import steady
    import view_budget
    import view_report
    import views


ROOT = steady.HERE.parents[1]
BASE = "a2b772421a421e36ff71efe1ee902999f43fa31f70557207b5e27dc382fba7df"
PREVIOUS = {"plan.json": "e9a47c2eec94e98892f3db8a020d0e0f91bc382b36aa7dba53931b1fa1d9d56d",
            "inputs.json": "58870e7f85759c47ee6cdc3e8cab46802d2c51c369737c460b92b59cc567396c"}
REPORT = "d7bc5ca8f57045b2a81f3ffc263be3ae14fdb4fadeeb85b05da9b3b59610531f"
EXTRA = ("steady.py", "steady_budget.py", "guest_cpu.py", "cpu_split.py", "pilot_report.py", "split_pilot.py",
         "warmup_pilot.py")


def check(condition, error):
    if not condition:
        raise ValueError(error)


def read_locked(path, digest):
    check(views.run.digest(path) == digest, f"Changed registration or FR07 history: {path.name}")
    return view_report.read(path)


def source_hash():
    with tempfile.TemporaryDirectory() as tmp:
        return steady.fixture(Path(tmp) / "fixture")


def expected_classes(previous, reference):
    """Compute expected test output from the original classes, without changing anything on disk."""
    result = {}
    for version in ("old", "new"):
        folder = previous / version / views.SRE / "build/classes/java/gametest"
        entry, = (r for r in reference[version]["runtime"] if r.get("dir") == "build/classes/java/gametest")
        check(views.tree_hash(folder) == entry["sha256"], "Stock GameTest classes changed")
        tree = sha256()
        benchmark = folder / views.GAME_PACKAGE / "RoleViewBenchmark.class"
        for file in sorted(f for f in folder.rglob("*") if f.is_file()):
            data = file.read_bytes()
            if file == benchmark:
                old = (12000).to_bytes(4, "big")
                check(data.count(old) == 1, "Stock timeout is not unique")
                data = data.replace(old, steady.TIMEOUT.to_bytes(4, "big"))
                result["benchmark"] = sha256(data).hexdigest()
            tree.update(file.relative_to(folder).as_posix().encode() + b"\0" + sha256(data).hexdigest().encode())
        result[version] = tree.hexdigest()
    return result


def workload(windows):
    result = {}
    for row in windows:
        size = str(row["players"])
        identity = {k: row[k] for k in ("world", "phase", "loadedIdsSha256", "rosterSha256")}
        identity["config"] = row["digests"]["config/starrailexpress.json"]
        check(result.setdefault(size, identity) == identity, "Inconsistent historical workload")
    return result


def host():
    check(not any(os.environ.get(k) for k in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS")),
          "Unexpected injected Java options")
    java = Path(shutil.which("java")).resolve()
    version = subprocess.run([java, "-version"], text=True, capture_output=True, check=True).stderr.splitlines()
    return dict(java=version, system=platform.system(), osRelease=platform.release(), arch=platform.machine(),
                cpuCount=os.cpu_count(), javaSha256=views.run.digest(java),
                vmSha256=views.run.digest(java.parents[1] / "lib/server/libjvm.so"))


def historical(args):
    registered = read_locked(args.baseline, BASE)
    previous = {k: read_locked(args.previous / k, digest) for k, digest in PREVIOUS.items()}
    history = read_locked(args.baseline.parent / "perf-fr07-07.json", REPORT)
    previous["classes"] = expected_classes(args.previous, previous["inputs.json"])
    previous["workload"] = workload(history["windows"])
    plan = previous["plan.json"]
    check(views.ISOLATION_BUDGET == registered["budget"] == plan["isolationBudget"]
          and registered["benchmark"] == views.tree_hash(steady.SOURCE) == plan["script"]
          and registered["scope"] == "20-isolated" and registered["combination"] == "FR07-896a634b3a64",
          "Budget, workload or candidate changed")
    for file, digest in registered["drivers"].items():
        check(views.run.digest(ROOT / file) == digest, f"Changed original driver: {file}")
    check(registered["plans"]["06"] == [[*job, "none"] for job in views.control_schedule()]
          and registered["plans"]["07"] == [[*job, "none"] for job in views.schedule([20, 40], 8)] == plan["jobs"],
          "Changed control or trial order")
    pins = {v: views.release_pin(getattr(args, v + "_manifest").resolve()) for v in ("old", "new")}
    check(pins == plan["releasePins"] and [pins[v]["sha256"] for v in ("old", "new")] == registered["pins"],
          "Different release manifests")
    return registered, previous


def registration(original, previous, system, layout, heap):
    plan = previous["plan.json"]
    check(all(system[key] == plan[key] for key in ("java", "system", "arch", "osRelease", "cpuCount")),
          "Host or Java version changed")
    check(len(layout["available"]) == system["cpuCount"] and layout["serverCpu"] in layout["available"]
          and layout["serverCpu"] not in layout["workers"] and set(layout["workers"]) < set(layout["available"]),
          "Invalid CPU partition")
    drivers = {name: views.run.digest(steady.HERE / name) for name in EXTRA}
    options = split_pilot.vm_options(layout, heap)
    check(steady.TICKS == 6000 and steady.WARMUP == 12600 and steady.TIMEOUT == 23000,
          "Unexpected window or timeout")
    return dict(registered=BASE, previous=PREVIOUS, combination=original["combination"], scope=original["scope"],
                classes=previous["classes"], workload=previous["workload"], history=REPORT,
                budget=original["budget"], releaseApproved=False, pins=original["pins"], server=system,
                source=source_hash(), stock=original["benchmark"], drivers=drivers, layout=layout, heap=heap,
                warmup=steady.WARMUP, ticks=steady.TICKS, timeout=steady.TIMEOUT,
                vmFlags=[*views.run.VM_DEFAULTS, *views.SERVER_FLAGS, *options],
                jobs=dict(control=original["plans"]["06"], trial=original["plans"]["07"]))


def batch_plan(lock, previous, kind, digest):
    control = kind == "control"
    plan = dict(previous["plan.json"], registrationSha256=digest, script=lock["source"], layout=lock["layout"],
                vmFlags=lock["vmFlags"], warmup=lock["warmup"], ticks=lock["ticks"], jobs=lock["jobs"][kind],
                diagnosticOnly=control, repeatControls=control, phaseDrivers=lock["drivers"])
    return plan


def validate_inputs(current, previous, pins, folder):
    views.validate_inputs(current)
    for version in ("old", "new"):
        data = current[version]
        stock = previous["inputs.json"][version]
        pilot_report.original_inputs(data, stock)
        check(data["dist"] == pins[version]["files"], "Changed release after enrollment")
        check(data["fixture"]["classes"]["RoleViewBenchmark.class"] == previous["classes"]["benchmark"],
              "Expected an annotation-only timeout change")
        stage = folder / version
        steady.verify_runtime(stage, data)
        paths = (stage / "server.args").read_text(encoding="utf-8").splitlines()[1][1:-1].split(os.pathsep)
        for name, actual, ref in zip(paths, data["runtime"], stock["runtime"], strict=True):
            if ref.get("dir") == "build/classes/java/gametest":
                check(actual == dict(ref, sha256=previous["classes"][version]), "Changed GameTest classes")
            elif "dir" in ref or ref["name"] in stock["dev"]:
                check(actual == ref, "Changed L1 output or named dependency")
            else:
                check(actual["name"] == ref["name"] and
                      views.jar_content_hash(Path(name)) == actual["contentSha256"] == ref["contentSha256"],
                      "Changed remapped runtime content")


def launch(args, lock, previous, kind):
    out = (args.root / kind).resolve()
    sources = {v: getattr(args, v).resolve() for v in ("old", "new")}
    check(sources["old"] != sources["new"] and all(s != out and s not in out.parents for s in sources.values()),
          "Keep each batch outside the original workspaces")
    check(not out.exists(), "Use a fresh batch directory")
    out.mkdir()
    plan = batch_plan(lock, previous, kind, args.sha256)
    views.write(out / "plan.json", plan)
    check(steady.fixture(out / "fixture") == lock["source"], "Unexpected staged source")
    inputs = {v: steady.stage(s, out / v, plan["releasePins"][v], out / "fixture") for v, s in sources.items()}
    validate_inputs(inputs, previous, plan["releasePins"], out)
    views.write(out / "inputs.json", inputs)
    check(host() == lock["server"] and views.tree_hash(out / "fixture") == lock["source"],
          "Host or source changed during preparation")
    options = split_pilot.vm_options(lock["layout"], lock["heap"])
    results = []
    for p, n, version, fault in plan["jobs"]:
        folder = out / f"{p}-{n}-{version}-{fault}"
        with cpu_split.isolated(folder, lock["layout"]):
            window = steady.measure(out, inputs, p, n, version, extra_flags=options)
        check_threads(folder, lock["layout"])
        check_clocks(folder, lock["warmup"])
        identity = dict(window, digests={"config/starrailexpress.json": views.run.digest(
            folder / "config/starrailexpress.json")})
        check(workload([identity])[str(p)] == lock["workload"][str(p)], "Changed workload during measurement")
        results.append(window)
    for version in inputs:
        steady.verify_runtime(out / version, inputs[version])
    comparison = views.compare_controls(results) if kind == "control" else views.compare(results, [20, 40], 8)
    views.write(out / "comparison.json", comparison)
    print(kind, "finished", len(results), flush=True)


def xml_time(folder):
    timestamp = ET.parse(folder / "reports/perf.xml").find(".//testsuite").get("timestamp")
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))


def check_clocks(folder, warmup):
    with (folder / "clocks.csv").open(encoding="ascii") as stream:
        start, end = csv.DictReader(stream)
    first = int(start["server"])
    check(warmup < first <= 18000 and first % 20 == 1 and first <= 18000 < first + 6000
          and int(start["world"]) == first and int(end["world"]) == int(end["server"]) == first + 6000,
          "Wrong warmup, clocks or save interval")
    return first


def check_threads(folder, layout):
    record = pilot_report.verify_split(folder, layout)
    for phase in ("Before", "After"):
        groups = record["groups" + phase]
        check(not set(groups).intersection(("C1 Compiler", "C2 Compiler", "GC Thread", "G1")),
              "Compiler or GC pool shares the selected guest CPU")
    return record


def verify_batch(folder, lock, previous, kind, digest):
    plan = view_report.read(folder / "plan.json")
    check(plan == batch_plan(lock, previous, kind, digest), "Plan differs from the registered conditions")
    check(views.tree_hash(folder / "fixture") == lock["source"], "Changed fixture source")
    inputs = view_report.read(folder / "inputs.json")
    validate_inputs(inputs, previous, plan["releasePins"], folder)
    permitted = {"old", "new", "fixture"} | {f"{p}-{n}-{v}-{f}" for p, n, v, f in plan["jobs"]}
    check({d.name for d in folder.iterdir() if d.is_dir()} == permitted, "Extra or missing window")
    windows = []
    for p, n, v, fault in plan["jobs"]:
        raw = folder / f"{p}-{n}-{v}-{fault}"
        window = view_report.window(folder, inputs, plan, p, n, v)
        check(not any((raw / extra).exists() for extra in ("scheduler.csv", "income.csv", "vm.log", "spans.csv",
                                                            "components.csv", "perf.jfr")), "Diagnostic in trial")
        window["affinity"] = check_threads(raw, lock["layout"])
        window["digests"]["affinity.json"] = views.run.digest(raw / "affinity.json")
        window["started"] = xml_time(raw).isoformat()
        window["firstServerTick"] = check_clocks(raw, lock["warmup"])
        check(workload([window])[str(p)] == lock["workload"][str(p)], "Changed reference workload")
        config = view_report.read(raw / "config/starrailexpress.json")
        check(config["passiveMoneyAmount"] == 5 and config["passiveMoneyInterval"] == 15, "Changed passive income")
        check(window["phase"]["fullScans"] == 1650 and window["provider_calls"] == {20: 863550, 40: 3059550}[p],
              "Changed provider workload")
        windows.append(window)
    control = kind == "control"
    comparison = views.compare_controls(windows) if control else views.compare(windows, [20, 40], 8)
    check(comparison == view_report.read(folder / "comparison.json"), "Raw and saved comparison differ")
    return dict(windows=windows, comparison=comparison, pairsPerSize=8, isolationBudget=lock["budget"],
                **({"sameVersionPairsPerSize": 4} if control else {}), warmup=lock["warmup"], samplesPerWindow=6000,
                diagnosticOnly=control, aligned=True, approvedBudget=False, investigationThresholdPct=5,
                releases={v: pin["sha256"] for v, pin in plan["releasePins"].items()},
                digests={name: views.run.digest(folder / name) for name in ("plan.json", "inputs.json", "comparison.json")},
                registrationSha256=digest)


def verify_pair(args, lock, previous):
    batches = ("control", "trial")
    paths = [(args.root / kind).resolve() for kind in batches]
    reports = [verify_batch(folder, lock, previous, kind, args.sha256) for folder, kind in zip(paths, batches)]
    starts = [datetime.fromisoformat(w["started"]) for report in reports for w in report["windows"]]
    check(len({w["digests"]["ticks.csv"] for report in reports for w in report["windows"]}) == 80,
          "Duplicate raw tick measurements")
    enrolled = datetime.fromisoformat(lock["enrolledUtc"])
    check(len(starts) == 80 and enrolled < starts[0] and all(a < b for a, b in zip(starts, starts[1:])),
          "Missing enrollment, repeated or reordered XML timestamps")
    left, right = [view_report.read(path / "inputs.json") for path in paths]
    for version in ("old", "new"):
        check(left[version]["fixture"] == right[version]["fixture"]
              and views.comparable_runtime(left[version]) == views.comparable_runtime(right[version]),
              "Different prepared classpath or test classes")
    args.out.mkdir(parents=True)
    for kind, report in zip(batches, reports):
        views.write(args.out / f"{kind}.json", report)
    # Reuse the original integer/fraction decision code without rounding or pooling across windows.
    verdict = view_budget.assess(*(view_budget.unrounded(path, report) for path, report in zip(paths, reports)))
    verdict.update(registrationSha256=args.sha256,
                   reportDigests={k: views.run.digest(args.out / f"{k}.json") for k in batches})
    views.write(args.out / "budget.json", verdict)
    print(verdict["decision"], views.run.digest(args.out / "budget.json"))
    return {"pass": 0, "fail": 1, "review": 2}[verdict["decision"]]


def status(root, lock, digest):
    """Count a contiguous prefix only. Full artifact and raw-window checks are deferred to review."""
    total = tick_count = checks = leaks = 0
    for kind in ("control", "trial"):
        batch = root / kind
        if not (batch / "plan.json").is_file():
            break
        plan = view_report.read(batch / "plan.json")
        check(plan["registrationSha256"] == digest and plan["jobs"] == lock["jobs"][kind]
              and plan["isolationBudget"] == lock["budget"] and plan["script"] == lock["source"]
              and plan["vmFlags"] == lock["vmFlags"] and plan["layout"] == lock["layout"]
              and plan["diagnosticOnly"] == (kind == "control") and plan["warmup"] == lock["warmup"]
              and plan["ticks"] == lock["ticks"], "Unregistered batch or job order")
        for p, n, v, fault in plan["jobs"]:
            raw = batch / f"{p}-{n}-{v}-{fault}"
            try:
                row = view_report.read(raw / "summary.json")
                view_report.read(raw / "affinity.json")
            except (FileNotFoundError, json.JSONDecodeError):
                break
            check((row["players"], row["pair"], row["version"]) == (p, n, v)
                  and row["samples"] == lock["ticks"] and row["checks"] == 2 * lock["ticks"]
                  and type(row["leaks"]) is int and 0 <= row["leaks"] <= row["checks"],
                  "Incomplete window or invalid counters")
            total += 1
            tick_count += row["samples"]
            checks += row["checks"]
            leaks += row["leaks"]
        else:
            continue
        break
    return dict(windows=total, planned=sum(map(len, lock["jobs"].values())), ticks=tick_count,
                checks=checks, leaks=leaks, releaseApproved=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    progress = commands.add_parser("status")
    progress.add_argument("--root", required=True, type=Path)
    progress.add_argument("--lock", required=True, type=Path)
    progress.add_argument("--sha256", required=True)
    for name in ("register", "run", "review"):
        command = commands.add_parser(name)
        for flag in ("baseline", "previous", "old-manifest", "new-manifest", "lock"):
            command.add_argument("--" + flag, type=Path, required=True)
        if name == "register":
            command.add_argument("--server-cpu", type=int, required=True)
            command.add_argument("--heap", choices=("default", "fixed"), required=True)
        else:
            command.add_argument("--root", type=Path, required=True)
            command.add_argument("--sha256", required=True)
        if name == "run":
            for flag in ("old", "new"):
                command.add_argument("--" + flag, type=Path, required=True)
        if name == "review":
            command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "status":
        print(json.dumps(status(args.root, read_locked(args.lock, args.sha256), args.sha256)))
        return 0
    original, previous = historical(args)
    if args.action == "register":
        lock = registration(original, previous, host(), cpu_split.masks(args.server_cpu), args.heap)
        views.write(args.lock, dict(lock, enrolledUtc=datetime.now(timezone.utc).isoformat()))
        print("Registered", views.run.digest(args.lock))
        return 0
    lock = read_locked(args.lock, args.sha256)
    registered = registration(original, previous, lock["server"], lock["layout"], lock["heap"])
    check(lock == dict(registered, enrolledUtc=lock["enrolledUtc"]), "Registration no longer matches the runner")
    if args.action == "review":
        return verify_pair(args, lock, previous)
    check(host() == lock["server"] and cpu_split.masks(lock["layout"]["serverCpu"]) == lock["layout"],
          "Runtime environment changed after registration")
    check(not args.root.exists(), "Use a new root for the two batches")
    args.root.mkdir(parents=True)
    for kind in ("control", "trial"):
        launch(args, lock, previous, kind)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
