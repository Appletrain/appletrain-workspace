"""Collect a matched five-file baseline from built, clean checkouts and an isolated Maven repository."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from probe import TASK, UPSTREAM, sha, verify


def capture(args):
    modules = json.loads((args.workspace / "workspace.manifest.json").read_bytes())["mods"]
    args.freeze.mkdir(parents=True)
    inputs = args.freeze / "jars"
    inputs.mkdir()
    for key, label in zip(UPSTREAM, ("sre", "core"), strict=True):
        mod, = (m for m in modules if m["id"] == key)
        group, artifact, version = mod["maven"].split(":")
        rel = Path(group.replace(".", "/")) / artifact / version
        source = args.maven / rel
        target = args.freeze / "maven" / rel
        target.mkdir(parents=True)
        for suffix in (".pom", ".module"):
            shutil.copyfile(source / (artifact + "-" + version + suffix),
                            target / (artifact + "-" + version + suffix))
        for extra in ("", "-api", "-role-api") if label == "sre" else ("", "-api"):
            name = f"{artifact}-{version}{extra}.jar"
            built = args.workspace / mod["dir"] / "build/libs" / name
            if built.is_symlink() or sha(built) != sha(source / name):
                raise ValueError(f"Build output and Maven differ for {name}")
            shutil.copyfile(built, inputs / (label + extra + ".jar"))
            shutil.copyfile(source / name, target / name)
    snapshot = args.freeze / "upstream.json"
    subprocess.run([sys.executable, "-B", TASK / "tools/freeze.py", "capture", snapshot,
                    "--workspace", args.workspace, "--artifacts", inputs], check=True)
    verify(args)
    for path in args.freeze.rglob("*"):
        if path.is_file():
            path.chmod(0o444)
    for path in args.freeze.rglob("*"):
        if path.is_dir():
            path.chmod(0o555)
    args.freeze.chmod(0o555)
    print("upstream.json SHA-256", sha(snapshot))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("freeze", type=Path, help="New empty destination, outside both repositories")
    parser.add_argument("--maven", required=True, type=Path)
    parser.add_argument("--workspace", required=True, type=Path)
    capture(parser.parse_args())
