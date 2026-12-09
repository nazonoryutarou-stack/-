#!/usr/bin/env bash
set -euo pipefail
# Foreground process. Stop with Ctrl-C; no remote listener.
bin="${CHOLLIMA_LLAMA_SERVER:-}"
if [[ -z "$bin" ]]; then
  for candidate in "$(command -v llama-server || true)" "$HOME/llama.cpp/build/bin/llama-server" "$HOME/llama.cpp/build-vulkan/bin/llama-server"; do
    if [[ -n "$candidate" && -x "$candidate" ]]; then bin="$candidate"; break; fi
  done
fi
if [[ -z "$bin" ]]; then
  echo "llama-server not found. Install a recent Android-compatible llama.cpp or set CHOLLIMA_LLAMA_SERVER." >&2
  exit 1
fi
args=(--host 127.0.0.1 --port 18767 --alias chollima-mt --ctx-size 1024 --parallel 1 --threads "${CHOLLIMA_MT_THREADS:-4}" --n-gpu-layers "${CHOLLIMA_MT_GPU_LAYERS:-0}")
if [[ -n "${CHOLLIMA_MT_MODEL:-}" ]]; then
  args+=(-m "$CHOLLIMA_MT_MODEL")
else
  args+=(-hf tencent/Hy-MT3-1.8B-GGUF:Q4_K_M)
fi
exec "$bin" "${args[@]}"
