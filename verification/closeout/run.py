"""Sequential, offline local acceptance after a complete workspace build."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from loopback import npc_peer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOGS = ROOT / "build/closeout/logs"
SRE = ROOT / "mods/star-rail-express"
WRAPPER = "gradlew.bat" if os.name == "nt" else "./gradlew"
BASE = ["--offline", "--no-daemon", "--max-workers=4", "--console=plain"]
INIT = ["-I", "../../verification/closeout/all.init.gradle"]


def run(label, command, cwd=ROOT):
    log = LOGS / (label + ".log")
    print(f"Running {label} -> {log.relative_to(ROOT)}", flush=True)
    with log.open("w", encoding="utf-8") as output:
        result = subprocess.run(command, cwd=cwd, stdout=output, stderr=subprocess.STDOUT)
    text = log.read_text(encoding="utf-8", errors="replace")
    if result.returncode:
        print("\n".join(text.splitlines()[-24:]), file=sys.stderr)
        raise SystemExit(f"{label} failed, see {log.relative_to(ROOT)}")
    return text


def cases(path):
    tests = ET.parse(path).findall(".//testcase")
    if not tests or any(t.find("failure") is not None or t.find("error") is not None for t in tests):
        raise ValueError(f"Missing or failed GameTests in {path}")
    return len(tests)


def server_result(log, profile):
    if any(log.count(f"[acceptance] shot broken={broken} count=1") != 1 for broken in ("true", "false")):
        raise ValueError(f"Missing gun drop execution check for {profile}")
    step_four = sorted(re.findall(r"\[acceptance\] (T2[5-9]) .+ passed$", log, re.MULTILINE))
    if step_four != ["T25", "T26", "T27", "T28", "T29", "T29"] or log.count("NPC AI service initialized!") != 1:
        raise ValueError(f"Incomplete or duplicate step 4 checks for {profile}: {step_four}")
    if "missing executioner gun drop rule" in log or log.count("[webbridge] 已连接网站后端") != 2:
        raise ValueError(f"Unexpected provider or website connection count for {profile}")
    step_three = sorted(re.findall(r"\[acceptance\] (T2[1-3]) .+ passed$", log, re.MULTILINE))
    if step_three != ["T21", "T22", "T23"]:
        raise ValueError(f"Incomplete Suika verification for {profile}: {step_three}")
    step_two = sorted(re.findall(r"\[acceptance\] (T1[3-9]|T20) .+ passed(?: twice)?$", log, re.MULTILINE))
    if step_two != [f"T{i}" for i in range(13, 21)]:
        raise ValueError(f"Missing or duplicate step 2 checks for {profile}: {step_two}")
    roster = re.search(rf"\[acceptance\] profile={profile} roles=(\d+) blocked_checks=(\d+)", log)
    ticks = re.findall(r"\[acceptance\] synthetic=(\d+) n=(\d+) p50_us=(\d+) p95_us=(\d+) max_us=(\d+)", log)
    if not roster or [int(t[0]) for t in ticks] != [2, 4, 8, 12, 20, 40] or any(t[1] != "100" for t in ticks):
        raise ValueError(f"Incomplete roster or synthetic load samples for {profile}")
    ids = re.findall(r"\[acceptance\] role=(\S+) selectable=", log)
    if len(ids) != len(set(ids)) or len(ids) != int(roster[1]):
        raise ValueError(f"Missing or duplicate roles for {profile}")
    return {"roles": len(ids), "blocked_checks": int(roster[2]), "step_two": step_two, "step_three": step_three,
            "step_four": sorted(set(step_four)), "npc_handshakes": 2,
            "synthetic": [dict(zip(("players", "samples", "p50_us", "p95_us", "max_us"), map(int, t))) for t in ticks]}


def client_result(log):
    if "[acceptance] Suika client HUD bindings and labels passed" not in log:
        raise ValueError("Missing client Suika HUD check")
    replays = re.findall(r"\[acceptance\] replay READY (\S+)", log)
    ledger = Counter(re.findall(r"\[acceptance\] (\w+) delta=", log))
    joins = log.count("[acceptance] joined local multiplayer ")
    switches = log.count("[acceptance] switching to singleplayer ")
    if (len(replays) != 6 or len(set(replays)) != 6 or len(ledger) != 13
            or set(ledger.values()) != {6} or joins != 5 or switches != 5):
        raise ValueError("Incomplete replay, ledger or session coverage")
    return {"replays": replays, "ledger": ledger, "transitions": joins + switches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headless", action="store_true", help="Skip both graphical clients")
    args = parser.parse_args()
    LOGS.mkdir(parents=True, exist_ok=True)
    summary = LOGS.parent / "acceptance.json"
    summary.write_text('{"status":"started"}\n', encoding="utf-8")
    run("scripts", [sys.executable, "-B", "-m", "unittest", "discover", "-s", "scripts", "-p", "test_*.py"])
    run("production", [sys.executable, "-B", str(HERE / "production.py")])
    checksum = ROOT / "build/verification/SHA256SUMS"
    original = checksum.read_bytes()
    run("hooks", [WRAPPER, "verifyProductionMixins", "-Ps0RuntimeDir=../../build/closeout/production",
                  "-Ps0Dedicated=true", *BASE], ROOT / "mods/habitrain-core")
    run("lifecycle", [WRAPPER, "runServer", "-PlifecycleGameTest", *BASE], SRE)
    results = {"lifecycle": cases(SRE / "build/lifecycle-world/reports/lifecycle.xml")}
    for profile in ("PRODUCTION_V5", "CLASSIC"):
        label = "cheese-only" if profile == "PRODUCTION_V5" else "cheese-classic"
        optional = run(label, [WRAPPER, "runServer", "-PlifecycleGameTest", "-PcheeseOnly",
                               f"-PbalanceProfile={profile}", *INIT, *BASE], SRE)
        if optional.count("missing executioner gun drop rule") != int(profile == "PRODUCTION_V5"):
            raise ValueError(f"Incorrect missing vanilla_override diagnostic for {profile}")
        results[label.replace("-", "_")] = cases(SRE / "build/closeout-cheese-only/reports/closeout.xml")
        with npc_peer() as port:
            log = run(profile, [WRAPPER, "runServer", "-PlifecycleGameTest", f"-PbalanceProfile={profile}",
                                f"-PcloseoutBridgePort={port}", *INIT, *BASE], SRE)
        cases(SRE / f"build/closeout-server-{profile}-loopback/reports/closeout.xml")
        results[profile] = server_result(log, profile)
    if not args.headless:
        log = run("client", [WRAPPER, "runClient", "-PlifecycleClientTest", *INIT, *BASE], SRE)
        results["client"] = client_result(log)
    run("final", [sys.executable, "-B", "scripts/verify_workspace.py"])
    if original != checksum.read_bytes():
        raise ValueError("Release JARs changed during acceptance")
    results["status"] = "headless-only" if args.headless else "local-pass"
    results["artifacts"] = original.decode("ascii").splitlines()
    summary.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"{results['status']} -> {summary.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
