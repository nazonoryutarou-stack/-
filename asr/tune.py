#!/usr/bin/env python3
"""Repeatable on-device benchmark of the resident SenseVoice backend."""
import argparse
import hashlib
import json
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

def csv_int(s):
    try:
        return sorted(set(int(x) for x in s.split(",")))
    except ValueError as e:
        raise argparse.ArgumentTypeError("comma-separated integers required") from e

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    p.add_argument("--lang",default="ja")
    p.add_argument("--threads",type=csv_int,default=[1,2,4])
    p.add_argument("--chunks",type=csv_int,default=[10,15,30])
    p.add_argument("--repeat",type=int,default=2)
    p.add_argument("--cooldown",type=float,default=3)
    p.add_argument("--out",type=Path,default=Path.home()/"asr-tuning")
    a=p.parse_args()
    if not a.input.is_file() or not all(1<=x<=8 for x in a.threads) or not all(3<=x<=30 for x in a.chunks) or not 1<=a.repeat<=5 or not 0<=a.cooldown<=120:
        p.error("Check input, threads 1..8, chunks 3..30, repeat 1..5, cooldown 0..120")
    engine=Path(__file__).resolve().with_name("engine.py")
    out=a.out.expanduser().resolve()
    repo=engine.parent.parent
    if out==repo or repo in out.parents:
        p.error("Output must be outside repository")
    root=out/time.strftime("%Y%m%d-%H%M%S")
    root.mkdir(parents=True,exist_ok=False)
    configs=[(t,c) for t in a.threads for c in a.chunks]
    rng=random.Random(42)
    rows=[]
    for repeat in range(1,a.repeat+1):
        order=configs[:]
        rng.shuffle(order)
        for threads,chunk in order:
            label=f"t{threads}-c{chunk}-r{repeat}"
            target=root/label
            print(f"=== {label} ===",flush=True)
            cmd=[sys.executable,str(engine),"file",str(a.input.resolve()),"--backend","sensevoice",
                 "--lang",a.lang,"--threads",str(threads),"--chunk",str(chunk),
                 "--resident","--out",str(target),"--restart"]
            begin=time.monotonic()
            result=subprocess.run(cmd,stdout=subprocess.PIPE,text=True,encoding="utf-8")
            elapsed=time.monotonic()-begin
            try:
                if result.returncode:
                    raise ValueError(f"engine exit {result.returncode}")
                report=json.loads(result.stdout)[0]
                text=Path(report["output"]+".txt").read_bytes()
                row={"threads":threads,"chunk":chunk,"repeat":repeat,"seconds":report["seconds"],
                     "asr_seconds":report["asr_seconds"],"wall_seconds":round(elapsed,4),
                     "wall_rtf":elapsed/report["seconds"],"asr_rtf":report["rtf"],
                     "text_sha256":hashlib.sha256(text).hexdigest(),"text_file":report["output"]+".txt"}
                print(f"wall RTF {row['wall_rtf']:.4f}; speed {1/row['wall_rtf']:.2f}x",flush=True)
            except (ValueError,KeyError,IndexError,OSError,ZeroDivisionError) as e:
                row={"threads":threads,"chunk":chunk,"repeat":repeat,"error":str(e)}
                print(row["error"],file=sys.stderr)
            rows.append(row)
            (root/"runs.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
            if len(rows)<len(configs)*a.repeat:
                time.sleep(a.cooldown)
    summary=[]
    for t,c in configs:
        good=[x for x in rows if x["threads"]==t and x["chunk"]==c and "wall_rtf" in x]
        if not good:
            continue
        median=statistics.median(x["wall_rtf"] for x in good)
        summary.append({"threads":t,"chunk":c,"successful_runs":len(good),
                        "median_wall_rtf":round(median,5),"median_speed":round(1/median,2),
                        "min_wall_rtf":round(min(x["wall_rtf"] for x in good),5),
                        "max_wall_rtf":round(max(x["wall_rtf"] for x in good),5),
                        "text_repeat_consistent":len({x["text_sha256"] for x in good})==1})
    summary.sort(key=lambda x:(x["successful_runs"]!=a.repeat,x["median_wall_rtf"]))
    (root/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))
    print("Results:",root)
    return int(any("error" in x for x in rows))

if __name__=="__main__":
    sys.exit(main())
