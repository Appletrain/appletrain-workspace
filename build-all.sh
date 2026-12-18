#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$ROOT_DIR/workspace.manifest.json"
EXTRA_ARGS=("$@")

mkdir -p "$ROOT_DIR/dist"

plan="$(python3 "$ROOT_DIR/scripts/build_order.py" "$MANIFEST")"
while IFS='|' read -r mod_id mod_rel layer has_maven; do
  mod_path="$ROOT_DIR/$mod_rel"
  if [[ "$has_maven" == "1" ]]; then
    echo "=== [L$layer] Building & publishing $mod_id ($mod_rel) ==="
    gradle_tasks=(build publishToMavenLocal)
  else
    echo "=== [L$layer] Building $mod_id ($mod_rel) (L4 leaf, no maven-publish) ==="
    gradle_tasks=(build)
  fi
  (
    cd "$mod_path"
    chmod +x ./gradlew
    ./gradlew "${gradle_tasks[@]}" --no-daemon "${EXTRA_ARGS[@]}"
  )
  if [[ "$has_maven" == "1" && "$layer" -le 3 ]]; then
    python3 "$ROOT_DIR/scripts/purge_loom_cache.py" --workspace "$ROOT_DIR" --published "$mod_id"
  fi
done <<< "$plan"

echo "=== Built release JARs in $ROOT_DIR/dist ==="
ls -lh "$ROOT_DIR/dist"

if [[ -f "$ROOT_DIR/scripts/verify-dist.py" ]]; then
  echo "=== Verifying workspace.manifest.json <-> dist/ release JARs ==="
  python3 "$ROOT_DIR/scripts/verify-dist.py"
fi
