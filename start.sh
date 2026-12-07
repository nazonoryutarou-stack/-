#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
command -v python >/dev/null || pkg install -y python
URL=http://127.0.0.1:18765/
# Retire only a server belonging to either of our known install paths.
for dir in "$HOME/world-receiver" "$PWD"; do
 if [ -f "$dir/server.pid" ]; then
  pid=$(cat "$dir/server.pid")
  if [[ "$pid" =~ ^[0-9]+$ ]] && [ -r "/proc/$pid/cmdline" ] && [ "$(readlink "/proc/$pid/cwd" 2>/dev/null)" = "$dir" ] && tr '\0' ' ' < "/proc/$pid/cmdline" | grep -Eq 'http.server 18765|server.py'; then kill "$pid" 2>/dev/null || true; fi
 fi
done
sleep 1
nohup python server.py > server.log 2>&1 </dev/null &
echo $! > server.pid
sleep 1
python -c "import urllib.request,json;assert json.load(urllib.request.urlopen('http://127.0.0.1:18765/api/version',timeout=3))['version']=='0.10'" || { echo '起動失敗: server.log を確認'; exit 1; }
termux-open-url "$URL?v=10" || echo "$URL?v=10"
