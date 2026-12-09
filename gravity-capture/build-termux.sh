#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Requires an Android SDK platform and Android-compatible build-tools plus JDK.
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
JAR="${ANDROID_JAR:-${SDK:+$SDK/platforms/android-35/android.jar}}"
[[ -f "$JAR" ]] || { echo "Set ANDROID_JAR to Android 35 android.jar" >&2; exit 1; }
for name in aapt2 d8 apksigner javac jar keytool zip; do
  command -v "$name" >/dev/null || { echo "Missing $name; add Android build-tools / JDK to PATH" >&2; exit 1; }
done
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/classes" "$WORK/dex" build
aapt2 link -I "$JAR" --min-sdk-version 29 --target-sdk-version 34 --version-code 1 --version-name 0.1 --manifest app/src/main/AndroidManifest.xml -o "$WORK/base.apk"
javac --release 8 -classpath "$JAR" -d "$WORK/classes" app/src/main/java/local/chollima/gravity/*.java
jar cf "$WORK/classes.jar" -C "$WORK/classes" .
d8 --min-api 29 --lib "$JAR" --output "$WORK/dex" "$WORK/classes.jar"
(cd "$WORK/dex" && zip -q -j "$WORK/base.apk" classes.dex)
KEY="$HOME/.local/share/chollima-asr/gravity-debug.jks"
mkdir -p "$(dirname "$KEY")"
if [[ ! -f "$KEY" ]]; then
  keytool -genkeypair -keystore "$KEY" -storepass android -keypass android -alias androiddebugkey -dname "CN=Local Gravity Capture" -keyalg RSA -keysize 2048 -validity 10000
fi
apksigner sign --ks "$KEY" --ks-pass pass:android --key-pass pass:android --out build/gravity-capture.apk "$WORK/base.apk"
apksigner verify build/gravity-capture.apk
echo "$PWD/build/gravity-capture.apk"
