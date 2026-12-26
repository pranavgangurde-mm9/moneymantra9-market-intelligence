"""Refresh the standalone Indian equity IPO feed using public schedule facts only.
Run from the website root with Python 3.11+. No account, Worker or API key needed.
"""
from datetime import datetime, date, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import time
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

INDEX = 'https://zerodha.com/ipo/'
IST = timezone(timedelta(hours=5, minutes=30))
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
MONTH = r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*'
DAY = r'(\d{1,2})(?:st|nd|rd|th)?'
DATE = DAY + r'[\s/-]+(' + MONTH + r')[\s/-]+(20\d{2})'
SPAN = DAY + r'(?:\s+(' + MONTH + r'))?(?:\s+(20\d{2}))?\s*(?:[-–—]|to)\s*' + DATE
SYMBOL = r'[-A-Z0-9.&_]{1,30}'
MONEY = r'([\d,]+(?:\.\d+)?)'
def require(cond, why):
    if not cond:
        raise ValueError(why)
def spaces(s):
    return ' '.join(s.split())
def number(s):
    return float(s.replace(',', ''))
def valid_link(url):
    return re.fullmatch(r'https://zerodha\.com/ipo/\d+/[a-zA-Z0-9_-]+/?', url)
def fetch(url):
    require(url == INDEX or valid_link(url), 'Unexpected source address')
    req = Request(url, headers={'User-Agent': 'MoneyMantra9-IPO-calendar/1.0 (daily schedule check)', 'Accept': 'text/html'})
    with urlopen(req, timeout=18) as res:
        require(urlparse(res.url).hostname == 'zerodha.com' and res.url.startswith('https://'), 'Unexpected redirect')
        body = res.read(4000001)
        require(500 < len(body) < 4000001, 'Unexpected response size')
        return body.decode('utf-8')
