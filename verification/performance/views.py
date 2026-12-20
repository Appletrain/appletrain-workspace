"""Compare the same dedicated-server Role View workload in two independent workspaces."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import uuid
import zipfile

if __package__:
    from . import run
else:
    import run


HERE = Path(__file__).resolve().parent
SRE = Path("mods/star-rail-express")
HOSTS = "127.0.0.1 localhost\n::1 localhost\n"
SERVER_FLAGS = ("-Dfabric-api.gametest", "-Dfabric-api.gametest.report-file=reports/perf.xml",
                "-Djdk.net.hosts.file=loopback.hosts")
METRICS = ("p95Ms", "p99Ms", "serverThreadBytesPerTick", "jvmBytesPerTick", "view_packets", "view_bytes")
ISOLATION_BUDGET = dict(scope="isolated-only", pairs=8, metrics=list(METRICS), medianLimitPct=5,
                        sameVersionMedianAbsLimitPct=5, permissionErrors=0, releaseApproved=False)
COUNTERS = ("provider_calls", "packets", "cca_packets", "cca_bytes", "view_packets", "view_bytes",
            "grants", "checks", "hits", "denied", "shown", "withdrawn", "leaks", "viewer_targets", "denied_targets")
PERIOD = 20
MOD_COUNT = 20
GAME_PACKAGE = Path("io/wifi/starrailexpress/game")


def write(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def schedule(players, pairs):
    for count in players:
        for pair in range(1, pairs + 1):
            for version in (("old", "new") if pair % 2 else ("new", "old")):
                yield count, pair, version


def control_schedule():
    """Shuffle whole two-JVM blocks, retaining known launch order within each block."""
    normal = list(schedule([20, 40], 8))
    blocks = [normal[i:i + 2] for i in range(0, len(normal), 2)]
    for players in (20, 40):
        for version in ("old", "new"):
            for number in (9, 11):
                blocks.append([(players, number, version), (players, number + 1, version)])

    def priority(block):
        p, n, v = block[0]
        return hashlib.sha256(f"1220/{p}/{n}/{v}".encode("ascii")).digest()

    for block in sorted(blocks, key=priority):
        yield from block


def coverage(rows, players, ticks):
    """Recompute the expected window from the script, independently of the Java counters."""
    if ticks < 4 * PERIOD or ticks % PERIOD or len(rows) != ticks:
        raise ValueError("Incomplete visibility window")
    total = {key: 0 for key in COUNTERS}
    for i, row in enumerate(rows):
        if row["tick"] != i or any(row.get(k, -1) < 0 for k in COUNTERS) or row["mspt_ns"] <= 0:
            raise ValueError(f"Missing tick or invalid counter at {i}")
        if row["checks"] != 2 or row["denied"] != 1 or row["leaks"]:
            raise ValueError(f"Missing permission check or unauthorized view at {i}")
        if (row["provider_calls"] < 2 * (players - 1) or row["viewer_targets"] != players - 1
                or row["denied_targets"] != players - 1):
            raise ValueError(f"Instinct provider not exercised at {i}")
        if not (row["packets"] >= row["cca_packets"] >= row["view_packets"] >= row["shown"] + row["withdrawn"]
                and row["cca_bytes"] >= row["view_bytes"] >= row["view_packets"]):
            raise ValueError(f"Invalid packet evidence at {i}")
        for key in COUNTERS:
            total[key] += row[key]
    if not total["hits"] or not total["shown"]:
        raise ValueError("Zero visibility hits")
    for start in range(0, ticks, PERIOD):
        cycle = rows[start:start + PERIOD]
        if [r["grants"] for r in cycle] != [1] + [0] * (PERIOD - 1):
            raise ValueError(f"Missing or duplicated grant at {start}")
        for offset, row in enumerate(cycle):
            if row["hits"] != int(offset < 4):
                raise ValueError(f"Missed hit or stale authorization after invalidation at {start + offset}")
        if cycle[0]["shown"] != 1 or sum(r["shown"] for r in cycle) != 1:
            raise ValueError(f"Missing or repeated grant on wire at {start}")
        # An automatic sync can arrive one server tick after the actual invalidation.
        if sum(r["withdrawn"] for r in cycle[4:6]) != 1 or sum(r["withdrawn"] for r in cycle) != 1:
            raise ValueError(f"Missing or late withdrawal on wire at {start}")
    return total


def gc_delta(path):
    readings = {"start": {}, "end": {}}
    with path.open(encoding="ascii") as stream:
        for row in csv.DictReader(stream):
            stage = readings[row["phase"]]
            key = row["collector"]
            value = int(row["count"]), int(row["ms"])
            if not key or key in stage or min(value) < 0:
                raise ValueError("Missing or invalid GC reading")
            stage[key] = value
    before, after = readings["start"], readings["end"]
    if not before or before.keys() != after.keys():
        raise ValueError("Incomplete GC coverage")
    delta = [[n - o for o, n in zip(before[k], after[k])] for k in before]
    if min(min(pair) for pair in delta) < 0:
        raise ValueError("GC totals moved backwards")
    return {"collections": sum(row[0] for row in delta), "collectionMs": sum(row[1] for row in delta)}


def analyze(path, players, ticks, mods):
    ids = (path / "loaded.txt").read_text(encoding="utf-8").splitlines()
    loaded = set(ids)
    if len(loaded) != len(ids) or not all(ids):
        raise ValueError("Duplicated or blank loaded mod ID")
    if not set(mods).issubset(loaded):
        raise ValueError(f"Missing server mods: {sorted(set(mods) - loaded)}")
    config = json.loads((path / "config/starrailexpress.json").read_text(encoding="utf-8"))
    if config["balanceProfile"] != run.GAME_PROFILE or (path / "loopback.hosts").read_text(encoding="ascii") != HOSTS:
        raise ValueError("Server profile or hostname configuration changed")
    result = run.tick_summary(path, ticks, expected="roleviewbenchmark.activewindow")
    with (path / "ticks.csv").open(encoding="ascii") as stream:
        rows = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)]
    result.update(coverage(rows, players, ticks))
    result.update(gc_delta(path / "gc.csv"))
    result["loadedIdsSha256"] = run.digest(path / "loaded.txt")
    with (path / "roster.csv").open(encoding="utf-8") as source:
        roster = list(csv.DictReader(source))
    if len(roster) != players or len({row["uuid"] for row in roster}) != players:
        raise ValueError("Roster does not match workload")
    for i, row in enumerate(roster):
        name = f"ViewBench{i}"
        # Match Java UUID.nameUUIDFromBytes for these synthetic players.
        player_id = uuid.UUID(bytes=hashlib.md5(name.encode("ascii"), usedforsecurity=False).digest(), version=3)
        role = "starrailexpress:civilian" if i % 4 else "starrailexpress:killer"
        if (row.get("player"), row["uuid"], row.get("role")) != (name, str(player_id), role):
            raise ValueError(f"Unexpected player, UUID or role at {i}")
        if tuple(float(row[k]) for k in ("x", "y", "z")) != (1.5 + 2 * (i % 8), -60, 1.5 + 2 * (i // 8)):
            raise ValueError(f"Unexpected spawn for player {i}")
    result["rosterSha256"] = run.digest(path / "roster.csv")
    result["world"] = (path / "world.txt").read_text(encoding="ascii").strip()
    if result["world"] != "minecraft:overworld 0":
        raise ValueError(f"Unexpected map or seed: {result['world']}")
    return result


def scan_phase(path, players, ticks):
    with (path / "clocks.csv").open(encoding="ascii") as stream:
        clocks = list(csv.DictReader(stream))
    if len(clocks) != 2 or any(set(c) != {"world", "server"} for c in clocks):
        raise ValueError("Missing clock boundary")
    phase = {}
    for name in ("world", "server"):
        start = int(clocks[0][name])
        if start < 0 or int(clocks[1][name]) - start != ticks:
            raise ValueError("Non-contiguous clock")
        phase[name] = start % PERIOD
    if phase["world"] != 1:
        raise ValueError("Incorrect world clock phase")
    with (path / "ticks.csv").open(encoding="ascii") as stream:
        calls = [int(row["provider_calls"]) for row in csv.DictReader(stream)]
    if len(calls) != ticks:
        raise ValueError("Incomplete provider series")
    # Retain a digest of the entire schedule, not just an aggregate count.
    phase["fullScans"] = sum(n >= players * (players - 1) for n in calls)
    phase["schedule"] = hashlib.sha256(",".join(map(str, calls)).encode("ascii")).hexdigest()
    return phase


def compare(results, players, pairs):
    if [(x["players"], x["pair"], x["version"]) for x in results] != list(schedule(players, pairs)):
        raise ValueError("Missing, duplicated or reordered trials")
    if len({x["world"] for x in results}) != 1:
        raise ValueError("Map or seed changed")
    if len({x["loadedIdsSha256"] for x in results}) != 1:
        raise ValueError("Loaded mod list changed")
    output = {}
    for size in players:
        section = output[str(size)] = {}
        grouped = {(r["pair"], r["version"]): r for r in results if r["players"] == size}
        if len({r["rosterSha256"] for r in grouped.values()}) != 1:
            raise ValueError("Initial positions, player IDs or roles changed")
        if any("phase" in r for r in grouped.values()):
            first = grouped[1, "old"].get("phase")
            if not first or any(r.get("phase") != first for r in grouped.values()):
                raise ValueError("Clock phase or permission workload changed")
        for metric in METRICS:
            differences = []
            for pair in range(1, pairs + 1):
                old = grouped[pair, "old"][metric]
                new = grouped[pair, "new"][metric]
                if min(old, new) <= 0:
                    raise ValueError(f"No comparable baseline for {metric}")
                differences.append(100 * (new - old) / old)
            median = statistics.median(differences)
            section[metric] = {
                "pairedPct": differences, "medianPct": median, "rangePct": [min(differences), max(differences)],
                "madPct": statistics.median(abs(x - median) for x in differences),
                "investigate": median > 5, "mixedDirection": min(differences) < 0 < max(differences),
            }
    return output


def compare_controls(results):
    """Measure same-version repeat scatter separately from old/new paired effects."""
    keys = [(row["players"], row["pair"], row["version"]) for row in results]
    if keys != list(control_schedule()):
        raise ValueError("Incomplete or reordered control run")
    by_key = dict(zip(keys, results))
    ordinary = [by_key[key] for key in schedule([20, 40], 8)]
    output = compare(ordinary, [20, 40], 8)
    for p in (20, 40):
        anchor = by_key[p, 1, "old"]
        for row in (r for r in results if r["players"] == p):
            if not row.get("phase") or any(row[k] != anchor[k] for k in
                                            ("phase", "rosterSha256", "loadedIdsSha256", "world")):
                raise ValueError("Mismatched control inputs or clock")
        for metric in METRICS:
            summary = output[str(p)][metric]
            paired = summary["pairedPct"]
            summary["oldFirstMedianPct"] = statistics.median(paired[::2])
            summary["newFirstMedianPct"] = statistics.median(paired[1::2])
            repeats = {}
            for version in ("old", "new"):
                deltas = []
                for n in (9, 11):
                    first, second = (by_key[p, i, version][metric] for i in (n, n + 1))
                    if min(first, second) <= 0:
                        raise ValueError(f"No control baseline for {metric}")
                    deltas.append(100 * (second - first) / first)
                repeats[version] = deltas
            summary["sameVersionPct"] = repeats
            summary["sameVersionMedianAbsPct"] = statistics.median(
                abs(value) for values in repeats.values() for value in values)
    return output


def tree_hash(directory):
    digest = hashlib.sha256()
    for file in sorted(f for f in directory.rglob("*") if f.is_file()):
        digest.update(file.relative_to(directory).as_posix().encode() + b"\0")
        digest.update(run.digest(file).encode())
    return digest.hexdigest()


def copy_one(root, destination, pattern):
    matches = list(root.glob(pattern))
    if len(matches) != 1:
        raise ValueError(f"Expected one {pattern} in {root}, found {len(matches)}")
    source = matches[0]
    target = destination / source.relative_to(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return target


def mod_identity(jar):
    with zipfile.ZipFile(jar) as archive:
        metadata = json.loads(archive.read("fabric.mod.json"))
        return metadata["id"], metadata["version"]


def release_pin(path):
    """Read a separately retained JAR directory or the release verifier's SHA256SUMS."""
    if path.is_dir():
        sums = {jar.name: run.digest(jar) for jar in path.glob("*.jar")}
        source = "jar-directory"
        digest = hashlib.sha256("".join(f"{sums[k]}  dist/{k}\n" for k in sorted(sums)).encode("ascii")).hexdigest()
    else:
        raw = path.read_bytes()
        source, digest = "SHA256SUMS", hashlib.sha256(raw).hexdigest()
        sums = {}
        for line in raw.decode("ascii").splitlines():
            match = re.fullmatch(r"([0-9a-f]{64})  dist/([A-Za-z0-9_.+-]+\.jar)", line)
            if match is None or match[2] in sums:
                raise ValueError("Invalid or duplicated entry in release SHA256SUMS")
            sums[match[2]] = match[1]
    if len(sums) != MOD_COUNT:
        raise ValueError(f"Expected {MOD_COUNT} release hashes")
    return {"source": source, "sha256": digest, "files": sums}


