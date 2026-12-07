"""One local live ASR session, with private timestamped JSONL records."""
import datetime
import json
import os
import secrets
import signal
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

ROOT=Path(__file__).resolve().parent
LOCK=threading.RLock()
SESSION=None
LANGS={"auto","ko","ja","en","zh","yue"}

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def terminate(p):
    if p.poll() is None:
        try: os.killpg(p.pid,signal.SIGTERM)
        except ProcessLookupError: pass
        try: p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait()

def run_session(s):
    p=s["process"]
    try:
        with s["path"].open("a",encoding="utf-8") as out:
            out.write(json.dumps({"type":"session","station":s["station"],"started_utc":s["started"],"language":s["lang"],"engine":s["engine"],"clock":"audio offset since decoder start; independent of player"},ensure_ascii=False)+"\n")
            out.flush()
            for line in p.stdout:
                try: row=json.loads(line)
                except ValueError: continue
                if not isinstance(row,dict) or "segments" not in row: continue
                row["received_utc"]=utc()
                out.write(json.dumps(row,ensure_ascii=False)+"\n")
                out.flush()
                with LOCK:
                    s["seq"]+=1
                    s["rows"].append({"seq":s["seq"],**row})
                    s["state"]="running"
            code=p.wait()
            with LOCK:
                s["state"]="stopped" if s["stop"] or code==0 else "error"
                if s["state"]=="error":
                    s["error"]=f"ASR exit {code}; "+s["log"].read_text(encoding="utf-8",errors="replace")[-400:]
            out.write(json.dumps({"type":"end","ended_utc":utc(),"exit":code},ensure_ascii=False)+"\n")
    except Exception as e:
        with LOCK:
            s["state"]="error"
            s["error"]=str(e)[:240]
    finally:
        terminate(p)
        p.stdout.close()

def watchdog(s):
    while s["process"].poll() is None:
        time.sleep(2)
        with LOCK:
            expired=time.monotonic()-s["seen"]>45 or s["stop"]
            if expired: s["stop"]=True
        if expired:
            terminate(s["process"])
            return

def start(station,url,lang,engine='cpu'):
    global SESSION
    if lang not in LANGS: raise ValueError("Unsupported language")
    if engine not in ("cpu","qnn"): raise ValueError("Unsupported engine")
    if engine=="qnn" and not (Path.home()/".local/share/chollima-asr/npu-bridge/bridge.key").is_file():
        raise ValueError("NPU bridge not installed")
    with LOCK:
        if SESSION and SESSION["process"].poll() is None:
            raise ValueError("ASR session already active; stop it first")
        folder=Path.home()/".local/share/chollima-asr/live-records"
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        token=secrets.token_urlsafe(24)
        name=time.strftime("%Y%m%d-%H%M%S")+"-"+station+"-"+secrets.token_hex(4)
        path=folder/(name+".jsonl")
        log=folder/(name+".log")
        with log.open("wb") as err:
            p=subprocess.Popen([sys.executable,str(ROOT/"asr/engine.py"),"live",url,
                *(["--backend","qnn"] if engine=="qnn" else ["--preset","light"]),"--lang",lang,"--chunk","5" if engine=="qnn" else "8","--pause-split"],
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=err,
                text=True,encoding="utf-8",errors="replace",start_new_session=True)
        s={"id":token,"station":station,"lang":lang,"started":utc(),"engine":engine,"path":path,"log":log,
           "process":p,"state":"starting","error":"","rows":deque(maxlen=120),"seq":0,
           "seen":time.monotonic(),"stop":False}
        SESSION=s
        threading.Thread(target=run_session,args=(s,),daemon=True).start()
        threading.Thread(target=watchdog,args=(s,),daemon=True).start()
        return {"id":token,"state":"starting","record":path.name}

def get(token,after=0):
    with LOCK:
        s=SESSION
        if not s or not secrets.compare_digest(s["id"],token): raise ValueError("Unknown session")
        s["seen"]=time.monotonic()
        return {"state":s["state"],"error":s["error"],"record":s["path"].name,
                "rows":[r for r in s["rows"] if r["seq"]>after]}

def stop(token):
    with LOCK:
        s=SESSION
        if not s or not secrets.compare_digest(s["id"],token): raise ValueError("Unknown session")
        s["stop"]=True
    terminate(s["process"])
    return {"state":"stopped","record":s["path"].name}