class Page(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.text, self.rows, self.headings = [], [], set()
        self.row = self.title = self.skip = None
        self.section = ''
        self.feed(content)
        self.close()
        self.plain = spaces(' '.join(self.text))
    def handle_starttag(self, tag, attrs):
        if self.skip:
            return
        if tag in ['script','style','svg','noscript','template']:
            self.skip = tag
        if tag in ['h1','h2','h3','h4']:
            self.title = []
        if tag == 'tr':
            self.row = []
            self.href = ''
        if tag == 'a' and self.row is not None:
            link = urljoin(INDEX, dict(attrs).get('href') or '')
            if valid_link(link):
                self.href = link.rstrip("/")
    def handle_data(self, text):
        if self.skip:
            return
        self.text.append(text)
        if self.title is not None:
            self.title.append(text)
        if self.row is not None:
            self.row.append(text)
    def handle_endtag(self, tag):
        if self.skip:
            if self.skip == tag:
                self.skip = None
            return
        if tag in ['h1','h2','h3','h4'] and self.title is not None:
            name = spaces(' '.join(self.title)).lower()
            for section in ['live ipos','upcoming ipos','closed ipos']:
                if name.startswith(section):
                    self.headings.add(section)
                    self.section = section
            self.title = None
        if tag == 'tr' and self.row is not None:
            self.rows.append((self.section, spaces(' '.join(self.row)), self.href))
            self.row = None

def iso(day, month, year):
    return date(int(year), MONTHS.index(month.lower()[:3])+1, int(day)).isoformat()
def period(m):
    d, mon, y, ed, emon, ey = m.groups()
    mon = mon or emon
    y = y or int(ey) - (MONTHS.index(mon.lower()[:3]) > MONTHS.index(emon.lower()[:3]))
    start, end = iso(d,mon,y), iso(ed,emon,ey)
    require(0 <= (date.fromisoformat(end)-date.fromisoformat(start)).days <= 45, 'Check issue dates')
    return start, end
def schedule(body):
    page = Page(body)
    require(len(page.headings)==3, 'IPO calendar headings changed')
    offers = {}
    recent = 0
    for section, text, href in page.rows:
        if section=='closed ipos':
            recent += bool(href)
            continue
        if section not in ['live ipos','upcoming ipos'] or not text:
            continue
        if re.search(r'to be announced|\bTBA\b|\bSSE\b|IPO date|no (live|upcoming) IPO',text,re.I):
            continue
        m = re.search(SPAN,text,re.I)
        if not m and not href and not re.search(r'\b(?:Mainboard|SME)\b',text,re.I):
            continue
        require(m and href, 'Check a scheduled IPO row before replacing the calendar')
        identity = re.search(r'(?<!\S)('+SYMBOL+r')\s+(Mainboard|SME)\s+(.+)$',text[:m.start()].strip(' |'))
        require(identity, 'IPO name or segment changed')
        symbol, segment, name = identity.groups()
        if re.search(r'\b(?:InvIT|REIT|FPO|NCD|ETF)\b',name,re.I):
            continue
        require(len(name)<=130 and symbol not in offers, 'Check duplicate issue or long name')
        start, end = period(m)
        offers[symbol] = dict(symbol=symbol, segment=segment, name=name, opens=start, closes=end, url=href)
    require(recent and len(offers)<=100, 'Cannot confirm schedule structure')
    return offers

def details(offer, content, old):
    text = Page(content).plain
    row = dict(offer)
    for key,label in [('opens','Issue open date'), ('closes','Issue close date'), ('allotment','Allotment finalization'), ('unblocking','Refund initiation'), ('credit','Share credit'), ('listing','Listing date')]:
        hits = [iso(*m.groups()) for m in re.finditer(label+r'[\s:|]*'+DATE,text,re.I)]
        if key in ('opens','closes'):
            require(hits and all(d==offer[key] for d in hits),'Conflicting dates for '+offer['symbol'])
        elif hits:
            require(len(set(hits))==1 and hits[0]>=row['closes'],'Invalid dates for '+offer['symbol'])
            row[key] = hits[0]
    require(all(row.get(k,row.get('listing',''))<=row.get('listing','9999') for k in ('allotment','unblocking','credit')), 'Check post-close dates')
    band = re.search(r'Price range\s*:?\s*₹\s*'+MONEY+r'(?:\s*[-–—]\s*₹?\s*'+MONEY+r')?(?=\s+Lot size)',text,re.I)
    lot = re.search(r'\bLot size\s*:?\s*([\d,]+)',text,re.I)
    if band:
        row['low'],row['high'] = number(band[1]),number(band[2] or band[1])
        require(0<row['low']<=row['high']<1e8,'Check price range')
    if lot:
        row['lot']=int(lot[1].replace(',',''))
        row['minLots']=2 if row['segment']=='SME' else 1
        require(0<row['lot']<1e8,'Check bid lot')
    if old and old.get('url')==row['url'] and old['segment']==row['segment']:
        for key in ('exchange','registrar','sector','document','documentLabel'):
            if old.get(key):
                row[key]=old[key]
        if all(old.get(k)==row.get(k) for k in ('opens','closes','low','high','lot')):
            for key in ('split','crore'):
                if old.get(key):
                    row[key]=old[key]
        for key in ('low','high','lot','listing'):
            require(not old.get(key) or row.get(key),'Lost '+key+' for '+row['symbol'])
    size = re.search(r'Total issue size\s*[|:]?\s*₹?\s*'+MONEY,text,re.I) if re.search(r'Amount\s*\(₹\s*crores\)',text,re.I) else None
    if not size:
        size=re.search(r'entire\s+₹\s*'+MONEY+r'\s+crore IPO',text,re.I)
    if size and 0<number(size[1])<1e8:
        row['crore']=number(size[1])
    return row

def refresh(previous, today, get=fetch, pause=time.sleep):
    require(previous['schema']==1 and previous['checked']<=today, 'Check existing calendar')
    before={i['symbol']:i for i in previous['issues']}
    listed=schedule(get(INDEX))
    rows=[]
    for sym,row in listed.items():
        if row['closes']<today:
            continue
        pause(1)
        rows.append(details(row,get(row['url']),before.get(sym)))
    for sym,row in before.items():
        if any(r['symbol']==sym for r in rows):
            continue
        require(row['closes']<today,'An unexpired offer disappeared. Verify '+sym+' manually.')
        if row.get('listing','')>=today:
            rows.append(row)
    return {'schema':1,'checked':today,'issues':sorted(rows,key=lambda r:(r['opens'],r['segment'],r['name']))}
if __name__=='__main__':
    path=Path('ipo-calendar.json')
    data=refresh(json.loads(path.read_text(encoding='utf-8')),datetime.now(IST).date().isoformat())
    output=json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    tmp=path.with_suffix('.tmp')
    tmp.write_text(output,encoding='utf-8')
    tmp.replace(path)
    print('Calendar checked',data['checked'],'with',len(data['issues']),'entries.')
