"""Exercise real client connections against a loopback-only GameTest on the QA host."""
import argparse
from contextlib import ExitStack
import json
import os
import socket
import subprocess
import time
import xml.etree.ElementTree as ET

from client import digest, display, flags, launch, libraries, name, preset, require, root, setup, stop


def dedicated(run, opts):
    cp = os.pathsep.join(map(str, libraries(True)))
    (run / "server.properties").write_text(
        "server-ip=127.0.0.1\nserver-port=0\nonline-mode=true\nenable-rcon=false\nenable-query=false\n"
        "view-distance=3\nsimulation-distance=3\n")
    (run / "world").mkdir(exist_ok=True)
    maps = [{"id": "pair", "displayName": "Pair", "mincount": 2, "maxcount": 10, "canSelect": True,
             "description": "Pair", "color": "0xFFFFFFFF", "gameModes": []}]
    vote_maps = run / "world/train_vote_maps.json"
    if not vote_maps.exists():
        vote_maps.write_text(json.dumps({"maps": maps}))
    args = ["java", *flags, "-Xmx2048m", "-Djava.awt.headless=true", "-Dfabric-api.gametest",
            "-Dfabric-api.gametest.report-file=reports/pair.xml", *opts, "-cp", cp,
            "net.fabricmc.loader.impl.launch.knot.KnotServer", "nogui"]
    with (run / "out.log").open("w") as log:
        return subprocess.Popen(args, cwd=run, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)


def summary(folder, suite, who):
    path = folder / who
    marker = path / ("shop.txt" if suite == "shop" else "passed")
    text = marker.read_text() if marker.exists() else ""
    require(text.splitlines()[:1] == (["PASS"] if suite == "shop" else ["ok"]), f"No PASS from {who}")
    values = {"inputs": json.loads((path / "inputs.json").read_bytes()), "result": text}
    if suite == "views" and who != "server":
        values["views"] = [(path / f"ack-{i}").read_text() for i in range(1, 10)]
        require(len(set(values["views"])) == 9, "Missing view checkpoint")
    if (path / "observed.txt").is_file():
        values["observed"] = (path / "observed.txt").read_text().splitlines()
    return values


def catalog(folder):
    def same(file, include_server=True):
        sides = ["pair_one", "pair_two"]
        if include_server:
            sides.append("server")
        values = [(folder / side / file).read_text() for side in sides]
        require(values[0] and len(set(values)) == 1, f"Inconsistent {file}")
        return values[0]

    rows = same("declarations.txt").splitlines()
    duel = [row for row in rows if row.startswith("state=habi_role_port:moon_duel_view:")]
    require(len(duel) == 1 and duel[0].endswith(":net.minecraft.class_2487"), "State schema")
    snapshots = {k: same(k) for k in ("initial", "changed", "restored")}
    require(len(set(snapshots.values())) == 3, "Stale catalog revision")
    require((folder / "pair_two/rejoined").read_text() == snapshots["changed"], "Reconnect saw stale catalog")
    replays = [same(f"replay{n}", False) for n in (1, 2)]
    require(len(set(replays)) == 2, "Replayed previous round")
    return {"declaration_rows": len(rows), "providers": same("providers.txt", False).splitlines(),
            "snapshots": snapshots, "replays": replays, "human": False}


def check_clean_world(server):
    """A previous test-only overlay cannot be part of a recoverable world."""
    require(not (server / "world/datapacks/pair_catalog").exists(), "Stale QA role pack in saved world")