def release_inputs(workspace, mods, pin):
    by_id = {m["mod_id"]: m for m in mods}
    if (len(mods) != MOD_COUNT or len(by_id) != MOD_COUNT or not {"starrailexpress", "timegap"} <= by_id.keys()
            or [m["dir"] for m in mods if m["layer"] == 1] != [SRE.as_posix()]):
        raise ValueError(f"Expected the isolated {MOD_COUNT}-mod roster")
    dist = {}
    seen = set()
    for jar in sorted((workspace / "dist").glob("*.jar")):
        mod_id, version = mod_identity(jar)
        if mod_id in seen or mod_id not in by_id or version != by_id[mod_id]["version"]:
            raise ValueError(f"Unexpected or duplicated release artifact {jar.name}")
        seen.add(mod_id)
        dist[jar.name] = run.digest(jar)
        if run.digest(workspace / by_id[mod_id]["dir"] / "build/libs" / jar.name) != dist[jar.name]:
            raise ValueError(f"Release does not match build output: {jar.name}")
    if seen != by_id.keys():
        raise ValueError("Expected one release JAR per active mod")
    if pin is not None and dist != pin["files"]:
        raise ValueError("Release artifacts differ from pinned manifest")
    return dist


def jar_content_hash(jar):
    """Loom remaps the same inputs in each copy. Ignore ZIP timestamps, retain every member's contents."""
    digest = hashlib.sha256()
    with zipfile.ZipFile(jar) as archive:
        previous = None
        for item in sorted(archive.infolist(), key=lambda entry: entry.filename):
            if item.is_dir():
                continue
            if item.filename == previous:
                raise ValueError(f"Duplicate classpath JAR entry in {jar.name}")
            previous = item.filename
            digest.update(item.filename.encode("utf-8") + b"\0")
            digest.update(hashlib.sha256(archive.read(item)).digest())
    return digest.hexdigest()


