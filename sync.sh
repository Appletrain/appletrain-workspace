#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$ROOT_DIR/workspace.manifest.json"
CONFIGURE_MAVEN=0
USE_SSH=0
SKIP_VENDOR=0
RUN_BUILD=0

for arg in "$@"; do
  case "$arg" in
    --configure-maven) CONFIGURE_MAVEN=1 ;;
    --ssh) USE_SSH=1 ;;
    --skip-vendor) SKIP_VENDOR=1 ;;
    --build) RUN_BUILD=1 ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: ./sync.sh [--configure-maven] [--ssh] [--skip-vendor] [--build]" >&2
      exit 2
      ;;
  esac
done

if [ -d "$ROOT_DIR/.git" ] && git -C "$ROOT_DIR" remote get-url origin >/dev/null 2>&1; then
  if [ -z "$(git -C "$ROOT_DIR" status --porcelain)" ]; then
    echo "[workspace] pulling latest appletrain-workspace..."
    git -C "$ROOT_DIR" pull --ff-only || echo "[workspace] warning: pull skipped or offline"
  else
    echo "[workspace] local edits present; skipping workspace pull"
  fi
fi

if [ "$CONFIGURE_MAVEN" -eq 1 ]; then
  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    GH_USER="$(gh api user --jq .login 2>/dev/null || true)"
    GH_TOKEN="$(gh auth token 2>/dev/null || true)"
    if [ -n "$GH_USER" ] && [ -n "$GH_TOKEN" ]; then
      GRADLE_DIR="$HOME/.gradle"
      GRADLE_PROPS="$GRADLE_DIR/gradle.properties"
      mkdir -p "$GRADLE_DIR"
      touch "$GRADLE_PROPS"
      chmod 600 "$GRADLE_PROPS"
      python3 - "$GRADLE_PROPS" "$GH_USER" "$GH_TOKEN" <<'PY'
import sys
path, user, token = sys.argv[1], sys.argv[2], sys.argv[3]
lines = [l for l in open(path, encoding="utf-8").read().splitlines()
         if not l.startswith("gpr.user=") and not l.startswith("gpr.key=")]
lines.append(f"gpr.user={user}")
lines.append(f"gpr.key={token}")
open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
PY
      echo "[maven] configured gpr.user=$GH_USER in $GRADLE_PROPS"
    fi
  else
    echo "[maven] gh CLI not authenticated; set gpr.user and gpr.key manually in ~/.gradle/gradle.properties"
  fi
fi

if [ "$SKIP_VENDOR" -eq 0 ]; then
  mkdir -p "$ROOT_DIR/shared-libs"
  # Derived vendor JARs can be present even when the vendor release download failed.
  have_vendor=0
  for vendor_jar in "$ROOT_DIR/shared-libs"/*.jar; do
    base="${vendor_jar##*/}"
    if [[ -f "$vendor_jar" && "$base" != geckolib-*.jar && "$base" != simplebedrockmodel-*.jar && "$base" != mae-*.jar ]]; then
      have_vendor=1
      break
    fi
  done
  if [ "$have_vendor" -eq 0 ]; then
    VENDOR_REPO="$(python3 - "$MANIFEST" <<'PY'
import json, sys
print(json.load(open(sys.argv[1], encoding="utf-8"))["vendor_release_repo"])
PY
)"
    VENDOR_TAG="$(python3 - "$MANIFEST" <<'PY'
import json, sys
print(json.load(open(sys.argv[1], encoding="utf-8"))["vendor_release_tag"])
PY
)"
    VENDOR_OK=0
    if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
      echo "[vendor] downloading from $VENDOR_REPO ($VENDOR_TAG) via gh..."
      if gh release download "$VENDOR_TAG" -R "$VENDOR_REPO" -D "$ROOT_DIR/shared-libs" --clobber; then
        VENDOR_OK=1
      else
        echo "[vendor] gh download failed; falling back to direct HTTPS download..."
      fi
    fi
    if [ "$VENDOR_OK" -eq 0 ]; then
      echo "[vendor] downloading from $VENDOR_REPO ($VENDOR_TAG) via GitHub Releases API..."
      python3 - "$VENDOR_REPO" "$VENDOR_TAG" "$ROOT_DIR/shared-libs" <<'PY' || \
        echo "[vendor] warning: automatic download failed; download JARs manually from https://github.com/$VENDOR_REPO/releases/tag/$VENDOR_TAG into shared-libs/"
import json, os, sys, urllib.request
from pathlib import Path

repo, tag, dest_dir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
api_url = f"https://api.github.com/repos/{repo}/releases/tags/{tag}"
req = urllib.request.Request(api_url, headers={"User-Agent": "appletrain-sync"})
with urllib.request.urlopen(req, timeout=30) as resp:
    release = json.loads(resp.read().decode("utf-8"))

assets = [a for a in release.get("assets", []) if a.get("name", "").endswith(".jar")]
if not assets:
    raise RuntimeError(f"No .jar assets found in release {repo}@{tag}")

for asset in assets:
    name = asset["name"]
    url = asset["browser_download_url"]
    size_mb = asset.get("size", 0) / (1024 * 1024)
    dest = dest_dir / name
    part = dest_dir / (name + ".part")
    print(f"[vendor] downloading {name} ({size_mb:.1f} MB)...", flush=True)
    dreq = urllib.request.Request(url, headers={"User-Agent": "appletrain-sync"})
    try:
        with urllib.request.urlopen(dreq, timeout=120) as dresp, open(part, "wb") as out:
            while True:
                chunk = dresp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
        os.replace(part, dest)
    except Exception:
        if part.exists():
            part.unlink()
        raise

