#!/usr/bin/env python3
"""Local ASR orchestration. No model weights or audio are sent to any service."""
import argparse
import hashlib
import itertools
from contextlib import ExitStack
from resident import ResidentSense, DEFAULT_WORKER
from qnn_bridge import QnnSense, TOKEN
from live_segments import utterances
from live_buffer import LiveBuffer
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

HOME=Path.home()
RATE=16000
MODEL_DIR=HOME/".local/share/chollima-asr/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
def executable(env,name,paths=()):
    value=os.environ.get(env)
    if value:
        return shutil.which(os.path.expanduser(value))
    for p in [shutil.which(name), *paths]:
        if p and Path(p).is_file() and os.access(p,os.X_OK):
            return str(p)
    return None

def probe_ffmpeg(path):
    if not path:
        return False, "ffmpeg not found in PATH"
    try:
        p=subprocess.run([path,"-version"],capture_output=True,text=True,
            encoding="utf-8",errors="replace",timeout=10)
        if p.returncode:
            return False, (p.stderr or p.stdout or str(p.returncode)).strip()[-1500:]
        return True, p.stdout.splitlines()[0] if p.stdout else "OK"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)

def settings():
    whisper=executable("ASR_WHISPER_BIN","whisper-cli",[
        HOME/".local/share/subeha-whisper-token/whisper.cpp/build/bin/whisper-cli",
        HOME/"whisper.cpp/build/bin/whisper-cli",
        HOME/"whisper.cpp/build/bin/main",
        HOME/"whisper.cpp/whisper-cli",
        HOME/".local/bin/whisper-cli",
        HOME/"whisper.cpp/main"])
    models=[HOME/".local/share/subeha-whisper-token/models/ggml-small-q5_1.bin",HOME/"whisper.cpp/models/ggml-small-q5_1.bin"]
    default_model=next((p for p in models if p.is_file()),models[-1])
    model=Path(os.environ.get("ASR_WHISPER_MODEL",str(default_model))).expanduser()
    sense=executable("ASR_SHERPA_BIN","sherpa-onnx-offline",[
        *sorted((HOME/".local/share/chollima-asr/runtime").glob("*/bin/sherpa-onnx-offline"),reverse=True),
        HOME/"sherpa-onnx/build/bin/sherpa-onnx-offline",
        HOME/".local/bin/sherpa-onnx-offline"])
    sm=Path(os.environ.get("ASR_SENSE_MODEL",str(MODEL_DIR/"model.int8.onnx"))).expanduser()
    tok=Path(os.environ.get("ASR_SENSE_TOKENS",str(MODEL_DIR/"tokens.txt"))).expanduser()
    ffmpeg=shutil.which("ffmpeg")
    ffmpeg_ready,ffmpeg_detail=probe_ffmpeg(ffmpeg)
    return {
        "ffmpeg":ffmpeg if ffmpeg_ready else None,
        "ffmpeg_path":ffmpeg,
        "ffmpeg_ready":ffmpeg_ready,
        "ffmpeg_detail":ffmpeg_detail,
        "whisper":{"bin":whisper,"model":str(model),"ready":bool(whisper and model.is_file())},
        "sensevoice":{"bin":sense,"model":str(sm),"tokens":str(tok),"ready":bool(sense and sm.is_file() and tok.is_file())}
    }

