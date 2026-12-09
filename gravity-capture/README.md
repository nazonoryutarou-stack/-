# GRAVITY リアルタイム字幕（試験）
録音後の処理ではなく、PCMの受信と認識を配信中に実行する。モデルは既存のSenseVoice常駐版を既定にし、日本語固定。原音の保存は行わず、時刻付き認識結果を逐次保存する。参加者の音声を扱う場合は同意・配信規約を確認する。

## 重要なAndroid制約
- Android標準AudioPlaybackCaptureは、対象アプリが許可したMEDIA/GAME/UNKNOWN音声のみ。VOICE_COMMUNICATIONや取得拒否音声は取得できない。
- 内部音声には通常自分のマイク音声が入らない。GRAVITYが配信用マイクを使う同一端末で別マイク録音を開始すると、無音や配信への影響が生じ得るため推奨しない。
- 別のAndroid端末に千里馬のASRを導入し、配信用端末のスピーカーと自分の声をそのマイクで拾う方式も実装。別端末側で受信プログラムと入力アプリを起動する。
- この段階ではGRAVITYの実音声取得可否・APKのビルド・実機推論を未検証。制約の回避やrootは行わない。

## 起動
Termux:
```sh
cd ~/chollima
git pull --ff-only
python asr/gravity_live.py
```
起動後に表示される32桁の接続コードを入力アプリへ入力する。NPUブリッジ起動済みなら `--backend qnn`、Whisperなら `--backend whisper` を指定。終了は入力アプリの停止。結果は ~/gravity-live/gravity-日時-乱数/ の live.txt, live.srt, live.vtt, live.jsonl。時刻は受信したPCM開始からの経過秒。SenseVoice/NPUは発話区間単位であり単語単位の時刻ではない。認識が遅い時の音声欠落はJSONLと端末表示に記録する。

## 入力アプリのビルド（未検証）
標準Android SDK/JDK17環境では、このフォルダで Gradle 8.9 を使い `gradle assembleDebug`。TermuxのAndroid対応aapt2/d8/apksignerとJDKが揃っている環境では `bash gravity-capture/build-termux.sh` を試す。ANDROID_JAR を API35 の android.jar に設定。生成されたAPKは自分でインストールする。
内部音声モードは対象アプリのUIDを入力する。ADBが使える場合は `adb shell pm list packages -U | grep -i gravity` で実機のパッケージとUIDを確認。表示されなければパッケージ名を確認する。MediaProjectionの同意画面を承認し、配信を開く。無音が続く場合は取得制限を疑う。入力は127.0.0.1のみ、32桁の接続コードはセッション毎に変更。

## 外部PCM入力
既存の録音・配信システムがリアルタイムPCMを標準出力できる場合は、16kHz mono s16le を `python asr/gravity_live.py --stdin` にパイプする。音声ファイルを後から処理する方式ではない。
