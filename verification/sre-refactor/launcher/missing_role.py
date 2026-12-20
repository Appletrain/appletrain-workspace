"""F01 negative control. Drop one descriptor only in a separate copy of a test mod."""
import argparse
import json
import subprocess
import sys
import zipfile
from client import digest, name, require, root


def run(args):
    base = root / "inbox"
    source = base / args.probe
    stripped = base / (args.label + "-incomplete.jar")
    file = "data/probe_a/sre_roles/watch.json"
    with zipfile.ZipFile(source) as jar:
        mod = json.loads(jar.read("fabric.mod.json"))
        require(mod["id"] == "probe_a" and mod["custom"]["appletrain:verification"] is True, "Expected test role")
        require(jar.namelist().count(file) == 1 and "assets/probe_a/sre_roles/watch.json" in jar.namelist(),
                "Expected both role resources")
        with zipfile.ZipFile(stripped, "x") as out:
            for item in jar.infolist():
                if item.filename != file:
                    out.writestr(item, jar.read(item))
    process = subprocess.run([sys.executable, "-B", base / "server.py", args.label, args.upstream, stripped.name])
    folder = root / "dedicated" / args.label
    report = json.loads((folder / "summary.json").read_bytes())
    require(not report["errors"] and set(report["invalid"]) <= {"probe_a:watch"}, "Unexpected baseline error")
    require(report["probes"] in ({}, {"probe_a:watch": "INVALID"}), "Incomplete provider was accepted")
    require(process.returncode == int(bool(report["invalid"])), "Unexpected process result")
    require("Missing behavior descriptor " + file in (folder / "out.log").read_text(errors="replace"),
            "Expected resource-specific diagnostic")
    print("PASS", file, "input", digest(source), "stripped", digest(stripped))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", type=name)
    parser.add_argument("upstream")
    parser.add_argument("probe", type=name)
    run(parser.parse_args())
