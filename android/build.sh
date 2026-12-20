#!/data/data/com.termux/files/usr/bin/bash
# Builds a minimal signed WebView APK for Agent Deck.
# Uses Termux-native tools (aapt2, d8, apksigner) + android.jar from the local SDK.
set -euo pipefail
SDK="$HOME/android-sdk"
AJ="$SDK/platforms/android-35/android.jar"
AAPT2="$(command -v aapt2)"
D8="$(command -v d8)"
APKSIGNER="$(command -v apksigner)"
cd "$(dirname "$0")"

rm -rf build
mkdir -p build/classes build/gen build/dex

echo "== resources"
"$AAPT2" compile --dir res -o build/res.zip
"$AAPT2" link -o build/app-unsigned.apk -I "$AJ" \
  --manifest AndroidManifest.xml --java build/gen \
  --min-sdk-version 24 --target-sdk-version 35 build/res.zip

echo "== java"
javac -source 17 -target 17 -cp "$AJ" -d build/classes $(find src build/gen -name '*.java')

echo "== dex"
"$D8" --lib "$AJ" --output build/dex $(find build/classes -name '*.class')

echo "== package"
cp build/app-unsigned.apk build/app-dex.apk
python3 - <<'PY'
import zipfile
z = zipfile.ZipFile("build/app-dex.apk", "a")
z.write("build/dex/classes.dex", "classes.dex")
z.close()
PY

echo "== sign"
if [ ! -f debug.keystore ]; then
  keytool -genkeypair -keystore debug.keystore -alias deck -storepass android -keypass android \
    -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Agent Deck"
fi
"$APKSIGNER" sign --ks debug.keystore --ks-pass pass:android --key-pass pass:android \
  --out build/agent-deck.apk build/app-dex.apk
"$APKSIGNER" verify --print-certs build/agent-deck.apk | head -3
"$AAPT2" dump badging build/agent-deck.apk | head -3
echo "APK: $(pwd)/build/agent-deck.apk ($(stat -c%s build/agent-deck.apk) bytes)"
