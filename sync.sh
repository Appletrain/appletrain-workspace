#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$ROOT_DIR/workspace.manifest.json"
CONFIGURE_MAVEN=0
USE_SSH=0
SKIP_VENDOR=0

for arg in "$@"; do
  case "$arg" in
    --configure-maven) CONFIGURE_MAVEN=1 ;;
    --ssh) USE_SSH=1 ;;
    --skip-vendor) SKIP_VENDOR=1 ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: ./sync.sh [--configure-maven] [--ssh] [--skip-vendor]" >&2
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

if [ "$SKIP_VENDOR" -eq 0 ] && command -v gh >/dev/null 2>&1; then
  mkdir -p "$ROOT_DIR/shared-libs"
  if [ -z "$(ls -A "$ROOT_DIR/shared-libs"/*.jar 2>/dev/null || true)" ]; then
    VENDOR_REPO="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['vendor_release_repo'])")"
    VENDOR_TAG="$(python3 -c "import json; print(json.load(open('$MANIFEST'))['vendor_release_tag'])")"
    echo "[vendor] attempting download from $VENDOR_REPO ($VENDOR_TAG)..."
    gh release download "$VENDOR_TAG" -R "$VENDOR_REPO" -D "$ROOT_DIR/shared-libs" --clobber || \
      echo "[vendor] release $VENDOR_TAG not published yet; place vendor JARs in shared-libs/"
  fi
fi

python3 - "$ROOT_DIR" "$MANIFEST" "$USE_SSH" <<'PY'
import json, os, subprocess, sys
from pathlib import Path

root = Path(sys.argv[1])
manifest = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
use_ssh = sys.argv[3] == "1"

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
            continue
        mod_dir.parent.mkdir(parents=True, exist_ok=True)
        print(f"[CLONE] {repo} -> {entry['dir']} (branch {branch})")
        res = subprocess.run(["git", "clone", "--branch", branch, url, str(mod_dir)])
        if res.returncode != 0:
            print(f"[WARN] failed to clone {url}")
        continue

    has_origin = subprocess.run(
        ["git", "-C", str(mod_dir), "remote", "get-url", "origin"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode == 0
    if not has_origin:
        print(f"[LOCAL-ONLY] {entry['dir']} (no origin remote configured yet -> target {repo})")
        continue

    dirty = subprocess.check_output(["git", "-C", str(mod_dir), "status", "--porcelain"]).decode().strip()
    if dirty:
        print(f"[DIRTY-SKIP] {entry['dir']} has uncommitted changes; skipping pull")
        continue

    print(f"[SYNC] {entry['dir']} ({branch})")
    subprocess.run(["git", "-C", str(mod_dir), "fetch", "origin", branch], check=False)
    subprocess.run(["git", "-C", str(mod_dir), "checkout", branch], check=False)
    subprocess.run(["git", "-C", str(mod_dir), "pull", "--ff-only", "origin", branch], check=False)
PY
