"""Private local QNN bridge client. No microphone, no remote network."""
import os
import socket
import struct
from pathlib import Path

TOKEN=Path.home()/".local/share/chollima-asr/npu-bridge/bridge.key"
LANGS=("auto","ko","ja","en","zh","yue")

class QnnSense:
    def __init__(self,cfg,language,threads):
        key=TOKEN.read_bytes()
        if len(key)!=32: raise ValueError("Invalid bridge key")
        self.sock=socket.create_connection(("127.0.0.1",18766),timeout=3)
        self.sock.settimeout(120)
        try:
            self.sock.sendall(b"CHA1"+key+bytes([LANGS.index(language)]))
            if self._reply()!="READY": raise RuntimeError("QNN bridge did not initialize")
        except BaseException:
            self.close()
            raise
    def _read(self,n):
        result=bytearray()
        while len(result)<n:
            b=self.sock.recv(n-len(result))
            if not b: raise RuntimeError("QNN bridge disconnected; inspect Android app")
            result.extend(b)
        return bytes(result)
    def _reply(self):
        size=struct.unpack(">I",self._read(4))[0]
        if size>1048576: raise RuntimeError("Invalid QNN response")
        return self._read(size).decode("utf-8")
    def recognize(self,pcm):
        if not 0<len(pcm)<=160000 or len(pcm)%2: raise ValueError("QNN model accepts at most 5 seconds PCM16")
        self.sock.sendall(struct.pack(">I",len(pcm))+pcm)
        return self._reply()
    def close(self):
        try: self.sock.sendall(b"\0\0\0\0")
        except OSError: pass
        self.sock.close()
    def __enter__(self):return self
    def __exit__(self,*exc):self.close()
