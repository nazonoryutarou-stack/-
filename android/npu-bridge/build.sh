#!/data/data/com.termux/files/usr/bin/bash
set -eu
umask 077
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$HOME/.local/share/chollima-asr/npu-bridge"
SDK="$HOME/android-sdk-subeha/platforms/android-35/android.jar"
mkdir -p "$ROOT"
test -f "$SDK" || { echo "Missing Android 35 SDK: $SDK"; exit 1; }
for tool in adb javac jar aapt2 d8 apksigner python keytool; do
  command -v "$tool" >/dev/null || { echo "Missing tool: $tool"; exit 1; }
done
WORK="$(mktemp -d "$ROOT/build.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
PKG=com.k2fsa.sherpa.onnx.simulate.streaming.asr
APK="$(adb shell pm path "$PKG" | head -n 1 | tr -d '\r' | cut -d: -f2-)"
test -n "$APK" || { echo "Install the official QNN SenseVoice 5-second APK first"; exit 1; }
adb pull "$APK" "$WORK/source.apk"
mkdir -p "$WORK/classes" "$WORK/dex"
javac --release 8 -classpath "$SDK" -d "$WORK/classes" "$HERE/"*.java
jar cf "$WORK/classes.jar" -C "$WORK/classes" .
d8 --min-api 33 --lib "$SDK" --output "$WORK/dex" "$WORK/classes.jar"
aapt2 link -I "$SDK" --manifest "$HERE/AndroidManifest.xml" -o "$WORK/unsigned.apk"
python - "$WORK" "$ROOT" <<'PY'
import re,secrets,sys,zipfile,shutil
from pathlib import Path
w,root=map(Path,sys.argv[1:])
token=root/"bridge.key"
if not token.exists():
    token.write_bytes(secrets.token_bytes(32))
token.chmod(0o600)
assert len(token.read_bytes())==32
model="assets/sherpa-onnx-qnn-5-seconds-sense-voice-zh-en-ja-ko-yue-2024-07-17-int8-android-aarch64/"
with zipfile.ZipFile(w/"source.apk") as src,zipfile.ZipFile(w/"unsigned.apk","a") as dst:
    names=set(src.namelist())
    required=[model+"libmodel.so",model+"tokens.txt","lib/arm64-v8a/libsherpa-onnx-jni.so","lib/arm64-v8a/libQnnHtp.so","lib/arm64-v8a/libQnnSystem.so","classes.dex"]
    missing=set(required)-names
    if missing: raise SystemExit("Wrong official APK; missing "+str(missing))
    dex=[]
    for name in sorted(names):
        if re.fullmatch(r"classes(?:[0-9]+)?\.dex",name): dex.append(name)
        elif (name.startswith("lib/arm64-v8a/") and name.endswith(".so")) or (name.startswith(model) and name.rsplit("/",1)[-1] in {"libmodel.so","tokens.txt","LICENSE","README.md","info.txt"}):
            with src.open(name) as inp,dst.open(name,"w",force_zip64=False) as out:
                shutil.copyfileobj(inp,out,1024*1024)
    dex.sort(key=lambda x: int(x[7:-4] or "1"))
    for i,name in enumerate(dex,1):
        dst.writestr("classes.dex" if i==1 else f"classes{i}.dex",src.read(name))
    for i,f in enumerate(sorted((w/"dex").glob("*.dex")),len(dex)+1):
        dst.write(f,f"classes{i}.dex")
    dst.write(token,"assets/bridge.key")
PY
KEY="$ROOT/local.jks"
if [ ! -f "$KEY" ]; then
  keytool -genkeypair -keystore "$KEY" -storepass android -keypass android \
    -alias chollima-npu -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Chollima Local NPU" -storetype JKS
fi
apksigner sign --ks "$KEY" --ks-pass pass:android --key-pass pass:android \
  --ks-key-alias chollima-npu --out "$WORK/bridge.apk" "$WORK/unsigned.apk"
apksigner verify "$WORK/bridge.apk"
mv "$WORK/bridge.apk" "$ROOT/bridge.apk"
adb install -r "$ROOT/bridge.apk"
adb shell am start -n jp.chollima.npu/.MainActivity
echo "Open the NPU app and press NPU engine start."
