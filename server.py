import base64, concurrent.futures, hashlib, hmac, ipaddress, json, os, re, secrets, socket, urllib.request, urllib.parse, urllib.error, wave, math, struct, io
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import guide
import live_asr
import native_mt
ROOT=Path(__file__).resolve().parent
SOURCES={
'kctv':['https://stream.intchoson.com/kctv/index.m3u8','https://tv.intchoson.com/kctv/main_stream.m3u8','https://live.koryocdn.org/kctv/video.m3u8'],
'kcbs':['https://stream.intchoson.com/kcbs/index.m3u8','https://stream.intchoson.com/kcbs/main_stream.m3u8'],
'vok':['https://stream.intchoson.com/vok/index.m3u8','https://stream.intchoson.com/vok/main_stream.m3u8'],
'pyfm':['https://live.koryocdn.org/pyfm/index.m3u8'],
'kcbs3':['https://live.koryocdn.org/kcbs2/index.m3u8'],
'nhkw':['https://media-osa.hls.nhkworld.jp/hls/w/live/master.m3u8'],
'hlstest':['https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8']}
KEY=secrets.token_bytes(32)
def validate(url):
    u=urllib.parse.urlsplit(url)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password: raise ValueError('Invalid URL')
    if u.port not in (None,80,443): raise ValueError('Unsupported port')
    for addr in socket.getaddrinfo(u.hostname,u.port or (443 if u.scheme=='https' else 80),type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(addr[4][0]).is_global: raise ValueError('Non-public address')
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        validate(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}),Redirect())
def fetch(url, timeout=7, range_header=None):
    validate(url)
    headers={'User-Agent':'WorldReceiver/0.2','Accept':'*/*','Accept-Encoding':'identity'}
    if range_header: headers['Range']=range_header
    return OPENER.open(urllib.request.Request(url,headers=headers),timeout=timeout)
def route(url):
    b=base64.urlsafe_b64encode(url.encode()).decode().rstrip('=')
    return '/media/'+b+'.'+hmac.new(KEY,b.encode(),hashlib.sha256).hexdigest()
def decode(token):
    b,s=token.rsplit('.',1)
    if not hmac.compare_digest(s,hmac.new(KEY,b.encode(),hashlib.sha256).hexdigest()): raise ValueError('Invalid token')
    return base64.urlsafe_b64decode(b+'='*(-len(b)%4)).decode()
def rewrite(data,url):
    lines=[]
    for line in data.splitlines():
        if line.startswith('#'):
            line=re.sub(r'URI="([^"]+)"',lambda m:'URI="'+route(urllib.parse.urljoin(url,m[1]))+'"',line)
        elif line.strip(): line=route(urllib.parse.urljoin(url,line.strip()))
        lines.append(line)
    return ('\n'.join(lines)+'\n').encode()
def probe(url):
    try:
        with fetch(url,5) as r:
            data=r.read(1024*1024).decode('utf-8-sig'); actual=r.geturl()
        if not data.startswith('#EXTM3U'): raise ValueError('HLSではない応答')
        lines=[x.strip() for x in data.splitlines() if x.strip() and not x.startswith('#')]
        if not lines: raise ValueError('プレイリストが空')
        master='#EXT-X-STREAM-INF' in data
        if master:
            with fetch(urllib.parse.urljoin(actual,lines[0]),5) as r:
                data=r.read(1024*1024).decode('utf-8-sig'); actual=r.geturl()
            if not data.startswith('#EXTM3U'): raise ValueError('子プレイリストが不正')
            lines=[x.strip() for x in data.splitlines() if x.strip() and not x.startswith('#')]
            if not lines: raise ValueError('映像・音声データなし')
        with fetch(urllib.parse.urljoin(actual,lines[-1]),5) as r:
            if not r.read(64): raise ValueError('データが空')
            if 'text/html' in r.headers.get('Content-Type',''): raise ValueError('メディアではない応答')
        return {'url':url,'ok':True,'detail':'プレイリスト・メディア取得成功'}
    except Exception as e: return {'url':url,'ok':False,'detail':str(e)[:240]}