def check_l1(sre, dev_jar):
    """The test runs named classes. Compare the isolated compilation with the workspace's actual named build."""
    with zipfile.ZipFile(dev_jar) as archive:
        remaining = {name for name in archive.namelist() if name.endswith(".class")}
        for suffix in ("classes/java/main", "classes/java/api", "resources/main", "resources/api"):
            root = sre / "build" / suffix
            for file in root.rglob("*"):
                if file.is_file():
                    entry = file.relative_to(root).as_posix()
                    if entry not in archive.NameToInfo or file.read_bytes() != archive.read(entry):
                        raise ValueError(f"Staged L1 differs from its named JAR: {entry}")
                    remaining.discard(entry)
        if remaining:
            raise ValueError(f"Missing L1 classes from named build: {len(remaining)}")
    return run.digest(dev_jar)


def fixture_inputs(sre):
    classes = sre / "build/classes/java/gametest" / GAME_PACKAGE
    source = (sre / "src/gametest/java" / GAME_PACKAGE / "LifecycleGameTest.java").read_text(encoding="utf-8")
    # Only the test connection and CCA initialization are shared. Other lifecycle tests can legitimately differ.
    start = source.index("    static final class TestPlayer ")
    end = source.index("\n    @GameTest", start)
    if "public void onInitialize()" not in source[start:end]:
        raise ValueError("Missing GameTest connection initialization")
    files = [classes / "LifecycleGameTest$TestPlayer.class", classes / "RoleViewBenchmark.class",
             *sorted(classes.glob("RoleViewBenchmark$*.class"))]
    return {"connectionSource": hashlib.sha256(source[start:end].encode()).hexdigest(),
            "classes": {file.name: run.digest(file) for file in files}}


