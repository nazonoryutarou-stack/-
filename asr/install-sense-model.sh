#!/data/data/com.termux/files/usr/bin/bash
set -eu
missing=()
for tool in curl tar bzip2; do
 command -v "$tool" >/dev/null 2>&1 || missing+=("$tool")
done
if [ "${#missing[@]}" -gt 0 ]; then
 pkg install -y "${missing[@]}"
fi
ROOT="$HOME/.local/share/chollima-asr"
NAME="sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
mkdir -p "$ROOT"
if [ -s "$ROOT/$NAME/model.int8.onnx" ] && [ -s "$ROOT/$NAME/tokens.txt" ]; then
 echo "モデルは導入済み"; exit 0
fi
TMP=$(mktemp -d "$ROOT/.install.XXXXXX")
trap 'rm -rf "$TMP"' EXIT
curl --fail --location --retry 2 "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$NAME.tar.bz2" -o "$TMP/model.tar.bz2"
tar -xjf "$TMP/model.tar.bz2" -C "$TMP"
test -s "$TMP/$NAME/model.int8.onnx"
test -s "$TMP/$NAME/tokens.txt"
if [ -e "$ROOT/$NAME" ]; then echo "既存の不完全なモデルフォルダを確認してください: $ROOT/$NAME"; exit 1; fi
mv "$TMP/$NAME" "$ROOT/"
echo "モデル取得完了。CLIは別途必要です。"
