#!/data/data/com.termux/files/usr/bin/bash
# Build a self-update bundle from the current app tree: workspace/agent-deck-<version>.tar.gz
# Usage: make-update-bundle.sh <version like 0.3.1>
# The bundle is picked up by GET /api/selfupdate/check and can be applied with
# POST /api/selfupdate/apply {"bundle": "agent-deck-<version>.tar.gz"} (+ restart).
set -euo pipefail
VER="${1:?usage: make-update-bundle.sh <version like 0.3.1>}"
APP="${AGENT_DECK_HOME:-$HOME/agent-deck}"
OUT="$APP/workspace/agent-deck-$VER.tar.gz"

cd "$APP"
FILES=(server.py companion.py selfheal.py index.html sw.js manifest.webmanifest icon.svg cli.py mcp_server.py README.md)
for f in "${FILES[@]}"; do
  [ -e "$f" ] || { echo "missing file: $f" >&2; exit 1; }
done

mkdir -p "$APP/workspace"
tar czf "$OUT" "${FILES[@]}"
echo "bundle: $OUT"
tar tzf "$OUT"