def stage_sources(workspace, destination, pin=None):
    """No Gradle invocation or writes in either input workspace."""
    destination.mkdir()
    manifest = copy_one(workspace, destination, "workspace.manifest.json")
    mods = [m for m in json.loads(manifest.read_text(encoding="utf-8"))["mods"] if m["status"] == "active"]
    dist = release_inputs(workspace, mods, pin)
    # Copy only the dependencies needed by closeout/all.init.gradle. Loom runs in the copy.
    dev_jars = {}
    for mod in mods:
        if mod["layer"] > 1:
            jar = copy_one(workspace, destination, f"{mod['dir']}/build/devlibs/*-{mod['version']}-dev.jar")
            if mod_identity(jar) != (mod["mod_id"], mod["version"]) or jar.name in dev_jars:
                raise ValueError(f"Wrong development artifact for {mod['id']}")
            dev_jars[jar.name] = run.digest(jar)
    for mod, jar in (("habitrain-core", "player-animation-lib-fabric-*-2.0.4+1.21.1.jar"),
                     ("paths-role", "geckolib-fabric-1.21.1-*-4.9.2.jar")):
        copy_one(workspace, destination, f"mods/{mod}/.gradle/loom-cache/remapped_mods/**/{jar}")
    shutil.copytree(workspace / "shared-libs", destination / "shared-libs")
    sre = destination / SRE
    shutil.copytree(workspace / SRE, sre, ignore=shutil.ignore_patterns(
        ".git", ".gradle", "build", "logs", "run", "dist", "out", ".idea"))
    return mods, dist, dev_jars


