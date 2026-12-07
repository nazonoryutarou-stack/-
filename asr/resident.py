"""A single resident native recognizer, accessed via private process pipes."""
import os
import select
import struct
import subprocess
import time
from pathlib import Path

DEFAULT_WORKER=Path.home()/".local/share/chollima-asr/bin/sense-worker"

class ResidentSense:
    def __init__(self, cfg, language, threads):
        b=cfg["sensevoice"]
        self.path=Path(os.environ.get("ASR_SENSE_WORKER",str(DEFAULT_WORKER))).expanduser()
        if not self.path.is_file():
            raise RuntimeError("Run bash asr/build-sense-worker.sh first")
        env=os.environ.copy()
        lib=Path(b["bin"]).resolve().parent.parent/"lib"
        env["LD_LIBRARY_PATH"]=str(lib)+(":"+env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
        self.p=subprocess.Popen([str(self.path),b["model"],b["tokens"],language,str(threads)],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0,env=env)
        try:
            if self._reply(90)!="READY":
                raise RuntimeError("Unexpected worker startup reply")
        except BaseException:
            self.close()
            raise

    def _read(self,n,deadline):
        data=bytearray()
        fd=self.p.stdout.fileno()
        while len(data)<n:
            left=deadline-time.monotonic()
            if left<=0 or not select.select([fd],[],[],left)[0]:
                raise TimeoutError("SenseVoice worker response timed out")
            block=os.read(fd,n-len(data))
            if not block:
                raise RuntimeError("SenseVoice worker exited before response")
            data.extend(block)
        return bytes(data)

    def _reply(self,timeout=90):
        deadline=time.monotonic()+timeout
        n=struct.unpack("<I",self._read(4,deadline))[0]
        if n>1048576:
            raise RuntimeError("Invalid worker frame")
        return self._read(n,deadline).decode("utf-8")

    def recognize(self,pcm):
        if not pcm or len(pcm)%2 or len(pcm)>960000:
            raise ValueError("Expected 1 to 480000 PCM16 samples")
        payload=memoryview(struct.pack("<I",len(pcm)//2)+pcm)
        fd=self.p.stdin.fileno()
        deadline=time.monotonic()+90
        while payload:
            left=deadline-time.monotonic()
            if left<=0 or not select.select([],[fd],[],left)[1]:
                raise TimeoutError("SenseVoice worker write timed out")
            n=os.write(fd,payload[:4096])
            if n<=0: raise RuntimeError("Worker pipe closed")
            payload=payload[n:]
        return self._reply()

    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
            try: self.p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        for f in (self.p.stdin,self.p.stdout):
            if f: f.close()

    def __enter__(self): return self
    def __exit__(self,*exc): self.close()
