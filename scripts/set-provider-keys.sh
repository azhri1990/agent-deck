#!/data/data/com.termux/files/usr/bin/bash
# Interactively store provider keys in ~/.agent-deck.env.
# Hidden input: keys never appear in chat, logs, or shell history.
set -euo pipefail
ENVF="$HOME/.agent-deck.env"
touch "$ENVF"
chmod 600 "$ENVF"

set_key() {
  local name="$1" label="$2" current val
  current=$(grep -E "^${name}=" "$ENVF" 2>/dev/null | head -1 | cut -d= -f2- || true)
  read -r -s -p "${label} (${name}${current:+ [already set - Enter keeps it]}): " val
  echo
  if [ -n "$val" ]; then
    python3 - "$ENVF" "$name" "$val" <<'PY'
import sys
path, name, val = sys.argv[1:4]
lines, found = [], False
for line in open(path).read().splitlines():
    if line.startswith(name + "="):
        lines.append(f"{name}={val}"); found = True
    else:
        lines.append(line)
if not found:
    lines.append(f"{name}={val}")
open(path, "w").write("\n".join(lines) + "\n")
PY
    echo "  saved $name"
  else
    echo "  kept $name unchanged"
  fi
}

set_key APINEX_API_KEY "APInex API key"
set_key REQUESTY_API_KEY "Requesty API key"
echo "Keys stored in $ENVF (mode 600). Restart Agent Deck to load them."
