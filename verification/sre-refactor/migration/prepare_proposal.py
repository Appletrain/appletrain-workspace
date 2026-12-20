"""Apply the four-file timegap proposal to a new build directory only."""

import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PACKAGE = Path("src/main/java/org/agmas/timegap")
PROPOSAL = {
    "logic/VendelaProjectionHandler.java": "40c3e5af33dc565c3c0927d38f228a4710114773d19f0541b8cbb7e8fb42cfd3",
    "logic/TimeSlotAbilityHandler.java": "3405928ee3dda805025ed6538b8f2f7909c6783d992d7897e41249b0688e7853",
    "shop/TimeGapShopHandler.java": "d3161c6acc0fa2fff917e099219ff94af4bf85bb55d9cac8111258007801e979",
    "cca/TimeSlotComponent.java": "9564cbcf28115dd69aecbbbbc9b12075cdda9dc3700f6e5d4e680ec851360092",
}


def prepare(workspace, out):
    source, target = workspace.resolve(), out.resolve()
    if ((ROOT / "build") not in target.parents or target.exists() or source in target.parents
            or not source.is_dir() or source in (ROOT, target)):
        raise ValueError("Use independent input and a fresh output below the workspace build directory")
    patch = HERE / "timegap-proposal.patch"
    if sha256(patch.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != (
            "141d920f16662ca12f08fd1cc0a67f72727c273459347c41873ac235f11890da"):
        raise ValueError("Unexpected trial patch")
    mod = target / "mods/timegap"
    target.mkdir(parents=True)
    shutil.copytree(source / "mods/timegap", mod, ignore=shutil.ignore_patterns(
        ".git", ".gradle", "build", "dist", "run", "logs", "out", "_tools", ".idea"))
    for relative in ("shared-libs", "verification/role-v3"):
        shutil.copytree(source / relative, target / relative)
    shutil.copy2(source / "workspace.manifest.json", target)
    args = ["--no-index", "--ignore-space-change", "--directory=" + mod.relative_to(ROOT).as_posix(), str(patch)]
    subprocess.run(["git", "apply", "--check", *args], check=True, cwd=ROOT)
    subprocess.run(["git", "apply", *args], check=True, cwd=ROOT)
    # Git can emit mixed endings when an LF patch is applied to CRLF sources.
    for name, expected in PROPOSAL.items():
        file = mod / PACKAGE / name
        newline = "\r\n" if name.startswith("logic/") else "\n"
        text = file.read_text(encoding="utf-8")
        file.write_text(text, encoding="utf-8", newline=newline)
        if sha256(file.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected trial source {name}")
    return mod


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print("Verified isolated proposal", prepare(args.workspace, args.out).relative_to(ROOT))


if __name__ == "__main__":
    main()
