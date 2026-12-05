#!/data/data/com.termux/files/usr/bin/bash
set -eu
cd "$(dirname "$0")"
git pull --ff-only
bash start.sh
