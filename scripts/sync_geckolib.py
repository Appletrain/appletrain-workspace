#!/usr/bin/env python3
"""Supply the shared GeckoLib JAR even on workspaces synced before Phase 0."""

import hashlib
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from urllib.request import urlopen


ARTIFACT = "geckolib-fabric-1.21.1"
VERSION = "4.9.2"
JAR = f"{ARTIFACT}-{VERSION}.jar"
SHA256 = "eac4cf55e1cb99b22cb91ea87c774d2a670c1711a80f4aff50e6ad56b6c58e7e"
URL = ("https://dl.cloudsmith.io/public/geckolib3/geckolib/maven/"
       f"software/bernie/geckolib/{ARTIFACT}/{VERSION}/{JAR}")


def sync_geckolib(shared: Path) -> None:
    target = shared / JAR
    if target.is_file():
        if hashlib.sha256(target.read_bytes()).hexdigest() != SHA256:
            raise ValueError(f"Unexpected SHA-256 for {target}. Check the local file before syncing.")
        return

    gradle = Path(os.environ.get("GRADLE_USER_HOME", Path.home() / ".gradle"))
    cache = gradle / "caches/modules-2/files-2.1/software.bernie.geckolib" / ARTIFACT / VERSION
    for candidate in cache.glob(f"*/{JAR}"):
        data = candidate.read_bytes()
        if hashlib.sha256(data).hexdigest() == SHA256:
            break
    else:
        with urlopen(URL, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise ValueError(f"Unexpected SHA-256 for downloaded {JAR}")

    with NamedTemporaryFile(dir=shared, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(target)
    print(f"[vendor] verified and installed {JAR}")


if __name__ == "__main__":
    sync_geckolib(Path(sys.argv[1]))
