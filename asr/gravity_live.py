#!/usr/bin/env python3
"""Live Japanese transcript from authenticated local PCM or an explicit stdin pipe."""
import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOME = Path.home()

def stamp(seconds, sep=","):
    ms=max(0,round(seconds*1000))
    h,ms=divmod(ms,3600000)
    m,ms=divmod(ms,60000)
    s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"

def run(source, args):
    folder=args.out.expanduser()/("gravity-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    folder.mkdir(parents=True,mode=0o700)
    cmd=[sys.executable,str(ROOT/"engine.py"),"live","-","--pcm-stdin","--lang","ja","--pause-split"]
    if args.backend=="qnn":
        cmd+=["--backend","qnn","--chunk","5"]
    elif args.backend=="whisper":
        cmd+=["--backend","whisper","--threads","2","--chunk","6"]
    else:
        cmd+=["--preset","balanced","--chunk","6"]
    print(f"保存先: {folder}",file=sys.stderr,flush=True)
    count=0
    with (folder/"live.jsonl").open("w",encoding="utf-8",buffering=1) as raw, (folder/"live.txt").open("w",encoding="utf-8",buffering=1) as txt, (folder/"live.srt").open("w",encoding="utf-8",buffering=1) as srt, (folder/"live.vtt").open("w",encoding="utf-8",buffering=1) as vtt, (folder/"engine.log").open("w") as err:
        vtt.write("WEBVTT\n\n")
        p=subprocess.Popen(cmd,stdin=source,stdout=subprocess.PIPE,stderr=err,text=True,encoding="utf-8")
        try:
            for line in p.stdout:
                row=json.loads(line)
                raw.write(json.dumps(row,ensure_ascii=False)+"\n")
                if row.get("boundary")=="overload":
                    print(f"[音声欠落 {stamp(row['audio_start'])}–{stamp(row['audio_end'])}]",flush=True)
                for seg in row.get("segments",[]):
                    a,b,t=seg["start"],seg["end"],seg["text"]
                    count+=1
                    txt.write(f"[{stamp(a)}] {t}\n")
                    srt.write(f"{count}\n{stamp(a)} --> {stamp(b)}\n{t}\n\n")
                    vtt.write(f"{count}\n{stamp(a,'.')} --> {stamp(b,'.')}\n{t}\n\n")
                    print(f"[{stamp(a)}] {t}",flush=True)
            return p.wait()
        finally:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=4)
                except subprocess.TimeoutExpired:p.kill();p.wait()
            p.stdout.close()

def main():
    p=argparse.ArgumentParser(description="Live GRAVITY Japanese ASR")
    p.add_argument("--stdin",action="store_true",help="PCM s16le mono 16kHz on stdin")
    p.add_argument("--backend",choices=["sensevoice","qnn","whisper"],default="sensevoice")
    p.add_argument("--out",type=Path,default=HOME/"gravity-live")
    a=p.parse_args()
    if a.stdin:
        return run(sys.stdin.buffer,a)
    key=secrets.token_hex(16)
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        listener.bind(("127.0.0.1",18768))
        listener.listen(1)
        print("Capture code: "+key,flush=True)
        print("Waiting for local Android capture app on port 18768",flush=True)
        conn,_=listener.accept()
        with conn:
            conn.settimeout(10)
            header=b""
            while len(header)<32:
                data=conn.recv(32-len(header))
                if not data:raise RuntimeError("Capture disconnected")
                header+=data
            if not secrets.compare_digest(header,key.encode()):
                raise RuntimeError("Invalid capture code")
            conn.settimeout(None)
            return run(conn,a)

if __name__=="__main__":
    try: sys.exit(main())
    except KeyboardInterrupt: sys.exit(130)
