# 千里馬 NPU bridge (experimental)
Uses the already installed official sherpa-onnx 2.0.2 QNN 5-second SenseVoice APK locally. The build copies its DEX, ARM64 native libraries and selected model assets into a separate locally signed companion APK. It does not change the official APK or default recognizer. Do not redistribute the generated APK; review upstream model and QNN licensing before any distribution.

Build with Android 35 SDK, javac, aapt2, d8, apksigner and a connected ADB device:
```sh
bash android/npu-bridge/build.sh
```
Press NPUエンジンを起動 in the companion app. No microphone permission. Loopback-only TCP port 18766; build-local key is embedded in the local APK and stored in Termux, so do not share the APK. It is not protection against a malicious installed app capable of reading that APK.

Test:
```sh
python asr/engine.py file "$HOME/.local/share/chollima-asr/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17/test_wavs/ja.wav" --backend qnn --lang ja --out "$HOME/asr-qnn-test" --restart
```
Then restart Chollima with bash start.sh and select NPU（試験） in the live caption controls. CPU is default and remains independent. The QNN model supports up to 5 seconds per inference; timestamps are chunk boundaries, not exact word times. The HLS decoder receives audio separately from the player, so subtitle alignment is approximate. Android dataSync foreground service time limits and OS process management apply. Actual inference, dex compatibility (reflection), build and end-to-end operation on device are unverified. If the app reports an error, collect adb logcat -d -s ChollimaNpu:E AndroidRuntime:E. The bridge does not use the vendor Whisper service.
