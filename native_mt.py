"""Local native translation adapter; only a fixed loopback llama.cpp endpoint."""
import json
import re
import unicodedata
from collections import OrderedDict
import threading
import time
import urllib.request
import urllib.error

URL = "http://127.0.0.1:18767/v1/chat/completions"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
LOCK = threading.Lock()
CACHE = OrderedDict()
CACHE_LIMIT = 256
LANGS = {"ko", "en", "zh", "yue", "ja"}
TERMS = {
    "조선로동당": "朝鮮労働党", "로동신문": "労働新聞",
    "김일성": "金日成", "김정일": "金正日", "김정은": "金正恩",
    "조선중앙통신": "朝鮮中央通信", "조선중앙텔레비죤": "朝鮮中央テレビ",
    "최고인민회의": "最高人民会議", "평양": "平壌",
    "조선인민군": "朝鮮人民軍", "조선민주주의인민공화국": "朝鮮民主主義人民共和国",
    "조선로동당중앙위원회": "朝鮮労働党中央委員会",
    "조선노동당": "朝鮮労働党", "로동당": "労働党",
    "최고사령관": "最高司令官", "국무위원회": "国務委員会",
    "만수대": "万寿台", "백두산": "白頭山", "개성": "開城",
    "주체사상": "主体思想", "선군정치": "先軍政治",
}

def payload(text, lang, context=''):
    if not isinstance(lang, str) or lang not in LANGS:
        raise ValueError("Unsupported source language")
    if not isinstance(text, str) or not text.strip() or len(text) > 600:
        raise ValueError("Expected 1..600 characters")
    if not isinstance(context, str) or len(context)>160:
        raise ValueError("Context must be at most 160 characters")
    text = unicodedata.normalize("NFC", " ".join(text.split()))
    compact = re.sub(r"\s+", "", text)
    matched = []
    remaining = compact
    if lang == "ko":
        for a,b in sorted(TERMS.items(), key=lambda pair: -len(pair[0])):
            if a in remaining:
                matched.append(f"{a} translates to {b}")
                remaining = remaining.replace(a, "")
                if len(matched)>=6: break
    prompt = "Translate the following text into Japanese. Output only the translation, without additional explanation.\n\n"
    if matched:
        prompt += "Reference translations:\n" + "\n".join(matched) + "\n\n"
    if context.strip():
        prompt += "[Background Information]\n" + context.strip() + "\n\n[Source Text]\n"
    prompt += text
    return {"model": "chollima-mt", "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2, "top_p": 0.6, "top_k": 20, "repeat_penalty": 1.05,
            "max_tokens": min(384, max(64, len(text)*3+24)), "stream": False,
            "cache_prompt": True}

def translate(text, lang, context=""):
    body = payload(text, lang, context)
    if lang == "ja":
        return {"text": text.strip(), "ms": 0, "backend": "native"}
    if not LOCK.acquire(blocking=False):
        raise RuntimeError("Native translator busy")
    start = time.monotonic()
    try:
        key = (lang, body["messages"][0]["content"])
        if key in CACHE:
            CACHE.move_to_end(key)
            return {"text":CACHE[key], "ms":0, "backend":"native", "cached":True}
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
        result = result.strip()
        # Cache only Korean-source results that pass basic Japanese-script checks.
        if lang == "ko" and re.search(r"[가-힣]", result) is None and re.search(r"[ぁ-ゖァ-ヺ一-龯]", result):
            CACHE[key] = result
            if len(CACHE)>CACHE_LIMIT: CACHE.popitem(last=False)
        return {"text":result,"ms":round((time.monotonic()-start)*1000),
                "backend":"native","cached":False,"timings":data.get("timings",{})}
    finally:
        LOCK.release()
