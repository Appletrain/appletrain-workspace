"""Apply both isolated timegap experiments in a new workspace under build/."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess

if __package__:
    from . import prepare_proposal as trial
else:
    import prepare_proposal as trial


PATCH_SHA256 = "a1612bcaac69efab56e1eb17969e97249d2355267fc3ba740ce95196c355e203"
SOURCE_SHA256 = "ed7983f7a54c54a133b092d23da573ee0d50948700fae4fb772e66ae4a8332a2"
HANDLER = trial.PACKAGE / "logic/TimeSlotAbilityHandler.java"


def prepare(workspace, out):
    patch = trial.HERE / "timegap-keep-source.patch"
    data = patch.read_bytes().replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != PATCH_SHA256:
        raise ValueError("Unexpected source-retention patch")
    mod = trial.prepare(workspace, out)
    args = ["--no-index", "--ignore-space-change", "--directory=" + mod.relative_to(trial.ROOT).as_posix()]
    for options in (["--check"], []):
        subprocess.run(["git", "apply", *options, *args, "-"], check=True, cwd=trial.ROOT, input=data)
    file = mod / HANDLER
    file.write_text(file.read_text(encoding="utf-8"), encoding="utf-8", newline="\r\n")
    if sha256(file.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected source-retaining handler")
    return mod


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print("Verified isolated proposal", prepare(args.workspace, args.out).relative_to(trial.ROOT))
