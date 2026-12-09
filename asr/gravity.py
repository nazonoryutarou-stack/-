"""GRAVITY recording entrypoint; reuses the local ASR engine without translation."""
import argparse
import os
import sys
from pathlib import Path

import engine

HOME = Path.home()
SHARED = HOME / "storage/shared/Documents"


def choose(profile, cfg, worker, qnn_installed):
    if profile == "whisper":
        if not cfg["whisper"]["ready"]:
            raise ValueError("Whisper is not ready. Run asr/engine.py doctor.")
        return ["--backend", "whisper", "--threads", "2", "--chunk", "30"]
    if profile == "npu":
        if not qnn_installed:
            raise ValueError("NPU bridge is not installed; start the bridge before use.")
        return ["--backend", "qnn", "--chunk", "5"]
    if cfg["sensevoice"]["ready"]:
        if worker.is_file() and os.access(worker, os.X_OK):
            return ["--preset", "balanced"]
        return ["--backend", "sensevoice", "--threads", "4", "--chunk", "15", "--group", "4"]
    if cfg["whisper"]["ready"]:
        return choose("whisper", cfg, worker, qnn_installed)
    raise ValueError("No local ASR model available. Run asr/engine.py doctor.")


def main():
    p = argparse.ArgumentParser(description="GRAVITY Japanese recording transcription")
    p.add_argument("input", nargs="?", type=Path, default=SHARED / "whisper-in")
    p.add_argument("--profile", choices=["fast", "whisper", "npu"], default="fast")
    p.add_argument("--out", type=Path, default=(SHARED / "gravity-transcripts" if SHARED.is_dir() else HOME / "gravity-transcripts"))
    p.add_argument("--restart", action="store_true")
    a = p.parse_args()
    source = a.input.expanduser().resolve()
    if not source.exists() or not (source.is_file() or source.is_dir()):
        p.error("Recording not found: " + str(source) + " (use termux-setup-storage if needed)")
    cfg = engine.settings()
    if not cfg["ffmpeg"]:
        p.error("FFmpeg is not ready: " + cfg["ffmpeg_detail"])
    worker = Path(os.environ.get("ASR_SENSE_WORKER", str(engine.DEFAULT_WORKER))).expanduser()
    try:
        flags = choose(a.profile, cfg, worker, engine.TOKEN.is_file() and engine.TOKEN.with_name("bridge.apk").is_file())
    except ValueError as e:
        p.error(str(e))
    mode = "batch" if source.is_dir() else "file"
    # Distinct profiles do not overwrite another profile's existing checkpoints.
    variant = a.profile + ("-resident" if "--preset" in flags else "-" + flags[1])
    output = a.out.expanduser() / variant
    cmd = [sys.executable, str(Path(engine.__file__).resolve()), mode, str(source),
           "--lang", "ja", "--out", str(output), *flags]
    if a.restart:
        cmd.append("--restart")
    print("ASR: " + " ".join(flags) + "\nOutput: " + str(output), file=sys.stderr, flush=True)
    os.execv(sys.executable, cmd)


if __name__ == "__main__":
    main()
