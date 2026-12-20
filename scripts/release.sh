#!/data/data/com.termux/files/usr/bin/bash
# One-command release for Agent Deck:
#   version bump (selfheal.py + AndroidManifest) -> unit tests -> update bundle -> APK -> deploy
# Usage: scripts/release.sh <x.y.z> [--dry-run]
set -euo pipefail
VER="${1:?usage: release.sh <x.y.z> [--dry-run]}"
DRY="${2:-}"
APP="${AGENT_DECK_HOME:-$HOME/agent-deck}"
cd "$APP"

VC=$(echo "$VER" | awk -F. '{printf "%d", ($1*10000 + $2*100 + $3)}')
echo "release $VER (versionCode $VC)${DRY:+ [dry-run]}"

if [ "$DRY" != "--dry-run" ]; then
  sed -i "s/^VERSION = \".*\"/VERSION = \"$VER\"/" selfheal.py
  sed -i "s/android:versionCode=\"[0-9]*\"/android:versionCode=\"$VC\"/" android/AndroidManifest.xml
  sed -i "s/android:versionName=\"[^\"]*\"/android:versionName=\"$VER\"/" android/AndroidManifest.xml
fi

echo "  selfheal.py: $(grep '^VERSION' selfheal.py)"
echo "  manifest:    $(grep -o 'versionCode="[0-9]*"' android/AndroidManifest.xml) $(grep -o 'versionName="[^"]*"' android/AndroidManifest.xml)"
echo "  plan:"
echo "   1. python3 -m unittest test_deck"
echo "   2. scripts/make-update-bundle.sh $VER"
echo "   3. bash android/build.sh"
echo "   4. cp android/build/agent-deck.apk ~/storage/downloads/AgentDeck-$VER.apk"

if [ "$DRY" != "--dry-run" ]; then
  python3 -m unittest test_deck
  scripts/make-update-bundle.sh "$VER"
  bash android/build.sh
  cp android/build/agent-deck.apk "$HOME/storage/downloads/AgentDeck-$VER.apk"
  echo "done: ~/storage/downloads/AgentDeck-$VER.apk + workspace/agent-deck-$VER.tar.gz"
fi