def stage(workspace, destination, pin=None):
    mods, dist, dev_jars = stage_sources(workspace, destination, pin)
    sre = destination / SRE
    cp = run.prepare(destination, False, sre=sre, source=HERE / "views")
    l1_jar, = (workspace / SRE / "build/devlibs").glob("*-dev.jar")
    l1_sha = check_l1(sre, l1_jar)
    runtime = []
    for entry in cp.read_text(encoding="utf-8").splitlines()[1].strip('"').split(os.pathsep):
        file = Path(entry)
        if file.is_dir():
            runtime.append({"dir": file.relative_to(sre).as_posix(), "sha256": tree_hash(file)})
        elif file.is_file():
            item = {"name": file.name, "sha256": run.digest(file)}
            if file.name not in dev_jars:
                item["contentSha256"] = jar_content_hash(file)
            runtime.append(item)
        elif file == sre / "build/resources/api" and not (sre / "src/api/resources").exists():
            # Loom includes the output of processApiResources even when Gradle reports NO-SOURCE.
            runtime.append({"dir": "build/resources/api", "noSource": True})
        else:
            raise ValueError(f"Missing runtime input {file}")
    if not all(runtime.count({"name": k, "sha256": v}) == 1 for k, v in dev_jars.items()):
        raise ValueError("Staged developer JAR missing from runtime classpath")
    versions = {m["mod_id"]: m["version"] for m in mods}
    return {"mods": sorted(versions), "versions": versions, "vendor": tree_hash(destination / "shared-libs"),
            "dev": dev_jars, "dist": dist, "l1Dev": l1_sha, "runtime": runtime, "fixture": fixture_inputs(sre),
            "l1Classes": tree_hash(sre / "build/classes/java/main")}


