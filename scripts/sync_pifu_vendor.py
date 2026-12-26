#!/usr/bin/env python3
"""Extract compile-only SimpleBedrockModel and MAE JARs embedded in the shared TACZ vendor JAR."""

import hashlib
import io
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import zipfile


TACZ_JAR = "TACZ-Refabricated-1.21.1-0.7.0-forge1.1.8-hotfix.jar"
SBM_JAR = "simplebedrockmodel-fabric-2.3.0.1+mc1.21.1.jar"
SBM_ENTRY = f"META-INF/jars/{SBM_JAR}"
SBM_SHA256 = "8e5a006c01636565a80c8563655370c0a8776523e999a46a9ef8a26d8e80b21c"
MAE_JAR = "mae-1.1.1.jar"
MAE_ENTRY = f"META-INF/jars/{MAE_JAR}"
MAE_SHA256 = "4c756f8197b201c5f90850d68b88f1c3414fceb827f53138ab4c1472b06b4d12"


def _verify_existing(path: Path, expected_sha256: str) -> bool:
    if not path.is_file():
        return False
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
        raise ValueError(f"Unexpected SHA-256 for {path}. Check the local file before syncing.")
    return True


def _write_verified(shared: Path, name: str, data: bytes, expected_sha256: str) -> None:
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError(f"Unexpected SHA-256 for extracted {name}")
    target = shared / name
    with NamedTemporaryFile(dir=shared, delete=False) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    tmp_path.replace(target)
    print(f"[vendor] verified and installed {name}")


def sync_pifu_vendor(shared: Path) -> None:
    have_sbm = _verify_existing(shared / SBM_JAR, SBM_SHA256)
    have_mae = _verify_existing(shared / MAE_JAR, MAE_SHA256)
    if have_sbm and have_mae:
        return

    tacz_path = shared / TACZ_JAR
    if not tacz_path.is_file():
        raise FileNotFoundError(
            f"Missing {tacz_path}. Download vendor-libs-v1 into {shared} before extracting Pifu dependencies."
        )

    with zipfile.ZipFile(tacz_path) as z_tacz:
        sbm_bytes = z_tacz.read(SBM_ENTRY)
    if not have_sbm:
        _write_verified(shared, SBM_JAR, sbm_bytes, SBM_SHA256)

    if not have_mae:
        with zipfile.ZipFile(io.BytesIO(sbm_bytes)) as z_sbm:
            mae_bytes = z_sbm.read(MAE_ENTRY)
        _write_verified(shared, MAE_JAR, mae_bytes, MAE_SHA256)


if __name__ == "__main__":
    sync_pifu_vendor(Path(sys.argv[1]))
