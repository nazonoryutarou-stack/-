"""Local native translation adapter; only a fixed loopback llama.cpp endpoint."""
import json
import threading
import time
import urllib.request
import urllib.error

URL = "http://127.0.0.1:18767/v1/chat/completions"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
LOCK = threading.Lock()
LANGS = {"ko", "en", "zh", "yue", "ja"}
TERMS = {
    "조선로동당": "朝鮮労働党", "로동신문": "労働新聞",
    "김일성": "金日成", "김정일": "金正日", "김정은": "金正恩",
    "조선중앙통신": "朝鮮中央通信", "조선중앙텔레비죤": "朝鮮中央テレビ",
    "최고인민회의": "最高人民会議", "평양": "平壌",
    "주체": "主体", "선군": "先軍",
}

def payload(text, lang):
    if not isinstance(lang, str) or lang not in LANGS:
        raise ValueError("Unsupported source language")
    if not isinstance(text, str) or not text.strip() or len(text) > 600:
        raise ValueError("Expected 1..600 characters")
    text = text.strip()
    terms = [f"{a}: {b}" for a,b in TERMS.items() if lang == "ko" and a in text.replace(" ", "")]
    prompt = ("Use these translations when relevant: " + "; ".join(terms) + "\n" if terms else "")
    prompt += "Translate the text into Japanese. Output only the translation; do not add facts or explanations.\n\n" + text
    return {"model": "chollima-mt", "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2, "top_p": 0.6, "top_k": 20, "repeat_penalty": 1.05,
            "max_tokens": min(384, max(48, len(text)*3+20)), "stream": False}

def translate(text, lang):
    body = payload(text, lang)
    if lang == "ja":
        return {"text": text.strip(), "ms": 0, "backend": "native"}
    if not LOCK.acquire(blocking=False):
        raise RuntimeError("Native translator busy")
    start = time.monotonic()
    try:
        req = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type":"application/json"})
        try:
            with OPENER.open(req, timeout=35) as res:
                data = json.loads(res.read(1024*1024))
        except (OSError, urllib.error.URLError) as e:
            raise RuntimeError("Native translator unavailable; run bash mt/start.sh: " + str(e)[:160]) from e
        choice = data["choices"][0]
        result = choice["message"]["content"]
        if choice.get("finish_reason") == "length":
            raise RuntimeError("Native translation truncated")
        if not isinstance(result,str) or not result.strip():
            raise RuntimeError("Native translator returned no text")
        return {"text":result.strip(),"ms":round((time.monotonic()-start)*1000),
                "backend":"native","timings":data.get("timings",{})}
    finally:
        LOCK.release()