def comparable_runtime(inputs):
    result = []
    for item in inputs["runtime"]:
        if "dir" in item:
            # Only production L1 output and unrelated GameTests can change between the two copies.
            if item["dir"] in {"build/classes/java/main", "build/classes/java/api", "build/classes/java/gametest",
                               "build/resources/main", "build/resources/api"}:
                result.append((item["dir"], item.get("noSource", False)))
            else:
                result.append((item["dir"], item["sha256"]))
        elif item["name"] in inputs["dev"]:
            result.append(("dev", item["name"]))
        else:
            result.append((item["name"], item["contentSha256"]))
    return result


def validate_inputs(inputs):
    old, new = inputs["old"], inputs["new"]
    if old["mods"] != new["mods"] or old["versions"] != new["versions"] or old["vendor"] != new["vendor"]:
        raise ValueError("Different active mod sets or vendor inputs")
    if old["l1Classes"] == new["l1Classes"]:
        raise ValueError("Identical L1 implementations cannot demonstrate an old/new difference")
    if old["fixture"] != new["fixture"]:
        raise ValueError("Test connection or compiled benchmark changed")
    if comparable_runtime(old) != comparable_runtime(new):
        raise ValueError("Runtime dependencies, test resources or classpath order changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path)
    for version in ("old", "new"):
        parser.add_argument(f"--{version}-manifest", type=Path,
                            help="Retained release JAR directory or build/verification/SHA256SUMS")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--players", type=int, nargs="+", choices=[20, 40], default=[20, 40])
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--warmup", type=int, default=600)
    parser.add_argument("--ticks", type=int, default=6000)
    parser.add_argument("--smoke", action="store_true", help="One 20-player window per workspace plus two old negatives")
    parser.add_argument("--long-warmup", action="store_true", help="Diagnostic only, use 3600 warmup ticks")
    parser.add_argument("--trace-components", action="store_true", help="Diagnostic only, observe CCA and saves")
    parser.add_argument("--repeat-controls", action="store_true",
                        help="Diagnostic only, interleave eight pairs with four same-version pairs per size")
    parser.add_argument("--isolation-budget", action="store_true",
                        help="Record the pre-agreed 5 percent isolated criteria before the first launch")
    args = parser.parse_args()
    if args.isolation_budget and (args.smoke or args.trace_components or args.long_warmup
                                  or args.players != [20, 40] or args.pairs != 8
                                  or not args.old_manifest or not args.new_manifest):
        parser.error("The isolated budget requires both pins, 20 and 40 players and eight standard pairs")
    if args.repeat_controls and (args.smoke or args.trace_components or args.long_warmup or args.pairs != 8
                                 or not args.old_manifest or not args.new_manifest):
        parser.error("Repeat controls require --pairs 8, two release pins and a separate batch")
    if args.trace_components and (args.smoke or args.long_warmup):
        parser.error("Use a separate batch for annotated saves and component traffic")
    if args.smoke and args.long_warmup:
        parser.error("Long warmup cannot be mixed with smoke windows")
    if args.smoke:
        args.players, args.pairs, args.warmup, args.ticks = [20], 1, 40, 80
    elif (not args.new or sorted(args.players) != [20, 40] or args.pairs < 3 or args.warmup != 600
          or args.ticks != 6000):
        parser.error("H03 requires --new, 20 and 40 players, >=3 pairs, 600 warmup and 6000 sampled ticks")
    if args.long_warmup:
        args.warmup = 3600
    sources = {"old": args.old.resolve()}
    if args.new:
        sources["new"] = args.new.resolve()
        if sources["new"] == sources["old"]:
            parser.error("Provide distinct workspaces")
    elif args.new_manifest:
        parser.error("--new-manifest requires --new")
    pins = {}
    for version, source in sources.items():
        path = getattr(args, version + "_manifest")
        if path and path.resolve() == (source / "dist").resolve():
            parser.error("Use a retained independent JAR directory, not the workspace's own dist")
        pins[version] = release_pin(path) if path else None
    out = args.out.resolve()
    if any(src in out.parents or src == out for src in sources.values()):
        parser.error("Keep the output outside both workspaces")
    out.mkdir(parents=True)
    jobs = list(control_schedule() if args.repeat_controls else schedule(args.players, args.pairs))
    jobs = [(p, n, v, "none") for p, n, v in jobs if v in sources]
    if args.smoke:
        jobs += [(20, 1, "old", fault) for fault in ("no-grants", "skip-invalidation")]
    base_flags = list(SERVER_FLAGS)
    if args.trace_components:
        base_flags.append("-Dperf.diagnostics=true")
    plan = {
        "profile": run.GAME_PROFILE, "map": "GameTest EMPTY_STRUCTURE overworld seed 0", "script": tree_hash(HERE / "views"),
        "driver": {p.name: run.digest(p) for p in (HERE / "views.py", HERE / "run.py", HERE / "perf.init.gradle",
                                                   HERE.parent / "closeout/all.init.gradle")},
        "roles": "one killer and three civilians per block of four", "smoke": args.smoke,
        "java": subprocess.run(["java", "-version"], capture_output=True, text=True, check=True).stderr.splitlines(),
        "system": platform.system(), "arch": platform.machine(), "cpuCount": os.cpu_count(),
        "osRelease": platform.release(), "cpu": platform.processor() or platform.machine(),
        "vmFlags": [*run.VM_DEFAULTS, *base_flags], "hosts": HOSTS, "warmup": args.warmup, "ticks": args.ticks,
        "jobs": jobs, "investigationThresholdPct": 5, "approvedBudget": False,
        "releasePins": pins, "bothReleasesPinned": bool(pins.get("old") and pins.get("new")),
        "worldPhase": 1, "diagnosticOnly": args.long_warmup or args.trace_components,
        "traceComponents": args.trace_components,
    }
    if args.repeat_controls:
        plan.update(diagnosticOnly=True, repeatControls=True)
    if args.isolation_budget:
        plan["isolationBudget"] = ISOLATION_BUDGET
    write(out / "plan.json", plan)
    inputs = {version: stage(src, out / version, pins[version]) for version, src in sources.items()}
    write(out / "inputs.json", inputs)
    if tree_hash(HERE / "views") != plan["script"]:
        raise ValueError("Benchmark changed during preparation")
    if len(inputs) == 2:
        validate_inputs(inputs)
    results = []
    for players, pair, version, fault in jobs:
        folder = out / f"{players}-{pair}-{version}-{fault}"
        folder.mkdir()
        print(f"Running {folder.name}", flush=True)
        (folder / "loopback.hosts").write_text(HOSTS, encoding="ascii")
        flags = [*base_flags, f"-Dperf.players={players}", f"-Dperf.warmup={args.warmup}",
                 f"-Dperf.ticks={args.ticks}", f"-Dperf.fault={fault}"]
        write(folder / "launch.json", {"flags": [*run.VM_DEFAULTS, *flags], "gameArgs": ["nogui"],
                                       "classpathSha256": run.digest(out / version / "server.args")})
        run.run_java(folder, out / version / "server.args", False, flags, ["nogui"], False,
                     sre=out / version / SRE)
        try:
            summary = analyze(folder, players, args.ticks, inputs[version]["mods"])
        except ValueError as error:
            expected = {"no-grants": "Zero visibility hits",
                        "skip-invalidation": "Missed hit or stale authorization after invalidation at 44"}
            if str(error) != expected.get(fault):
                raise
            write(folder / "rejected.json", {"fault": fault, "reason": str(error)})
            continue
        if fault != "none":
            raise ValueError(f"Negative control was accepted: {fault}")
        summary.update(players=players, pair=pair, version=version, phase=scan_phase(folder, players, args.ticks))
        write(folder / "summary.json", summary)
        results.append(summary)
    if not args.smoke:
        comparison = compare_controls(results) if args.repeat_controls else compare(results, args.players, args.pairs)
        write(out / "comparison.json", comparison)
    print("Smoke and negative controls complete" if args.smoke else "Paired measurements ready for review")


if __name__ == "__main__":
    main()
