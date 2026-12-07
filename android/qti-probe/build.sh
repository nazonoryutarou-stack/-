#!/data/data/com.termux/files/usr/bin/bash
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
SDK="$HOME/android-sdk-subeha/platforms/android-35/android.jar"
OUT="$HOME/.local/share/chollima-asr/qti-probe"
mkdir -p "$OUT"
if [ ! -f "$SDK" ]; then
  echo "Android 35 android.jar が見つかりません: $SDK"; exit 1
fi
missing=()
for tool in d8 apksigner; do
  command -v "$tool" >/dev/null 2>&1 || missing+=("$tool")
done
if [ "${#missing[@]}" -gt 0 ]; then
  pkg install -y "${missing[@]}"
fi
for tool in javac java jar aapt2 d8 apksigner ffmpeg python keytool; do
  command -v "$tool" >/dev/null || { echo "missing: $tool"; exit 1; }
done
SAMPLE="$HOME/.local/share/chollima-asr/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17/test_wavs/ja.wav"
test -f "$SAMPLE" || { echo "missing sample: $SAMPLE"; exit 1; }
WORK="$(mktemp -d "$OUT/build.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/classes" "$WORK/dex" "$WORK/assets"
ffmpeg -hide_banner -loglevel error -i "$SAMPLE" -ac 1 -ar 16000 -f s16le "$WORK/assets/ja.pcm"
javac --release 8 -classpath "$SDK" -d "$WORK/classes" "$HERE/MainActivity.java"
jar cf "$WORK/classes.jar" -C "$WORK/classes" .
d8 --min-api 33 --lib "$SDK" --output "$WORK/dex" "$WORK/classes.jar"
aapt2 link -I "$SDK" --manifest "$HERE/AndroidManifest.xml" -A "$WORK/assets" -o "$WORK/unsigned.apk"
python - "$WORK" <<'PY'
import sys,zipfile
from pathlib import Path
p=Path(sys.argv[1])
with zipfile.ZipFile(p/"unsigned.apk","a") as z:
    for dex in sorted((p/"dex").glob("*.dex")):
        z.write(dex,dex.name,compress_type=zipfile.ZIP_DEFLATED)
PY
KEY="$OUT/probe.jks"
if [ ! -f "$KEY" ]; then
  umask 077
  keytool -genkeypair -keystore "$KEY" -storepass android -keypass android \
    -alias chollima-probe -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Chollima Local Probe" -storetype JKS
fi
apksigner sign --ks "$KEY" --ks-pass pass:android --key-pass pass:android \
  --ks-key-alias chollima-probe --out "$WORK/probe.apk" "$WORK/unsigned.apk"
apksigner verify "$WORK/probe.apk"
mv "$WORK/probe.apk" "$OUT/probe.apk"
echo "APK: $OUT/probe.apk"
