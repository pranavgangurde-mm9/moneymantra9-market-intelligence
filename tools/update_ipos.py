"""Maintain the public equity IPO calendar (mainboard and SME), with provenance.
Dates from the public broker schedule, draft filings from SEBI, and change
notices from the exchange circular index. No paid feed, account or scraping
of private data. Missing/failed sources never certify an offer as open.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
from lxml import html
import json, re, sys

INDEX = 'https://zerodha.com/ipo/'
SEBI = 'https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=3&smid=10&ssid=15'
BSE = 'https://tbtflow.com/circulars/bse'
NSE = 'https://tbtflow.com/circulars/nse'
NSE_CURRENT = 'https://www.nseindia.in/api/ipo-current-issue'
NSE_UPCOMING = 'https://www.nseindia.in/api/ipo-upcoming-issue'
SOURCES = {'schedule':('Zerodha schedule',INDEX),'filings':('SEBI draft filings',SEBI),
           'bseNotices':('BSE notice index (TBTflow)',BSE),'nseNotices':('NSE notice index (TBTflow)',NSE),
           'nseIssues':('NSE direct issue feed',NSE_CURRENT)}
HOSTS = {'zerodha.com','www.sebi.gov.in','www.nseindia.in','tbtflow.com'}
NOTICE_HOSTS = {'www.bseindia.com','bseindia.com','nsearchives.nseindia.in','nsearchives.nseindia.com','www.nseindia.in','www.nseindia.com'}
IST = timezone(timedelta(hours=5,minutes=30))
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
MONTH = r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*'
DAY = r'(\d{1,2})(?:st|nd|rd|th)?'
DATE = DAY + r'[\s/-]+(' + MONTH + r')[\s/-]+(20\d{2})'
SPAN = DAY + r'(?:\s+(' + MONTH + r'))?(?:\s+(20\d{2}))?\s*(?:[-–—]|to)\s*' + DATE
MONEY = r'([\d,]+(?:\.\d+)?)'
SYM = r'[-A-Z0-9.&_]{1,30}'
EXCLUDE = re.compile(r'\b(?:InvIT|REIT|FPO|NCD|ETF|SSE)\b',re.I)

def require(cond,why):
    if not cond: raise ValueError(why)
def clean(s): return ' '.join(s.split())
def txt(el): return clean(el.text_content())
def iso(d,m,y): return date(int(y),MONTHS.index(m.lower()[:3])+1,int(d)).isoformat()
def day(s):
    s=clean(s)
    if re.fullmatch(r'20\d\d-\d\d-\d\d',s): return date.fromisoformat(s).isoformat()
    m=re.search(DATE,s,re.I)
    if m: return iso(*m.groups())
    m=re.search(r'('+MONTH+r')\s+(\d{1,2}),?\s+(20\d{2})',s,re.I)
    if m: return iso(m[2],m[1],m[3])
    return None
def period(s):
    m=re.search(SPAN,s,re.I)
    require(m,'Invalid issue date range '+s[:100])
    d,mo,y,ed,em,ey=m.groups();mo=mo or em
    y=y or int(ey)-(MONTHS.index(mo.lower()[:3])>MONTHS.index(em.lower()[:3]))
    start,end=iso(d,mo,y),iso(ed,em,ey)
    require(0<=(date.fromisoformat(end)-date.fromisoformat(start)).days<=45,'Issue dates out of range')
    return start,end
def number(s): return float(s.replace(',',''))
def valid_url(url,hosts):
    u=urlparse(url)
    return u.scheme=='https' and u.hostname in hosts and not u.username and not u.password and u.port in (None,443)
def fetch(url):
    require(valid_url(url,HOSTS),'Unexpected request URL')
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; MM9-IPO-Calendar/2.0; public schedule monitoring)','Accept':'text/html,application/json','Accept-Encoding':'identity'})
    with urlopen(req,timeout=14) as res:
        require(valid_url(res.url,HOSTS),'Unexpected redirect')
        b=res.read(5000001);require(2<=len(b)<=5000000,'Unexpected source response size')
        return b.decode('utf-8','replace')
def document(s):
    require(len(s)>100,'Empty source')
    return html.fromstring(s)
def norm(s):
    s=re.sub(r'\b(?:private|pvt|limited|ltd|incorporated|inc)\b',' ',s.lower())
    s=re.sub(r'\b(?:and)\b',' ',s)
    key=re.sub(r'[^a-z0-9]','',s)
    aliases={'acko':'ackotechnologyservices','phonepe':'phonepe','razorpay':'razorpaysoftware',
             'nlcindia':'nlcindia renewables'.replace(' ',''),'nlcindia renewables'.replace(' ',''):'nlcindiarenewables',
             'boat':'imaginemarketing',
             'kukumebigolabs':'mebigolabs','eco fuelsystemsindia'.replace(' ',''):'ecofuelsystemsindia',
             'shriramfoodindustries':'shriramfoodindustry'}
    return aliases.get(key,key)
def ident(row):
    return norm(row['name'])
def related(a,b):
    return ident(a)==ident(b) or (a.get('url')==b.get('url') and a.get('url','').startswith(INDEX) and a['url']!=INDEX)
def code_for(name):return 'DRHP_'+sha256(norm(name).encode()).hexdigest()[:12].upper()
def price(s):
    m=re.search(r'₹\s*'+MONEY+r'(?:\s*[-–—]\s*₹?\s*'+MONEY+r')?',s)
    if not m:return {}
    lo,hi=number(m[1]),number(m[2] or m[1]);require(0<lo<=hi<=1e8,'Bad price')
    return {'low':lo,'high':hi}
def schedule(body,today):
    root=document(body); rows=[];sections=set();closed_count=0
    for h in root.xpath('//h2'):
        section=txt(h).lower()
        if section not in ('live ipos','upcoming ipos','closed ipos'):continue
        require(section not in sections,'Repeated schedule heading')
        sections.add(section)
        tables=h.xpath('following::table[1]');require(tables,'Missing schedule table')
        table=tables[0]
        for tr in table.xpath('.//tr[td]'):
            cells=tr.xpath('./td')
            if len(cells)<5:raise ValueError('Unexpected schedule columns')
            nm=txt(cells[1]); sym=re.fullmatch(r'('+SYM+r')\s+(Mainboard|SME|SSE)\s+(.+)',nm)
            require(sym,'Issue identity changed: '+nm[:100])
            symbol,segment,name=sym.groups()
            if segment=='SSE' or EXCLUDE.search(name):continue
            links=cells[1].xpath('.//a/@href')
            require(links,'Missing issue link')
            url=urljoin(INDEX,links[0]);require(re.fullmatch(r'https://zerodha\.com/ipo/\d+/[a-zA-Z0-9_-]+/?',url),'Unexpected issue link')
            row={'symbol':symbol,'segment':segment,'name':name,'url':url.rstrip('/'),'seen':today,'origin':'Zerodha schedule'}
            date_text=txt(cells[2])
            if re.search(r'to be announced|\bTBA\b',date_text,re.I):
                require(section!='closed ipos','Unexpected undated closed issue')
                row.update(status='pipeline',note='Broker watch list; subscription dates unannounced.')
            else:
                row['opens'],row['closes']=period(date_text)
                listing=day(txt(cells[3]))
                if listing:
                    require(listing>=row['closes'],'Listing before bidding closes')
                    row['listing']=listing
                row.update(price(txt(cells[4])))
                gain=re.search(r'Listing gain\s*([+-]?\d+(?:\.\d+)?)\s*%',txt(cells[4]),re.I)
                if gain and listing and listing<=today and section=='closed ipos':
                    row['listingGain']=float(gain[1])
                if section=='closed ipos':
                    closed_count+=1
                    # A broker can put newly closed issues here before their listing.
                    require(row['closes']<=today,'Future bidding row in closed table')
                    row['biddingClosed']=True
            require(not any(related(row,r) for r in rows),'Duplicate issue: '+name)
            rows.append(row)
    require(len(sections)==3 and closed_count>0 and len(rows)<=180,'Incomplete schedule response')
    return rows

def details(row,body):
    root=document(body)
    # Ignore embedded scripts, styling and hidden sort fields.
    for el in root.xpath('//script|//style|//noscript|//svg'):el.drop_tree()
    text=txt(root)
    found=dict(row)
    for key,label in [('opens','Issue open date'),('closes','Issue close date'),('listing','Listing date'),('allotment','Allotment finalization'),('unblocking','Refund initiation'),('credit','Share credit')]:
        hits=[iso(*m.groups()) for m in re.finditer(label+r'[\s:|]*'+DATE,text,re.I)]
        if key in ('opens','closes'):
            require(hits and set(hits)=={row[key]},'Schedule and detail dates disagree for '+row['name'])
        elif hits:
            require(len(set(hits))==1 and hits[0]>=row['closes'],'Conflicting '+key)
            require(key!='listing' or not row.get(key) or row[key]==hits[0],'Conflicting listing dates')
            found[key]=hits[0]
    require(all(found.get(k,found.get('listing',''))<=found.get('listing','9999') for k in ('allotment','unblocking','credit')),'Conflicting milestone dates')
    band=re.search(r'Price range\s*:?\s*₹\s*'+MONEY+r'(?:\s*[-–—]\s*₹?\s*'+MONEY+r')?(?=\s+Lot size)',text,re.I)
    if band:
        terms={'low':number(band[1]),'high':number(band[2] or band[1])}
        require(not row.get('high') or all(row[k]==v for k,v in terms.items()),'Conflicting price band')
        require(0<terms['low']<=terms['high']<=1e8,'Invalid detail price')
        found.update(terms)
    lot=re.search(r'\bLot size\s*:?\s*([\d,]+)',text,re.I)
    if lot:
        found['lot']=int(lot[1].replace(',',''));require(0<found['lot']<=1e8,'Invalid lot')
        found['minLots']=2 if row['segment']=='SME' else 1
    found['detailChecked']=row['seen']
    return found

def filings(body,today):
    root=document(body);rows=[];total=0
    for tr in root.xpath('//tr[td]'):
        cells=tr.xpath('./td')
        if len(cells)<2:continue
        filed=day(txt(cells[0]))
        if not filed:continue
        links=cells[1].xpath('.//a[contains(@href,"/filings/public-issues/")]')
        if not links:continue
        total+=1
        a=links[0];label=txt(a);url=urljoin(SEBI,a.get('href'))
        if not valid_url(url,{'www.sebi.gov.in'}) or filed>today:continue
        # SEBI's section is specifically draft offer documents. Ignore unrelated
        # trust/debt/rights/FPO filings, and do not infer observation/approval.
        m=re.match(r'^(.+?)\s*[-–—_ ]*\s*(?:Addendum|Corrigendum|Updated Draft|Draft Red Herring|U?DRHP)\b',label,re.I)
        if not m or EXCLUDE.search(label) or re.search(r'\b(?:rights issue|debt|non.convertible)\b',label,re.I):continue
        name=m[1].strip(' -–—_')
        if len(name)<4 or len(name)>130:continue
        if any(ident(r)==norm(name) for r in rows):continue
        rows.append(dict(symbol=code_for(name),name=name,segment='Pending',status='pipeline',url=url,document=url,documentLabel='SEBI draft filing',filing=filed,seen=today,origin='SEBI draft filings',note='Draft filing or update published; subscription dates unannounced.'))
    require(total>=1 and rows,'Draft filing list missing or changed')
    return rows

def notices(body,exchange,today):
    root=document(body); rows=[]; sections=0
    for group in root.xpath('//ul[@class="cl"]'):
        head=group.getprevious()
        if head is None or head.tag!='h3':continue
        d=day(head.text or '')
        if not d or d>today:continue
        sections+=1
        for li in group.xpath('./li'):
            heads=li.xpath('.//p[@class="cr-h"]');links=li.xpath('.//p[@class="cr-ref"]/a/@href')
            if not heads or not links:continue
            title=txt(heads[0]);url=links[0]
            if not valid_url(url,NOTICE_HOSTS):continue
            # Only named offer-level announcements; ignore bid cancellations,
            # market-making changes and generic notices.
            m=re.match(r'^(Postponement|Withdrawal|Cancellation|Revision|Extension|Rescheduling)\s+of\s+(?:the\s+)?(?:the\s+)?(?:SME\s+)?(?:IPO|initial public (?:offer|offering))(?:\s+(?:issue|dates?|period|schedule))?\s+(?:of|for)\s+(.+)$',title,re.I)
            if not m:continue
            kind,name=m.groups();name=name.strip(' .–-')
            if len(name)<4 or len(name)>130 or EXCLUDE.search(name):continue
            status={'postponement':'postponed','withdrawal':'withdrawn','cancellation':'withdrawn'}.get(kind.lower(),'review')
            rows.append({'name':name,'status':status,'noticeDate':d,'noticeUrl':url,'noticeTitle':title[:220],'noticeExchange':exchange})
    require(sections>0,'Notice index missing')
    return rows

def nse_issues(body,today,section):
    data=json.loads(body);require(isinstance(data,list),'NSE direct issue feed invalid')
    rows=[]
    for x in data:
        require(isinstance(x,dict),'Invalid NSE issue row')
        kind=str(x.get('issueType') or x.get('series') or '').upper()
        if re.search(r'\b(?:FPO|NCD|REIT|INVIT|SSE|RIGHTS)\b',kind):continue
        name=x.get('companyName') or x.get('name');symbol=x.get('symbol')
        if not name or not symbol or not re.fullmatch(SYM,symbol):continue
        s=day(str(x.get('issueStartDate','')));e=day(str(x.get('issueEndDate','')))
        if not s or not e or s>e or EXCLUDE.search(name):continue
        # Exchange cross-check only: unclassified products never create new IPOs.
        segment_raw=str(x.get('series') or x.get('segment') or '').upper()
        seg='SME' if 'SME' in segment_raw else 'Mainboard' if segment_raw in ('EQ','MAINBOARD') else None
        item=dict(name=name,symbol=symbol,opens=s,closes=e,section=section)
        if kind.strip()=='IPO' and seg:item['segment']=seg
        rows.append(item)
    require(not data or rows,'NSE direct issue structure unknown')
    return rows

def strip_schedule(r):
    return {k:v for k,v in r.items() if k not in ('opens','closes','allotment','unblocking','credit','listing','listingGain','biddingClosed','low','high','lot','minLots','detailChecked','exchangeConfirmed')}
def old_match(row,previous):
    return next((r for r in previous if related(r,row) or r.get('symbol')==row.get('symbol') and row.get('url')==r.get('url')),None)
def merge_terms(row,old):
    if not old:return row
    for k in ('exchange','registrar','sector','document','documentLabel','filing'):
        if old.get(k) and not row.get(k):row[k]=old[k]
    if all(row.get(k)==old.get(k) for k in ('opens','closes','low','high')) and row.get('opens') and (not row.get('listing') or not old.get('listing') or row['listing']==old['listing']):
        for k in ('lot','minLots','allotment','unblocking','credit','listing','crore','split','detailChecked','listingGain','resolvedNoticeUrl','resolvedNoticeDate'):
            if k not in row and k in old:row[k]=old[k]
    return row
def cancelled(row,notice,previous,today):
    # Preserve the previous timetable for audit but never expose it as active.
    d=strip_schedule(row); original=previous or row
    d.update({k:notice[k] for k in ('noticeDate','noticeUrl','noticeTitle','noticeExchange','status') if k in notice})
    d.update(status=notice['status'],note='Exchange notice supersedes prior dates. Await a confirmed revised schedule.',seen=today)
    for a,b in [('opens','priorOpens'),('closes','priorCloses')]:
        if original.get(a) or original.get(b):d[b]=original.get(a) or original[b]
    return d
def refresh(previous,today,now,get=fetch):
    old=previous.get('issues',[])+previous.get('pipeline',[])
    statuses={}
    def attempt(key,fn):
        title,url=SOURCES[key]
        try:
            v=fn()
            statuses[key]={'state':'ok','label':title,'url':url,'checkedAt':now}
            return v
        except Exception as exc:
            statuses[key]={'state':'unavailable','label':title,'url':url,'checkedAt':now}
            print(key,'unavailable:',str(exc)[:170],file=sys.stderr)
            return None
    # Small bounded pool: independent sources, with failure isolation.
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs={
          'schedule':pool.submit(attempt,'schedule',lambda:schedule(get(INDEX),today)),
          'filings':pool.submit(attempt,'filings',lambda:filings(get(SEBI),today)),
          'bseNotices':pool.submit(attempt,'bseNotices',lambda:notices(get(BSE),'BSE',today)),
          'nseNotices':pool.submit(attempt,'nseNotices',lambda:notices(get(NSE),'NSE',today)),
          'nseIssues':pool.submit(attempt,'nseIssues',lambda:nse_issues(get(NSE_CURRENT),today,'open')+nse_issues(get(NSE_UPCOMING),today,'upcoming'))}
        result={k:j.result() for k,j in jobs.items()}
    feed=result['schedule'];drafts=result['filings'] or [];circulars=(result['bseNotices'] or [])+(result['nseNotices'] or [])
    exchange=result['nseIssues'] or []
    # Broker identity is stable by detail URL, even before exchange symbol changes.
    items=[];pending=[]
    if feed is not None:
        dated=[r for r in feed if r.get('opens')]
        # Detail lookups for active, future and not-yet-listed issues.
        # Per-row failures leave dates/prices qualified and lot unknown or preserved.
        def enrich(r):
            prev=old_match(r,old)
            r=merge_terms(r,prev)
            if r['closes']>=today or r.get('listing','')>=today:
                try:
                    r=details(r,get(r['url'].rstrip('/')+'/'))
                except ValueError as exc:
                    if 'conflict' in str(exc).lower() or 'disagree' in str(exc).lower():
                        r['status']='review';r['note']='Schedule and detail terms conflict. Verify the exchange notice.'
                    else:
                        r['detailUnavailable']=True
                    print('detail',r['symbol'],str(exc)[:120],file=sys.stderr)
                except Exception as exc:
                    r['detailUnavailable']=True
                    print('detail',r['symbol'],str(exc)[:120],file=sys.stderr)
            if any((x['symbol']==r['symbol'] or related(x,r)) and (x['opens'],x['closes'])==(r['opens'],r['closes']) for x in exchange):
                r['exchangeConfirmed']=True
            elif any((x['symbol']==r['symbol'] or related(x,r)) and (x['opens'],x['closes'])!=(r['opens'],r['closes']) for x in exchange):
                r['status']='review';r['note']='NSE dates differ from the broker schedule. Check the exchange.'
            return r
        with ThreadPoolExecutor(max_workers=4) as pool:dated=list(pool.map(enrich,dated))
        for r in dated:
            if r.get('status')=='review':
                p=strip_schedule(r);p.update(priorOpens=r['opens'],priorCloses=r['closes']);pending.append(p)
            else:items.append(r)
        for r in feed:
            if r.get('status')=='pipeline':pending.append(merge_terms(r,old_match(r,old)))
        # Never interpret a disappeared, unexpired issue as open, or claim it
        # is postponed without a sourced notice.
        for r in old:
            if any(related(r,x) for x in items+pending):continue
            if r.get('opens') and r['closes']>=today:
                p=strip_schedule(r);p.update(status='review',priorOpens=r['opens'],priorCloses=r['closes'],note='No longer in current source; confirm revised dates with the exchange.')
                pending.append(p)
            elif r.get('opens') and (date.fromisoformat(today)-date.fromisoformat(r.get('listing',r['closes']))).days<=90:
                items.append(r)
            elif r.get('status') and (r.get('status') in ('postponed','withdrawn','review') or r.get('filing')) and (date.fromisoformat(today)-date.fromisoformat(r.get('seen',previous['checked']))).days<=180:
                pending.append(r)
    else:
        # Still apply fresh draft/notice evidence, without advancing schedule date.
        items=[dict(r) for r in previous.get('issues',[])]
        pending=[dict(r) for r in previous.get('pipeline',[])]
    # Direct exchange data can reveal a dated IPO not yet in the broker
    # list; only explicitly typed equity IPO records qualify.
    for x in exchange:
        if not x.get('segment') or x['closes']<today or any(related(x,r) or r['symbol']==x['symbol'] for r in items+pending):continue
        items.append(dict(name=x['name'],symbol=x['symbol'],segment=x['segment'],opens=x['opens'],closes=x['closes'],seen=today,exchange='NSE',exchangeConfirmed=True,url='https://www.nseindia.in/market-data/all-upcoming-issues-ipo',origin='NSE direct issue feed'))
    for d in drafts:
        matches=[r for r in items+pending if related(r,d)]
        if matches:
            for r in matches:
                if r.get('filing','')<=d['filing']:
                    r.update({k:d[k] for k in ('filing','document','documentLabel')})
                    if r.get('status')=='pipeline':
                        r['name']=d['name'];r['note']='SEBI draft filing / update published. Subscription dates unannounced.'
        else:pending.append(d)
    # Preserve known cancellation or conflict until newly reported dates differ
    # from the superseded schedule and detail agrees. Read official notice link.
    prior=[r for r in old if r.get('noticeDate') and r.get('status') in ('postponed','withdrawn','review')]
    all_notices=sorted(prior+circulars,key=lambda r:r['noticeDate'])
    latest={}
    for n in all_notices:latest[ident(n)]=n
    for n in latest.values():
        current=next((r for r in items+pending if related(r,n)),None)
        prev=next((r for r in prior if related(r,n)),None)
        original=prev or old_match(n,old) or current
        if current and current.get('opens'):
            altered=original and (original.get('priorOpens') or original.get('opens')) and (current['opens'],current['closes'])!=(original.get('priorOpens') or original.get('opens'),original.get('priorCloses') or original.get('closes'))
            # An NSE direct date match can restore the issue; otherwise only
            # a newer, different schedule after the notice, checked in detail,
            # can supersede it. Never reopen a withdrawn issue automatically.
            reopened=(n['status']!='withdrawn' and altered and current['opens']>n['noticeDate'] and current.get('detailChecked')==today and not current.get('detailUnavailable'))
            # A historical notice must not erase an already-completed listing.
            if current.get('resolvedNoticeUrl')==n.get('noticeUrl') and current.get('resolvedNoticeDate')==n['noticeDate']:
                continue
            if reopened:
                current['resolvedNoticeUrl']=n['noticeUrl'];current['resolvedNoticeDate']=n['noticeDate']
                continue
            if current.get('listing','9999')<n['noticeDate']:
                continue
        if not current:
            name=n['name'];current={'symbol':code_for(name),'name':name,'segment':'SME' if 'SME' in n.get('noticeTitle','') else 'Pending','url':n['noticeUrl'],'origin':n.get('noticeExchange','Exchange')+' notice'}
        items=[r for r in items if not related(r,current)]
        pending=[r for r in pending if not related(r,current)]
        pending.append(cancelled(current,n,original,today))
    # Avoid duplicate primary identities/codes. Bound historic display.
    seen=set()
    for r in items+pending:
        require(r['symbol'] not in seen,'Duplicate issue code '+r['symbol']);seen.add(r['symbol'])
        require(len(r['name'])<=130,'Company name too long')
    items=[r for r in items if (date.fromisoformat(today)-date.fromisoformat(r.get('listing',r['closes']))).days<=90]
    pending=[r for r in pending if (date.fromisoformat(today)-date.fromisoformat(r.get('noticeDate') or r.get('seen') or today)).days<=180 or r.get('filing') and (date.fromisoformat(today)-date.fromisoformat(r['filing'])).days<=365]
    require(len(items)+len(pending)<=350,'Source coverage limit exceeded; inspect list before publication')
    return {'schema':1,'enhanced':True,'checked':today if feed is not None else previous['checked'],
            'checkedAt':now if feed is not None else previous.get('checkedAt',previous['checked']+'T00:00:00+05:30'),
            'updatedAt':now,'sources':{k:statuses[k] for k in SOURCES},
            'issues':sorted(items,key=lambda r:(r['opens'],r['name'])),
            'pipeline':sorted(pending,key=lambda r:(r['status'],r['name'].lower()))}

def main():
    path=Path('ipo-calendar.json');previous=json.loads(path.read_text(encoding='utf-8'))
    require(previous.get('schema')==1,'Unexpected existing schema')
    instant=datetime.now(IST).replace(microsecond=0);today=instant.date().isoformat()
    require(previous['checked']<=today,'Existing calendar date is in the future')
    data=refresh(previous,today,instant.isoformat())
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8');tmp.replace(path)
    print('Calendar dates last verified:',data['checkedAt'],'dated issues:',len(data['issues']),'pipeline:',len(data['pipeline']))
    print('Source coverage:',{k:v['state'] for k,v in data['sources'].items()})
    # Exit successfully on partial sources: the published coverage and retained
    # rows are essential. Fatal parse/validation failures abort the commit.
if __name__=='__main__':main()