def run_test(args):
    folder = root / "pairs" / args.label
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    props = [f"-Dpair.port={port}", "-Dpair.profile=" + preset, "-Dprobe.variant=" + args.variant]
    late = {"both_ab": "probe_b", "both_ba": "probe_a", "both_late": "probe_z"}
    if args.variant in late:
        props.append("-Dfabric.debug.loadLate=" + late[args.variant])
    if args.other:
        props.append("-Dshop.other=true")
    players = ["SreFirst", "SreSecond"]
    if args.suite == "shop":
        players = ["SreBuyer"] + (["SreOther"] if args.other else [])
    elif args.suite == "pair":
        players = ["pair_one", "pair_two"]
    elif args.suite == "reverse":
        players = ["SreFirst"]
    api, = (root / "inbox").glob("fabric-gametest-api-v1-*.jar")
    extras = [args.test, api.name, *args.roles]
    server = folder / "server"
    setup(server, "base" if args.suite == "reverse" else args.upstream, extras, server=True)
    if args.seed:
        from recovery import load_seed
        recovery_started = time.monotonic()
        timing = {}
        keys = load_seed(folder, args.seed, args.backup_sha256, args.recover)
        timing["seeded"] = time.monotonic() - recovery_started
        props.append("-Dpair.previous=" + ",".join(keys))
        if args.check_purchases:
            props.append("-Dpair.checkPurchases=true")
        if args.recover:
            from recovery import apply_restore
            apply_restore(folder, server, "server", extras)
            props.append("-Dpair.legacyRecovery=true")
    if args.suite == "pair":
        check_clean_world(server)
    with ExitStack() as stack:
        processes = {"server": dedicated(server, props)}
        stack.callback(stop, processes["server"])
        deadline = time.monotonic() + args.timeout
        while time.monotonic() < deadline:
            if args.seed:
                for stage, marker in (("listening", "server/listening"), ("joined", "pair_two/joined"),
                                      ("catalog", "server/restored"), ("vote", "server/anchor-start"),
                                      ("first", "server/match1"), ("second", "server/match2")):
                    if stage in timing:
                        continue
                    if not (folder / marker).is_file():
                        break
                    if stage == "joined" and not (folder / "pair_one/joined").is_file():
                        break
                    timing[stage] = time.monotonic() - recovery_started
            for who, proc in processes.items():
                if proc.poll() is not None:
                    require(proc.returncode == 0, f"{who} exited with {proc.returncode}")
                    summary(folder, args.suite, who)
            if len(processes) == 1 and (server / "listening").exists():
                print(args.label, "listening", flush=True)
                for who, username in zip(("pair_one", "pair_two"), players):
                    run = folder / who
                    setup(run, "base" if args.legacy else args.upstream, extras)
                    if args.recover:
                        apply_restore(folder, run, "client", extras)
                    env = stack.enter_context(display())
                    opts = props + (["-Dshop.legacy=true"] if args.legacy else [])
                    processes[who] = launch(run, username, env, opts)
                    stack.callback(stop, processes[who])
            if len(processes) == 1 + len(players) and all(p.poll() is not None for p in processes.values()):
                break
            time.sleep(.4)
        else:
            raise TimeoutError(args.label)
        report = server / "reports/pair.xml"
        cases = ET.parse(report).findall(".//testcase")
        require(all(proc.returncode == 0 for proc in processes.values()), "Nonzero exit")
        require(len(cases) == 1 and not any(x.tag in ("failure", "error", "skipped") for x in cases[0]),
                "Empty, failed or skipped GameTest")
        evidence = {k: summary(folder, args.suite, k) for k in processes}
        evidence["test"] = {"name": cases[0].get("name"), "xml": digest(report), "variant": args.variant}
        if args.suite == "pair":
            check_clean_world(server)
            require((server / "completed-pair-catalog/pack.mcmeta").is_file(), "Missing retired role overlay")
            evidence["catalog"] = catalog(folder)
            if args.check_purchases:
                from recovery import purchases
                evidence["purchases"] = purchases(folder, evidence["catalog"]["replays"])
        (folder / "summary.json").write_text(json.dumps(evidence, indent=2) + "\n")
        if args.seed:
            from recovery import finish
            finish(folder, args.seed, args.backup_sha256)
            require("second" in timing, "Incomplete recovery timing")
            timing["reconciled"] = time.monotonic() - recovery_started
            with (folder / "timing.json").open("x") as stream:
                json.dump(timing, stream)
        print(args.label, "PASS", cases[0].get("name"), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", type=name)
    parser.add_argument("suite", choices=("views", "shop", "reverse", "pair", "challenge"))
    parser.add_argument("upstream")
    parser.add_argument("test", type=name)
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument("--other", action="store_true")
    parser.add_argument("--roles", nargs="*", default=[], type=name)
    parser.add_argument("--variant", default="standard", type=name)
    parser.add_argument("--timeout", type=int, default=470)
    parser.add_argument("--seed", type=name, help="T34 backup label")
    parser.add_argument("--check-purchases", action="store_true", help="Change roles and spend the test task award")
    parser.add_argument("--backup-sha256", help="Separately held SHA-256 of T34 index")
    parser.add_argument("--recover", type=name, help="Prior failed candidate session whose records are preserved")
    args = parser.parse_args()
    require(bool(args.seed) == bool(args.backup_sha256) and (not args.seed or args.suite == "pair")
            and (not (args.recover or args.check_purchases) or args.seed), "Incomplete T34 recovery arguments")
    require(not (args.legacy or args.other) or args.suite == "shop", "Shop option on non-shop test")
    run_test(args)


if __name__ == "__main__":
    main()