print(f"[vendor] downloaded {len(assets)} vendor JARs into {dest_dir}")
PY
    fi
  fi
  python3 "$ROOT_DIR/scripts/sync_geckolib.py" "$ROOT_DIR/shared-libs"
  python3 "$ROOT_DIR/scripts/sync_pifu_vendor.py" "$ROOT_DIR/shared-libs"
fi

python3 - "$ROOT_DIR" "$MANIFEST" "$USE_SSH" <<'PY'
import json, os, subprocess, sys
from pathlib import Path

root = Path(sys.argv[1])
manifest = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
use_ssh = sys.argv[3] == "1"

cloned_mods = []
synced_mods = []
skipped_mods = []
failed_mods = []

for entry in manifest["mods"]:
    mod_dir = root / entry["dir"]
    status = entry["status"]
    repo = entry["repo"]
    branch = entry.get("branch", "main")
    url = f"git@github.com:{repo}.git" if use_ssh else f"https://github.com/{repo}.git"

    if status == "placeholder":
        if (mod_dir / ".git").exists():
            print(f"[PLACEHOLDER-WITH-GIT] {entry['dir']} ({repo})")
            continue
        mod_dir.mkdir(parents=True, exist_ok=True)
        ph = mod_dir / "PLACEHOLDER.md"
        deps = ", ".join(entry.get("depends_on", [])) or "none"
        ph.write_text(
            f"# {entry['id']} (Placeholder)\n\n"
            f"- **Target Repo**: `{repo}` (branch `{branch}`)\n"
            f"- **Layer**: L{entry['layer']}\n"
            f"- **Mod ID**: `{entry['mod_id']}` (`{entry['version']}`)\n"
            f"- **Depends On**: {deps}\n"
            f"- **Status**: Pending GitHub repository creation and clean snapshot import.\n"
            f"- **Notes**: {entry.get('notes', '')}\n",
            encoding="utf-8",
        )
        print(f"[PLACEHOLDER] {entry['dir']} -> {repo}")
        continue

    if not (mod_dir / ".git").exists():
        if (mod_dir / "PLACEHOLDER.md").exists():
            (mod_dir / "PLACEHOLDER.md").unlink()
        if mod_dir.exists() and any(mod_dir.iterdir()):
            print(f"[SKIP-NONEMPTY] {entry['dir']} exists without .git")
            skipped_mods.append(f"{entry['dir']} (non-empty without .git)")
            continue
        mod_dir.parent.mkdir(parents=True, exist_ok=True)
        print(f"[CLONE] {repo} -> {entry['dir']} (branch {branch})")
        res = subprocess.run(["git", "clone", "--branch", branch, url, str(mod_dir)])
        if res.returncode != 0:
            print(f"[ERROR] failed to clone {repo} ({url}, branch {branch})")
            failed_mods.append(f"{entry['dir']} ({repo}): clone failed")
        else:
            cloned_mods.append(entry["dir"])
        continue

    has_origin = subprocess.run(
        ["git", "-C", str(mod_dir), "remote", "get-url", "origin"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode == 0
    if not has_origin:
        print(f"[LOCAL-ONLY] {entry['dir']} (no origin remote configured yet -> target {repo})")
        skipped_mods.append(f"{entry['dir']} (no origin)")
        continue

    dirty_res = subprocess.run(
        ["git", "-C", str(mod_dir), "status", "--porcelain"],
        capture_output=True, text=True
    )
    if dirty_res.returncode != 0:
        print(f"[ERROR] failed to inspect git status for {entry['dir']}")
        failed_mods.append(f"{entry['dir']} ({repo}): git status failed")
        continue
    if dirty_res.stdout.strip():
        print(f"[DIRTY-SKIP] {entry['dir']} has uncommitted changes; skipping pull")
        skipped_mods.append(f"{entry['dir']} (dirty)")
        continue

    print(f"[SYNC] {entry['dir']} ({branch})")
    if subprocess.run(["git", "-C", str(mod_dir), "fetch", "origin", branch]).returncode != 0:
        print(f"[ERROR] failed to fetch {entry['dir']} ({branch})")
        failed_mods.append(f"{entry['dir']} ({repo}): fetch failed")
        continue
    if subprocess.run(["git", "-C", str(mod_dir), "checkout", branch]).returncode != 0:
        print(f"[ERROR] failed to checkout {branch} in {entry['dir']}")
        failed_mods.append(f"{entry['dir']} ({repo}): checkout failed")
        continue
    if subprocess.run(["git", "-C", str(mod_dir), "pull", "--ff-only", "origin", branch]).returncode != 0:
        print(f"[ERROR] failed to pull {entry['dir']} ({branch})")
        failed_mods.append(f"{entry['dir']} ({repo}): pull --ff-only failed")
        continue
    synced_mods.append(entry["dir"])

active_count = sum(1 for entry in manifest["mods"] if entry["status"] != "placeholder")
print(
    f"[summary] active={active_count} cloned={len(cloned_mods)} "
    f"synced={len(synced_mods)} skipped={len(skipped_mods)} failed={len(failed_mods)}"
)
if skipped_mods:
    print("[summary] skipped: " + ", ".join(skipped_mods))
if failed_mods:
    print("[summary] failed repositories:")
    for item in failed_mods:
        print(f"  - {item}")
    print("[summary] tip: private repos require GitHub auth (gh auth login / Git Credential Manager, or rerun with --ssh)")
    sys.exit(1)
PY

if [ "$RUN_BUILD" -eq 1 ]; then
  echo "[workspace] running build-all.sh..."
  exec "$ROOT_DIR/build-all.sh"
fi
