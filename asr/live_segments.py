"""Pause-based live PCM segmentation; not a trained speech/music classifier."""
from array import array
from collections import deque
import math
import sys

RATE=16000
FRAME=320  # 20 ms
BYTES=FRAME*2

def frame_stats(pcm):
    a=array("h")
    a.frombytes(pcm)
    if sys.byteorder!="little": a.byteswap()
    if not a:return -100,False
    mean=sum(a)/len(a)
    energy=sum((v-mean)**2 for v in a)/len(a)
    db=10*math.log10(max(1,energy)/(32768**2))
    # A stable near-sinusoid is often a broadcast test tone. Avoid treating
    # a single tonal frame as speech; use a conservative multi-frame gate.
    z=sum((x>=mean)!=(y>=mean) for x,y in zip(a,a[1:]))
    return db,z

def utterances(frames,max_seconds=5,threshold_db=-48):
    """Yield (start,end,pcm,reason). Empty pcm is idle heartbeat.
    Offset is based on decoded samples, including silence.
    """
    pre=deque(maxlen=10)  # 200ms leading context
    active=[]
    cursor=0
    start=0
    quiet=0
    voiced=0
    last_idle=0
    limit=int(max_seconds*RATE)
    onset=0
    tone_history=deque(maxlen=15)
    for pcm in frames:
        n=len(pcm)//2
        if not n:continue
        db,z=frame_stats(pcm)
        tone_history.append((db,z))
        tonal=False
        if len(tone_history)==15:
            ds=[x[0] for x in tone_history];zs=[x[1] for x in tone_history]
            tonal=min(zs)>=8 and max(zs)-min(zs)<=2 and max(ds)-min(ds)<0.8
        loud=db>=threshold_db and not tonal
        if not active:
            pre.append((cursor,pcm))
            onset=onset+1 if loud else 0
            if onset>=4:
                start=pre[0][0]
                active=[x[1] for x in pre];pre.clear()
                voiced=onset;quiet=0
            elif cursor+n-last_idle>=RATE:
                last_idle=cursor+n
                yield (cursor/RATE,(cursor+n)/RATE,b"","idle")
        else:
            active.append(pcm)
            if loud: quiet=0;voiced+=1
            else: quiet+=1
        cursor+=n
        if active:
            length=sum(map(len,active))//2
            if quiet>=18 or length>=limit:
                reason="limit" if length>=limit else "pause"
                data=b"".join(active)
                if voiced>=8 and not (reason=="pause" and tonal and voiced<=15):
                    yield (start/RATE,cursor/RATE,data,reason)
                else:
                    yield (start/RATE,cursor/RATE,b"","idle")
                active=[];onset=0;quiet=0;voiced=0;pre.clear();last_idle=cursor
    if active and voiced>=8:
        yield (start/RATE,cursor/RATE,b"".join(active),"end")