def tone():
    out=io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setparams((1,2,16000,0,'NONE','not compressed'))
        w.writeframes(b''.join(struct.pack('<h',int(7000*math.sin(2*math.pi*440*i/16000))) for i in range(16000)))
    return out.getvalue()
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT),**kw)
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        u=urllib.parse.urlsplit(self.path)
        if u.path in ('/','/index.html','/translation-worker.js') and urllib.parse.parse_qs(u.query).get('fast')==['1']:
            self.send_header('Cross-Origin-Opener-Policy','same-origin')
            self.send_header('Cross-Origin-Embedder-Policy','credentialless')
        super().end_headers()
    def reply(self,data,ctype='application/json; charset=utf-8',status=200):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        path=urllib.parse.urlsplit(self.path).path
        if path not in ("/api/asr/start","/api/asr/stop","/api/mt/translate"):
            return self.reply({"error":"not found"},status=404)
        if self.headers.get("Origin")!="http://127.0.0.1:18765" or self.headers.get("Host")!="127.0.0.1:18765":
            return self.reply({"error":"local origin required"},status=403)
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=4096 or self.headers.get_content_type()!="application/json":
                raise ValueError("Invalid request body")
            body=json.loads(self.rfile.read(size))
            if not isinstance(body,dict): raise ValueError("Invalid JSON")
            if path=="/api/mt/translate":
                return self.reply(native_mt.translate(body.get("text"),body.get("lang"),body.get("context","")))
            if path.endswith("/stop"):
                return self.reply(live_asr.stop(str(body.get("id",""))))
            station=body.get("station")
            url=body.get("url")
            if not isinstance(station,str) or url not in SOURCES.get(station,[]):
                raise ValueError("Only known broadcast sources are supported")
            return self.reply(live_asr.start(station,url,body.get("lang","ko"),body.get("engine","cpu")))
        except (ValueError,TypeError) as e:
            return self.reply({"error":str(e)[:240]},status=400)
        except Exception as e:
            return self.reply({"error":str(e)[:240]},status=500)
    def do_GET(self):
        path=urllib.parse.urlsplit(self.path).path
        try:
            if path=='/api/version': return self.reply({'version':'0.10','live_asr':True})
            if path=='/api/asr/status':
                q=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                try: return self.reply(live_asr.get(q.get("id",[""])[0],int(q.get("after",["0"])[0])))
                except ValueError as e: return self.reply({"error":str(e)},status=400)
            if path=='/api/guide-latest':
                return self.reply(guide.latest())
            if path.startswith('/api/guide/'):
                day=path.rsplit('/',1)[-1]
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day): return self.reply({'error':'日付形式が不正'},status=400)
                return self.reply(guide.get_record(day))
            if path=='/api/tone.wav': return self.reply(tone(),'audio/wav')
            if path.startswith('/api/probe/'):
                urls=SOURCES.get(path.split('/')[-1]);
                if not urls: return self.reply({'error':'unknown station'},status=404)
                with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(probe,urls))
                for r in results:
                    if r['ok']: r['play']=route(r['url'])
                return self.reply({'results':results})
            if path.startswith('/media/'):
                url=decode(path.split('/')[-1]); rg=self.headers.get('Range')
                with fetch(url,10,rg) as r:
                    ct=r.headers.get('Content-Type','application/octet-stream'); actual=r.geturl()
                    if '.m3u8' in urllib.parse.urlsplit(actual).path.lower() or 'mpegurl' in ct.lower():
                        data=r.read(2*1024*1024).decode('utf-8-sig')
                        if not data.startswith('#EXTM3U'): raise ValueError('Invalid HLS manifest')
                        return self.reply(rewrite(data,actual),'application/vnd.apple.mpegurl')
                    self.send_response(r.status); self.send_header('Content-Type',ct)
                    for h in ('Content-Length','Content-Range','Accept-Ranges'):
                        if r.headers.get(h): self.send_header(h,r.headers[h])
                    self.end_headers()
                    while True:
                        chunk=r.read(65536)
                        if not chunk: break
                        self.wfile.write(chunk)
                    return
            if path.startswith('/.git') or path in ('/server.log','/server.pid','/.env'): return self.reply({'error':'not found'},status=404)
            return super().do_GET()
        except (BrokenPipeError,ConnectionResetError): return
        except Exception as e:
            try: self.reply({'error':str(e)[:240]},status=502)
            except (BrokenPipeError,ConnectionResetError): pass
if __name__=='__main__':
    ThreadingHTTPServer(('127.0.0.1',18765),Handler).serve_forever()
