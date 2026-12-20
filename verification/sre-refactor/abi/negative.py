"""Exercise the role boundary scanner with deliberately invalid bytecode, outside the workspace build."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[3]
SOURCE = """package sample;
import com.habitrain.core.HabiTrainCore;
import io.wifi.starrailexpress.game.GameLifecycleManager;
import io.wifi.starrailexpress.game.GameUtils;
import java.util.List;

final class Counterexample {
    HabiTrainCore forbidden;
    List<GameLifecycleManager> generic;
    Runnable reference = GameUtils::resetServerState;
    static void audit() throws ReflectiveOperationException {
        Class.forName("io.wifi.starrailexpress.game.GameUtils").getDeclaredMethod("resetServerState");
    }
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        parser.error("Choose a new report path")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        source = work / "Counterexample.java"
        source.write_text(SOURCE, encoding="ascii")
        cp = os.pathsep.join(str(args.frozen / name) for name in ("sre.jar", "core.jar"))
        subprocess.run(["javac", "--release", "21", "-proc:none", "-g:none", "-d", work, "-cp", cp, source],
                       check=True)
        path = work / "invalid-probe.jar"
        with ZipFile(path, "x") as jar:
            jar.writestr(ZipInfo("fabric.mod.json"), '{"id":"boundary_counterexample","version":"1"}')
            entry = "sample/Counterexample.class"
            jar.writestr(ZipInfo(entry), (work / entry).read_bytes())
        process = subprocess.run([sys.executable, "-B", ROOT / "scripts/role_boundaries.py", "--probe", path,
                                  "--frozen", args.frozen, "--report", args.report], capture_output=True, text=True)
        if not process.returncode or not args.report.is_file():
            raise ValueError("Expected a targeted rejection with a report: " + process.stderr)
    data = json.loads(args.report.read_bytes())
    for key, hints in [(data["violations"], ("HabiTrainCore", "GameLifecycleManager", "GameUtils#resetServerState")),
                       (data["review"]["boundary_counterexample"], ("class-name", "Class#forName", "Class#getDeclaredMethod"))]:
        if len(key) != len(hints) or any(sum(hint in row for row in key) != 1 for hint in hints):
            raise ValueError("Missing or ambiguous negative control: " + repr(key))
    print("Rejected 3 implementation references and recorded 3 manual review clues")


if __name__ == "__main__":
    main()
