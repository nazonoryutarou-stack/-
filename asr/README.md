# 千里馬 共通文字起こしエンジン v0.1

Android/Termux向けローカルASR。既存のWhisper.cppとSenseVoice (sherpa-onnx) を交換可能にする。
モデル自体の学習や翻訳は行わない。音声認識結果の韓国語を日本語に翻訳する機能は今後の課題。

## 導入
```sh
pkg install -y python ffmpeg
cd ~/chollima
python asr/engine.py doctor
```
Whisper.cppの既存バイナリとggml-small-q5_1.binを標準配置から検出。
配置が異なる場合は ASR_WHISPER_BIN と ASR_WHISPER_MODEL を環境変数で指定。
SenseVoiceはAndroid対応の sherpa-onnx-offline CLI が必要。Linux/glibc版をTermuxに直接入れないこと。
公式Androidビルド手順: https://k2-fsa.github.io/sherpa/onnx/android/build-sherpa-onnx.html
CLIを用意したら ASR_SHERPA_BIN で指定。必要な共有ライブラリの配置はビルド方法に従う。
モデルは `bash asr/install-sense-model.sh` で取得可能（約228MBの重み、展開用空き容量が別途必要）。
初回モデル取得以降はローカル音声認識。モデルはGit管理外。

## 使用例
```sh
python asr/engine.py file "/path/to/audio.mp3" --backend whisper --lang ja
python asr/engine.py batch ~/storage/shared/Documents/whisper-in --lang ja
python asr/engine.py compare "/path/to/audio.wav" --lang ko
python asr/engine.py live "https://example.invalid/live.m3u8" --lang ko --chunk 5
```
最後は利用可能な実際の公開音声URLに置き換える。ライブ出力はJSONLで、画面同期や遅延制御は未実装。
比較は準備済みバックエンドを順次実行。RTFはモデル初期化・ファイル書き出しを含むASR時間 / 音声秒数（ffmpeg読み込み時間を除く）。
JSON/TXT/SRT/VTTを ~/chollima-asr-output に生成。入力ファイルは変更しない。
15秒単位のチェックポイントから再開。入力やモデル設定変更時は --restart または別出力先を指定。
SenseVoiceの字幕時刻はチャンク単位の概算。VAD、話者分離、境界の重複補正、翻訳、テレビ画面への字幕表示は未実装。
初期版では認識ごとにCLIを起動するため、モデルロード時間がかかる。実時間性能は端末で要測定。

## テスト
`python -m unittest discover -s asr -p 'test_*.py'`
公式仕様:
- https://github.com/ggml-org/whisper.cpp/tree/master/examples/cli
- https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html

## Termuxの共有ライブラリ不整合
FFmpegが `CANNOT LINK EXECUTABLE` となる場合は `pkg upgrade` でパッケージ全体を整合させ、`ffmpeg -version` で確認してください。doctor は実行可否とエラーを報告します。モデル取得スクリプトは必要コマンドが既にあれば apt を実行しません。

## GRAVITY 配信録音の日本語文字起こし
千里馬の共通ASRを利用。録音済みファイルまたはフォルダを指定し、日本語のJSON/TXT/SRT/VTTを生成します。翻訳・動画制作・外部APIは不要です。
```sh
cd ~/chollima
bash gravity.sh
bash gravity.sh ~/storage/shared/Download/配信176.m4a
bash gravity.sh ~/storage/shared/Documents/whisper-in --profile whisper
```
引数なしの場合は既存の Documents/whisper-in を処理。出力先は Documents/gravity-transcripts（共有ストレージ未接続の場合はホームのgravity-transcripts）。プロファイル・バックエンド別に保存し、チェックポイントで再開します。元録音は変更しません。fast（既定）は常駐SenseVoiceを優先、未導入ならSenseVoice CLIまたはWhisperを選択します。whisper はWhisperのセグメント時刻を利用、npu は既存Androidブリッジの起動が必要。SenseVoice/NPUの時刻はチャンク単位の概算。fastの実測速度・精度は未検証。GRAVITYアプリのライブ内部音声を直接取り込む機能、Drive自動取得は未実装。
テスト: `python -m unittest discover -s asr -p 'test_gravity.py'`。
