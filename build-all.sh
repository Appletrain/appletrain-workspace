#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$ROOT_DIR/workspace.manifest.json"
EXTRA_ARGS=("$@")

mkdir -p "$ROOT_DIR/dist"

ACTIVE_DIRS=()
while IFS= read -r line; do
  ACTIVE_DIRS+=("$line")
done < <(python3 - "$MANIFEST" <<'PY'
import json, sys
m = json.load(open(sys.argv[1], encoding="utf-8"))
mods = [x for x in m["mods"] if x["status"] == "active" and x.get("build", True)]
mods.sort(key=lambda x: (x["layer"], x["id"]))
for x in mods:
    has_maven = "1" if x.get("maven") else "0"
    print(f"{x['id']}|{x['dir']}|{x['layer']}|{has_maven}")
PY
)

for item in "${ACTIVE_DIRS[@]}"; do
  IFS='|' read -r mod_id mod_rel layer has_maven <<< "$item"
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
done

echo "=== Built release JARs in $ROOT_DIR/dist ==="
ls -lh "$ROOT_DIR/dist"

if [[ -f "$ROOT_DIR/scripts/verify-dist.py" ]]; then
  echo "=== Verifying workspace.manifest.json <-> dist/ release JARs ==="
  python3 "$ROOT_DIR/scripts/verify-dist.py"
fi
