#!/data/data/com.termux/files/usr/bin/bash
# One-command launcher for gemini-web2api on :8081.
# Revives OmniRoute's "Gemini Web Anon" provider node (http://127.0.0.1:8081, /v1/models).
# UNOFFICIAL third-party reverse proxy - can break, and may violate provider terms.
set -euo pipefail
DIR="$HOME/agent-deck/third_party/gemini-web2api"

if [ "${1:-}" != "--yes" ]; then
  echo "gemini-web2api is a third-party reverse proxy (Sophomoresty/gemini-web2api)."
  echo "It is unofficial, can break, and may violate Google's terms of service."
  echo "Nothing has been started. Re-run with --yes to download and run it on port 8081."
  exit 1
fi

command -v git >/dev/null 2>&1 || { echo "git is required"; exit 1; }
python3 -c "import httpx" 2>/dev/null || pip install --user httpx

mkdir -p "$DIR"
if [ ! -f "$DIR/gemini_web2api.py" ]; then
  git clone --depth 1 https://github.com/Sophomoresty/gemini-web2api.git "$DIR"
fi

cd "$DIR"
echo "starting on http://127.0.0.1:8081/v1  (OmniRoute node: Gemini Web Anon)"
echo "anonymous access works; a cookie file is only needed for Gemini Pro routing."
exec python3 gemini_web2api.py
