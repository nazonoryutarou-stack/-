"""Read publicly posted KCTV broadcast records. No authenticated API access."""
import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from time import monotonic
from threading import Lock

BASE = 'https://nkinfo.unikorea.go.kr/nkp/tvPrgr/'
SOURCE = '韓国統一部・北朝鮮情報ポータル'
MAX_BYTES = 3 * 1024 * 1024
CACHE = {}
LOCK = Lock()

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.text = []
        self.row = None
        self.cell = None
        self.ignore = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.ignore += 1
        if self.ignore:
            return
        if tag == 'tr':
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []
        elif tag == 'br' and self.cell is not None:
            self.cell.append(' ')

    def handle_data(self, data):
        if self.ignore:
            return
        self.text.append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.ignore = max(0, self.ignore - 1)
            return
        if self.ignore:
            return
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None
            self.cell = None

def parse_record(html, day):
    d = date.fromisoformat(day)
    p = Tables()
    p.feed(html)
    text = ' '.join(p.text)
    pattern = r'(?<!\d)' + str(d.year) + r'\s*년\s*0?' + str(d.month) + r'\s*월\s*0?' + str(d.day) + r'\s*일'
    if not re.search(pattern, text):
        raise ValueError('選択日の記録を確認できません')
    rows = []
    seen = set()
    for cells in p.rows:
        if len(cells) != 2:
            continue
        time, title = cells
        m = re.fullmatch(r'([01]?\d|2[0-3]):([0-5]\d)', time.strip())
        if not m or not title:
            continue
        time = m[1].zfill(2) + ':' + m[2]
        item = (time, title[:1000])
        if item not in seen:
            rows.append({'time': item[0], 'title': item[1]})
            seen.add(item)
    if not rows:
        raise ValueError('この日の放送記録は未掲載、または表形式が変わりました')
    return sorted(rows, key=lambda r: r['time'])

def read_page(url):
    req = Request(url, headers={'User-Agent':'Chollima/0.9 (personal broadcast guide)', 'Accept':'text/html', 'Accept-Language':'ko-KR,ko;q=0.9'})
    with urlopen(req, timeout=10) as r:
        if not r.geturl().startswith(BASE):
            raise ValueError('公開記録以外への転送')
        body = r.read(MAX_BYTES+1)
        if len(body) > MAX_BYTES:
            raise ValueError('応答サイズ上限')
        encoding = r.headers.get_content_charset() or 'utf-8'
        return body.decode(encoding, errors='replace')

def cached(key, fn):
    with LOCK:
        hit = CACHE.get(key)
    if hit and monotonic()-hit[0] < 600:
        return hit[1]
    result = fn()
    with LOCK:
        if len(CACHE) >= 64:
            CACHE.pop(next(iter(CACHE)))
        CACHE[key] = (monotonic(), result)
    return result

def get_record(day):
    d = date.fromisoformat(day)
    if d.isoformat() != day:
        raise ValueError('日付形式が不正です')
    url = BASE+'view.do?'+urlencode({'brdcstYmd':d.strftime('%Y%m%d'),'menuId':'NK_TVPRGR'})
    return cached(day, lambda: {'date':day,'source':SOURCE,'url':url,'rows':parse_record(read_page(url),day)})

def latest():
    url = BASE+'list.do?menuId=NK_TVPRGR'
    def load():
        p = Tables()
        p.feed(read_page(url))
        for row in p.rows:
            if len(row) < 4 or not row[0].strip().isdigit():
                continue
            m = re.match(r'^(\d{4})\.(\d{2})\.(\d{2})\.', row[1])
            if m:
                d = date(*map(int,m.groups())).isoformat()
                return {'date':d,'source':SOURCE,'url':url}
        raise ValueError('公開日を確認できません')
    return cached('latest',load)
