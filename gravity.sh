#!/usr/bin/env bash
# GRAVITY recordings: local Japanese transcription, not live app audio capture.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python "$ROOT/asr/gravity.py" "$@"
