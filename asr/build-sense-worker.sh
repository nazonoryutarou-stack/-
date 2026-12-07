#!/data/data/com.termux/files/usr/bin/bash
set -eu
ROOT="$HOME/.local/share/chollima-asr"
HERE="$(cd "$(dirname "$0")" && pwd)"
if ! command -v clang >/dev/null; then
  echo "clang が必要です。pkg install clang"
  exit 1
fi
CLI="${ASR_SHERPA_BIN:-}"
if [ -z "$CLI" ]; then
  CLI="$(find "$ROOT/runtime" -type f -name sherpa-onnx-offline -print -quit)"
fi
test -n "$CLI" && test -x "$CLI" || { echo "sherpa-onnx CLI が未導入"; exit 1; }
SDK="$(cd "$(dirname "$CLI")/.." && pwd)"
HEADER="$SDK/include/sherpa-onnx/c-api/c-api.h"
LIB="$SDK/lib/libsherpa-onnx-c-api.so"
test -f "$HEADER" || { echo "SDKヘッダーが見つかりません: $HEADER"; exit 1; }
test -f "$LIB" || { echo "C API共有ライブラリが見つかりません: $LIB"; exit 1; }
mkdir -p "$ROOT/bin"
TEMP="$(mktemp "$ROOT/bin/.sense-worker.XXXXXX")"
trap 'rm -f "$TEMP"' EXIT
clang -O2 -Wall -Wextra -I"$SDK/include" "$HERE/sense-worker.c" \
  -L"$SDK/lib" -Wl,-rpath,"$SDK/lib" -lsherpa-onnx-c-api -o "$TEMP"
chmod 700 "$TEMP"
mv "$TEMP" "$ROOT/bin/sense-worker"
echo "ビルド完了: $ROOT/bin/sense-worker"
