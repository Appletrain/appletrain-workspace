"""Check active role IDs and binary compatibility on the isolated test host."""
import argparse
import json
import os
import subprocess
import time

from client import digest, flags, libraries, name, require, root, setup, stop


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", type=name)
    parser.add_argument("upstream")
    parser.add_argument("probes", nargs="*")
    parser.add_argument("--expect", nargs="*", default=[])
    args = parser.parse_args()
    run = root / "dedicated" / args.label
    setup(run, args.upstream, args.probes, server=True)
    cp = os.pathsep.join(map(str, libraries(True)))
    (run / "server.properties").write_text(
        "server-ip=127.0.0.1\nserver-port=0\nenable-rcon=false\nenable-query=false\nonline-mode=true\n"
        "level-type=minecraft:flat\nview-distance=3\nsimulation-distance=3\nlevel-seed=20261220\n"
        'generator-settings={"layers":[{"block":"minecraft:bedrock","height":1},'
        '{"block":"minecraft:dirt","height":2},{"block":"minecraft:grass_block","height":1}],'
        '"biome":"minecraft:plains"}\n')
    with (run / "out.log").open("w") as log:
        proc = subprocess.Popen(["java", *flags, "-Xmx1800m", "-cp", cp,
                                 "net.fabricmc.loader.impl.launch.knot.KnotServer", "nogui"],
                                cwd=run, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, text=True)
        try:
            for _ in range(240):
                require(proc.poll() is None, "Dedicated server exited during startup")
                text = (run / "out.log").read_text(errors="replace")
                if "For help, type" in text or "Done (" in text:
                    break
                time.sleep(1)
            else:
                raise TimeoutError("server start")
            for cmd in ("sre role inspect probe_a:watch", "sre role inspect probe_b:watch",
                        "sre role list --status INVALID", "sre role dump", "stop"):
                proc.stdin.write(cmd + "\n")
                proc.stdin.flush()
                time.sleep(.5)
            require(proc.wait(timeout=60) == 0, "Abnormal server exit")
        finally:
            stop(proc)
    report = run / "logs/sre-role-registry-report.json"
    data = json.loads(report.read_bytes())
    rows = data["roles"]
    statuses = {v["roleId"]: v["status"] for v in rows}
    tests = {k: v for k, v in statuses.items() if k.startswith("probe_")}
    log = (run / "out.log").read_text(errors="replace")
    failures = ("NoSuchFieldError", "NoSuchMethodError", "AbstractMethodError", "NoClassDefFoundError",
                "IncompatibleClassChangeError", "missing executioner gun drop rule")
    summary = {"roles": len(rows), "probes": tests, "registry": digest(report), "index": data["sha256"],
               "invalid": [k for k, v in statuses.items() if v == "INVALID"],
               "errors": [f for f in failures if f in log], "inputs": json.loads((run / "inputs.json").read_bytes())}
    (run / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(args.label, {k: v for k, v in summary.items() if k != "inputs"})
    require(rows and len(rows) == len(statuses), "Empty or duplicate role list")
    require(not summary["invalid"] and not summary["errors"], "Invalid roles or linkage failure")
    require(tests == {k: "ACTIVE" for k in args.expect}, "Mismatched probe registrations")


if __name__ == "__main__":
    main()
