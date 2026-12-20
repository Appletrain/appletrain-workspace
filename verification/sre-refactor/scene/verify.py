"""Cross-check the complete capture, both original JUnit methods, and all delta samples."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
from pathlib import Path
import struct
import xml.etree.ElementTree as ET


def require(ok, label):
    if not ok:
        raise ValueError(label)


def results(path):
    root = ET.parse(path)
    require(not any(root.findall(".//" + node) for node in ("error", "failure", "skipped")), path)
    require(all(node.get(key, "0") == "0" for node in root.iter() for key in ("errors", "failures", "skipped")), path)
    return [case.attrib["name"].removesuffix("()") for case in root.findall(".//testcase")]


def check(run, core):
    require(results(run / "reports/scene.xml") == ["scenecorpusgametest.capturestation"], "wrong capture test")
    log = (run / "logs/latest.log").read_text(encoding="utf-8")
    require("Game test server shutting down" in log and (run / "world/level.dat").is_file(),
            "capture world did not shut down cleanly")
    with (run / "reports/capture.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    names = ["open_platform", "station_hall"]
    require([row["name"] for row in rows] == names, "both planned construction stages required")
    for folder, version in (("samples", 2), ("staged", 3)):
        require(sorted(p.stem for p in (run / folder).glob("*.hscene")) == names, f"unexpected {folder} corpus")
        for row in rows:
            file = run / folder / (row["name"] + ".hscene")
            require(file.is_file() and not file.is_symlink(), f"invalid scene file {file}")
            data = file.read_bytes()
            require(len(data) == int(row[f"v{version}Bytes"])
                    and hashlib.sha256(data).hexdigest() == row[f"v{version}Sha256"], f"changed file {file}")
            with gzip.open(file, "rb") as stream:
                require(struct.unpack(">4sI", stream.read(8)) == (b"HSCN", version), f"wrong format {file}")
            require(int(row["sections"]) == 30 and int(row["nonAir"]) > 0, f"incomplete geometry {file}")
    require(int(rows[0]["nonAir"]) < int(rows[1]["nonAir"]), "missing hall")
    junit = run / "reports/junit" if core is None else core / "build/test-results/sceneCorpusTest"
    tests = [name for xml in junit.glob("TEST-*.xml") for name in results(xml)]
    require(sorted(tests) == ["realCorpusDeltaSweep", "realCorpusReproducesTheV2BaselineAndConfirmsV3"],
            f"missing original methods {tests}")
    reports = run / "reports/benchmark" if core is None else core / "build/scene-corpus-test/build/reports/scene-benchmark"
    benchmark = (reports / "real-corpus.md").read_text(encoding="utf-8")
    delta = (reports / "delta.md").read_text(encoding="utf-8")
    for text in (benchmark, delta):
        require(str((run / "samples").resolve()) in text, "report points at a different corpus")
    for row in rows:
        name = row["name"]
        require(f"mapKey={name}, hash={row['v3Sha256'][:12]}, sections=30" in log,
                f"missing production staging trace {name}")
        expected = f"| {name}.hscene | {row['v2Bytes']} (v2) | {row['v3Bytes']} |"
        require(sum(line.startswith(expected) and line.endswith("| ✓ | ✓ |") for line in benchmark.splitlines()) == 1,
                f"missing or inconsistent round trip {name}")
        for ratio in (1, 5, 20, 50, 100):
            prefix = f"| {(name + '.hscene')[:12]} | 30 | {row['v3Bytes']} | {ratio}% |"
            lines = [line for line in delta.splitlines() if line.startswith(prefix)]
            require(len(lines) == 1 and int(lines[0].split("|")[5]) > 0, f"missing delta {name} {ratio}%")
    print("Verified 1 capture GameTest, 2 staged V3 files, 2 V2 exports, 2 Core tests and 10 delta rows.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("core", type=Path, nargs="?", help="Core project with current test results, omit for archived results")
    args = parser.parse_args()
    check(args.run, args.core)
