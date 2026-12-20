"""Assemble a fresh isolated QA set by exact local-build hashes, never by mod version alone."""
import argparse
from pathlib import Path
from client import digest, name, require, root, stage_jar


def assemble(label, sums, inputs):
    inbox = root / "inbox"
    files = {}
    for line in (inbox / sums).read_text(encoding="utf-8").splitlines():
        sha, path = line.split("  ")
        filename = name(Path(path).name)
        require(path == "dist/" + filename and path.endswith(".jar") and filename not in files,
                "Unexpected checksum entry")
        files[filename] = sha
    require(files and len(set(files.values())) == len(files), "Empty or duplicate artifact")
    sources = {}
    for folder in inputs:
        directory = inbox / folder
        require(directory.is_dir() and not directory.is_symlink(), "Invalid QA input")
        for file in directory.glob("*.jar"):
            require(file.is_file() and not file.is_symlink(), "Invalid QA file")
            if files.get(file.name) == digest(file):
                sources[file.name] = file
    require(set(sources) == set(files), "Unresolved QA artifacts " + repr(sorted(files.keys() - sources.keys())))
    destination = inbox / label
    destination.mkdir()
    for filename, source in sources.items():
        stage_jar(source, destination / filename)
    require({file.name: digest(file) for file in destination.iterdir()} == files, "Staged digest mismatch")
    print(label, len(files), "verified artifacts", digest(inbox / sums))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", type=name)
    parser.add_argument("sums", type=name)
    parser.add_argument("inputs", type=name, nargs="+")
    args = parser.parse_args()
    assemble(args.label, args.sums, args.inputs)