def run(cmd,timeout=180):
    env=os.environ.copy()
    lib_dir=Path(cmd[0]).resolve().parent.parent/"lib"
    if Path(cmd[0]).name=="sherpa-onnx-offline" and lib_dir.is_dir():
        env["LD_LIBRARY_PATH"]=str(lib_dir)+(":"+env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    p=subprocess.run([str(x) for x in cmd],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    if p.returncode:
        raise RuntimeError(f"{Path(cmd[0]).name}: exit {p.returncode}: {p.stderr[-1200:]}")
    return p.stdout

def clean(text):
    return " ".join(text.split())

def segment(start,end,text):
    return {"start":round(start,3),"end":round(end,3),"text":clean(text)}

def parse_whisper(data,duration):
    rows=[]
    if not isinstance(data.get("transcription"),list):
        raise ValueError("whisper JSON has no transcription array")
    for r in data["transcription"]:
        off=r.get("offsets",{})
        a=max(0,min(duration,float(off["from"])/1000))
        b=max(a,min(duration,float(off["to"])/1000))
        text=clean(r.get("text",""))
        if text and b>a:
            rows.append(segment(a,b,text))
    return rows

def parse_sense(stdout,duration):
    for line in stdout.splitlines():
        try:
            row=json.loads(line)
        except ValueError:
            continue
        if isinstance(row,dict) and isinstance(row.get("text"),str):
            text=clean(row["text"])
            # Chunk-level boundaries, not word-level alignments.
            return [segment(0,duration,text)] if text else []
    raise ValueError("SenseVoice CLI did not return JSON text")

def recognize(cfg,backend,language,threads,pcm,tmp):
    duration=len(pcm)/(2*RATE)
    wav=tmp/"input.wav"
    with wave.open(str(wav),"wb") as w:
        w.setparams((1,2,RATE,0,"NONE","not compressed"))
        w.writeframes(pcm)
    b=cfg[backend]
    if backend=="whisper":
        out=tmp/"result"
        out.with_suffix(".json").unlink(missing_ok=True)
        run([b["bin"],"-m",b["model"],"-f",wav,"-l",language,"-t",threads,"-oj","-of",out])
        return parse_whisper(json.loads(out.with_suffix(".json").read_text(encoding="utf-8")),duration)
    if language not in ("auto","zh","ja","ko","en","yue"):
        raise ValueError("SenseVoice supports auto/zh/ja/ko/en/yue")
    return parse_sense(run([b["bin"],"--sense-voice-model="+b["model"],"--tokens="+b["tokens"],
        "--sense-voice-language="+language,"--sense-voice-use-itn=true","--num-threads="+str(threads),
        "--debug=false",wav]),duration)

def parse_sense_batch(stdout,durations):
    results=[]
    for line in stdout.splitlines():
        try:
            row=json.loads(line)
        except ValueError:
            continue
        if isinstance(row,dict) and isinstance(row.get("text"),str):
            results.append(row["text"])
    if len(results)!=len(durations):
        raise ValueError(f"SenseVoice result count mismatch: {len(results)} != {len(durations)}")
    return [[segment(0,d,text)] if clean(text) else [] for text,d in zip(results,durations)]

def recognize_group(cfg,backend,language,threads,pcms,tmp):
    if backend!="sensevoice" or len(pcms)==1:
        return [recognize(cfg,backend,language,threads,pcm,tmp) for pcm in pcms]
    if language not in ("auto","zh","ja","ko","en","yue"):
        raise ValueError("SenseVoice supports auto/zh/ja/ko/en/yue")
    files=[]
    for i,pcm in enumerate(pcms):
        wav=tmp/f"batch-{i:03d}.wav"
        with wave.open(str(wav),"wb") as w:
            w.setparams((1,2,RATE,0,"NONE","not compressed"))
            w.writeframes(pcm)
        files.append(wav)
    b=cfg[backend]
    stdout=run([b["bin"],"--sense-voice-model="+b["model"],"--tokens="+b["tokens"],
        "--sense-voice-language="+language,"--sense-voice-use-itn=true","--num-threads="+str(threads),
        "--debug=false",*files],timeout=300)
    return parse_sense_batch(stdout,[len(pcm)/(2*RATE) for pcm in pcms])

def chunks(source,cfg,seconds,live=False,on_process=None):
    # Decode incrementally; never make a full WAV copy of a long recording.
    cmd=[cfg["ffmpeg"],"-nostdin","-hide_banner","-loglevel","error"]
    if live:
        cmd+=["-rw_timeout","15000000"]
    cmd+=["-i",str(source),"-map","0:a:0","-vn","-ac","1","-ar",str(RATE),"-f","s16le","pipe:1"]
    with tempfile.TemporaryFile() as err:
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=err)
        try:
            if on_process: on_process(p)
            while True:
                pcm=p.stdout.read(int(seconds*RATE*2))
                if not pcm:
                    break
                if len(pcm)%2:
                    raise RuntimeError("Invalid PCM length")
                yield pcm
            rc=p.wait(timeout=10)
            if rc:
                err.seek(0)
                raise RuntimeError("ffmpeg: "+err.read(3000).decode("utf-8","replace"))
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            p.stdout.close()

def stamp(t,comma=False):
    n=max(0,round(t*1000))
    h,n=divmod(n,3600000)
    m,n=divmod(n,60000)
    s,n=divmod(n,1000)
    return f"{h:02}:{m:02}:{s:02}{',' if comma else '.'}{n:03}"

def atomic(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        name=f.name
        f.write(text)
    try:
        os.replace(name,path)
    finally:
        Path(name).unlink(missing_ok=True)

def write_results(prefix,state):
    rows=state["segments"]
    atomic(Path(str(prefix)+".json"),json.dumps(state,ensure_ascii=False,indent=2)+"\n")
    atomic(Path(str(prefix)+".txt"),"\n".join(r["text"] for r in rows)+"\n")
    def subs(comma):
        return "\n\n".join(f"{i}\n{stamp(r['start'],comma)} --> {stamp(r['end'],comma)}\n{r['text']}" for i,r in enumerate(rows,1))+"\n"
    atomic(Path(str(prefix)+".srt"),subs(True))
    atomic(Path(str(prefix)+".vtt"),"WEBVTT\n\n"+subs(False))

def file_id(path):
    s=path.stat()
    return [str(path.resolve()),s.st_size,s.st_mtime_ns]

def process_file(source,prefix,args,cfg,backend):
    # Resume only when the input identity and backend settings still match.
    signature={"input":file_id(source),"backend":backend,"language":args.lang,"chunk":args.chunk,"threads":args.threads}
    if backend=="qnn":
        signature["bridge_apk"]=file_id(TOKEN.with_name("bridge.apk"))
    else:
        b=cfg[backend]
        signature.update(model=file_id(Path(b["model"])),bin=file_id(Path(b["bin"])),
            tokens=file_id(Path(b["tokens"])) if backend=="sensevoice" else None)
    group_size=args.group if backend=="sensevoice" else 1
    if group_size!=1:
        signature["group"]=group_size
    if args.resident and backend=="sensevoice":
        worker=Path(os.environ.get("ASR_SENSE_WORKER",str(DEFAULT_WORKER))).expanduser()
        signature["resident_worker"]=file_id(worker)
    cp=Path(str(prefix)+".checkpoint.json")
    state={"signature":signature,"chunks":0,"audio_seconds":0,"processing_seconds":0,"segments":[],"complete":False}
    if cp.exists() and not args.restart:
        state=json.loads(cp.read_text(encoding="utf-8"))
        if state["signature"]!=signature:
            raise ValueError("Checkpoint differs; use --restart or a new output directory")
    if state["complete"]:
        write_results(prefix,state)
        return state
    with tempfile.TemporaryDirectory(prefix="chollima-asr-") as t, ExitStack() as stack:
        worker=None
        offset=0
        stream=enumerate(chunks(source,cfg,args.chunk))
        for _ in range(state["chunks"]):
            item=next(stream,None)
            if item is None:
                raise ValueError("Input ended before checkpoint")
            offset+=len(item[1])/(2*RATE)
        while True:
            group=list(itertools.islice(stream,group_size))
            if not group:
                break
            begin=time.monotonic()
            if backend=="qnn" or (args.resident and backend=="sensevoice"):
                if worker is None:
                    cls=QnnSense if backend=="qnn" else ResidentSense
                    worker=stack.enter_context(cls(cfg,args.lang,args.threads))
                results=[]
                for _,pcm in group:
                    text=worker.recognize(pcm)
                    results.append([segment(0,len(pcm)/(2*RATE),text)] if clean(text) else [])
            else:
                results=recognize_group(cfg,backend,args.lang,args.threads,[pcm for _,pcm in group],Path(t))
            for (i,pcm),rows in zip(group,results):
                duration=len(pcm)/(RATE*2)
                for row in rows:
                    state["segments"].append(segment(offset+row["start"],offset+row["end"],row["text"]))
                offset+=duration
                state["chunks"]=i+1
            state["audio_seconds"]=round(offset,3)
            state["processing_seconds"]+=time.monotonic()-begin
            atomic(cp,json.dumps(state,ensure_ascii=False))
            print(f"{source.name}: {offset:.1f}s / ASR RTF {state['processing_seconds']/offset:.3f}",file=sys.stderr)
    if not state["chunks"]:
        raise RuntimeError("No audio decoded")
    state["complete"]=True
    atomic(cp,json.dumps(state,ensure_ascii=False))
    write_results(prefix,state)
    return state

def live(source,args,cfg,backend):
    # Decode and segment independently of recognition. The clock is not the player clock.
    with tempfile.TemporaryDirectory(prefix="chollima-asr-live-") as t, ExitStack() as stack:
        cls=QnnSense if backend=="qnn" else ResidentSense if args.resident and backend=="sensevoice" else None
        worker=stack.enter_context(cls(cfg,args.lang,args.threads)) if cls else None
        queue=stack.enter_context(LiveBuffer())
        def decode():
            def raw_frames():
                size=int((0.02 if args.pause_split else args.chunk)*RATE*2)
                while True:
                    data=sys.stdin.buffer.read(size)
                    if not data: break
                    if len(data)%2: raise ValueError("Odd PCM byte count")
                    yield data
            stream=raw_frames() if args.pcm_stdin else chunks(source,cfg,0.02 if args.pause_split else args.chunk,True,on_process=queue.register)
            try:
                if args.pause_split:
                    yield from utterances(stream,args.chunk)
                else:
                    pos=0
                    for pcm in stream:
                        end=pos+len(pcm)/(RATE*2)
                        yield pos,end,pcm,"limit"
                        pos=end
            finally:
                stream.close()
        queue.start(decode())
        for start,end,pcm,reason,stats in queue:
            duration=len(pcm)/(RATE*2)
            begin=time.monotonic()
            if not pcm:
                rows=[]
            elif worker:
                text=worker.recognize(pcm)
                rows=[segment(0,duration,text)] if clean(text) else []
            else:
                rows=recognize(cfg,backend,args.lang,args.threads,pcm,Path(t))
            print(json.dumps({"audio_start":round(start,3),"audio_end":round(end,3),"backend":backend,
                "boundary":reason,"processing_seconds":round(time.monotonic()-begin,3),**stats,
                "segments":[segment(start+r["start"],start+r["end"],r["text"]) for r in rows]},ensure_ascii=False),flush=True)

def main():
    p=argparse.ArgumentParser(description="Chollima local ASR engine 0.6")
    p.add_argument("mode",choices=["doctor","file","batch","compare","live"])
    p.add_argument("input",nargs="?")
    p.add_argument("--backend",choices=["auto","whisper","sensevoice","qnn"],default="auto")
    p.add_argument("--lang",default="ja")
    p.add_argument("--threads",type=int,default=None)
    p.add_argument("--chunk",type=int,default=None)
    p.add_argument("--preset",choices=["fast","balanced","light"],help="Resident SenseVoice: fast=6 threads/10s, balanced=4/15s, light=2/10s")
    p.add_argument("--group",type=int,default=1,help="SenseVoice chunks per invocation (file/batch/compare only)")
    p.add_argument("--out",type=Path,default=HOME/"chollima-asr-output")
    p.add_argument("--restart",action="store_true")
    p.add_argument("--pause-split",action="store_true",help="Experimental live pause and steady-tone detection")
    p.add_argument("--pcm-stdin",action="store_true",help="Live raw PCM16 little-endian mono 16kHz on stdin")
    p.add_argument("--resident",action="store_true",help="Experimental native resident SenseVoice process")
    a=p.parse_args()
    if a.pcm_stdin and a.mode!="live":
        p.error("--pcm-stdin is live only")
    if a.pcm_stdin and a.input not in (None,"-"):
        p.error("Use - for raw stdin")
    if a.pcm_stdin: a.input="-"
    if a.pause_split and a.mode!="live":
        p.error("--pause-split is live only")
    if a.preset:
        if a.backend in ("whisper","qnn") or a.mode=="compare" or a.group!=1:
            p.error("Presets require SenseVoice, group 1, and file/batch/live mode")
        threads,chunk={"fast":(6,10),"balanced":(4,15),"light":(2,10)}[a.preset]
        a.backend="sensevoice"
        a.resident=True
    else:
        threads,chunk=2,5 if a.backend=="qnn" else 15
    a.threads=threads if a.threads is None else a.threads
    a.chunk=chunk if a.chunk is None else a.chunk
    cfg=settings()
    cfg["qnn"]={"installed":TOKEN.is_file() and TOKEN.with_name("bridge.apk").is_file(),"note":"Android bridge must be started; inference not checked by doctor"}
    if a.mode=="doctor":
        print(json.dumps(cfg,ensure_ascii=False,indent=2))
        return 0 if cfg["ffmpeg"] and any(cfg[k]["ready"] for k in ("sensevoice","whisper")) else 1
    if a.backend=="qnn" and (a.chunk>5 or a.group!=1 or a.resident or a.mode=="compare"):
        p.error("QNN requires 3..5 second chunks, group 1, no --resident and no compare")
    if not a.input or not 1<=a.threads<=8 or not 3<=a.chunk<=30:
        p.error("input required; threads=1..8, chunk=3..30")
    if not 1<=a.group<=8 or a.chunk*a.group>120:
        p.error("group=1..8; chunk * group <= 120 seconds")
    if a.resident and (a.group!=1 or a.backend=="whisper"):
        p.error("--resident requires --group 1 and SenseVoice")
    if a.mode=="live" and a.group!=1:
        p.error("live mode requires --group 1")
    if not cfg["ffmpeg"] and not a.pcm_stdin:
        p.error("Install or repair ffmpeg")
    available=[b for b in ("sensevoice","whisper") if cfg[b]["ready"]]
    if a.backend=="qnn" and cfg["qnn"]["installed"]:
        available.append("qnn")
    if not available:
        p.error("No backend found. Run doctor and configure model/executable paths.")
    backends=available if a.mode=="compare" else [available[0] if a.backend=="auto" else a.backend]
    if any(b not in available for b in backends):
        p.error("Requested backend not ready")
    if a.resident and "sensevoice" not in backends:
        p.error("Resident mode requires SenseVoice")
    if a.resident and not Path(os.environ.get("ASR_SENSE_WORKER",str(DEFAULT_WORKER))).expanduser().is_file():
        p.error("Run bash asr/build-sense-worker.sh first")
    if a.mode=="live":
        live(a.input,a,cfg,backends[0])
        return 0
    source=Path(a.input).expanduser().resolve()
    exts={".wav",".mp3",".m4a",".aac",".flac",".ogg",".opus",".mp4",".mkv",".webm",".mov"}
    files=sorted(x for x in source.iterdir() if x.is_file() and x.suffix.lower() in exts) if a.mode=="batch" and source.is_dir() else [source] if a.mode!="batch" and source.is_file() else []
    if not files:
        p.error("No input audio/video files found")
    # The local web server serves the repository; keep private results elsewhere.
    out=a.out.expanduser().resolve()
    repo=Path(__file__).resolve().parent.parent
    if out==repo or repo in out.parents:
        p.error("Output must be outside the web-served repository")
    report=[]
    failures=0
    for src in files:
        for b in backends:
            digest=hashlib.sha256(str(src).encode()).hexdigest()[:10]
            prefix=out/b/(src.name+"."+digest)
            try:
                started=time.monotonic()
                state=process_file(src,prefix,a,cfg,b)
                invocation_seconds=time.monotonic()-started
                report.append({"file":str(src),"backend":b,"seconds":state["audio_seconds"],
                    "asr_seconds":round(state["processing_seconds"],3),
                    "invocation_seconds":round(invocation_seconds,3),
                    "preset":a.preset,
                    "rtf":round(state["processing_seconds"]/state["audio_seconds"],4),"output":str(prefix)})
            except Exception as e:
                failures+=1
                print(f"{src.name} / {b}: {e}",file=sys.stderr)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return int(bool(failures))

if __name__=="__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as e:
        print(str(e),file=sys.stderr)
        sys.exit(1)
