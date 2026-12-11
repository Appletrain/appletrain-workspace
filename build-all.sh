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
    print(f"{x['id']}|{x['dir']}|{x['layer']}")
PY
)

for item in "${ACTIVE_DIRS[@]}"; do
  IFS='|' read -r mod_id mod_rel layer <<< "$item"
  mod_path="$ROOT_DIR/$mod_rel"
  echo "=== [L$layer] Building & publishing $mod_id ($mod_rel) ==="
  (
    cd "$mod_path"
    chmod +x ./gradlew
    ./gradlew build publishToMavenLocal --no-daemon "${EXTRA_ARGS[@]}"
  )
done

echo "=== Built release JARs in $ROOT_DIR/dist ==="
ls -lh "$ROOT_DIR/dist"
