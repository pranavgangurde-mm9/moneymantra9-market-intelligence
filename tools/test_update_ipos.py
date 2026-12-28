"""Deterministic tests for the public calendar, using minimal synthetic pages."""
import copy, json, unittest
import update_ipos as u

TODAY='2026-12-28'; NOW='2026-12-28T11:00:00+05:30'
def broker_row(code,name,segment='Mainboard',date='28th – 30th Dec 2026',listing='04 Jan 2027',price='₹100 – ₹106',id=1234):
    return f'<tr><td></td><td><a href="/ipo/{id}/{code.lower()}">{code} {segment} {name}</a></td><td>{date}</td><td>{listing}</td><td>{price}</td></tr>'
def broker(active=None, pipeline=None):
    if active is None:active=broker_row('TEST','Test Industries')
    if pipeline is None:pipeline=broker_row('ACKO','Acko',date='To be announced',listing='–',price='–',id=2345)
    closed=broker_row('DONE','Done Company',date='18 – 22 Dec 2026',listing='28 Dec 2026',price='₹63 Listing gain 5%',id=3456)
    return ''.join(f'<h2>{k}</h2><table><tr><th>Stock</th></tr>{v}</table>' for k,v in [('Live IPOs',active),('Upcoming IPOs',pipeline),('Closed IPOs',closed)])
def detail(opens='28 Dec 2026',closes='30 Dec 2026',listing='04 Jan 2027'):
    return f'<h1>Test IPO</h1><div>Price range ₹100 – ₹106 Lot size 141</div><table><tr><td>Issue open date</td><td>{opens}</td></tr><tr><td>Issue close date</td><td>{closes}</td></tr><tr><td>Listing date</td><td>{listing}</td></tr></table>'
def draft(name='Acko Technology &amp; Services Limited'):
    return f'<table><tr><td>Dec 24, 2026</td><td><a href="https://www.sebi.gov.in/filings/public-issues/dec-2026/test_1234.html">{name}- DRHP</a></td></tr></table>'
def notice(name='Utazzo Services Pvt. Ltd',kind='Postponement',d='24 December 2026'):
    return f'<h3 class="cd">{d}<small>Thursday · 2</small></h3><ul class="cl"><li><p class="cr-h">{kind} of the SME IPO of {name}</p><p class="cr-ref"><a href="https://www.bseindia.com/downloads/UploadDocs/Notices/20261224-47/20261224-47.pdf">Official file</a></p></li></ul>'
def blanknotice():return '<h3 class="cd">24 December 2026</h3><ul class="cl"><li><p class="cr-h">Other notice</p><p class="cr-ref"><a href="https://www.nseindia.in/test">Official file</a></p></li></ul>'
def fixture_get(active=None,pipeline=None,noticehtml=None,fail=(),detailhtml=None):
    def get(url):
        if url in fail:raise OSError('source offline')
        if url==u.INDEX:return broker(active,pipeline)
        if url==u.SEBI:return draft()
        if url==u.BSE:return noticehtml if noticehtml is not None else notice()
        if url==u.NSE:return blanknotice()
        if url in (u.NSE_CURRENT,u.NSE_UPCOMING):return '[]'
        return detailhtml if detailhtml is not None else detail()
    return get
OLD={'schema':1,'checked':'2026-12-25','issues':[{
 'name':'Utazzo Services','symbol':'UTAZZO','segment':'SME','url':'https://zerodha.com/ipo/9876/utazzo','opens':'2026-12-28','closes':'2026-12-30','listing':'2027-01-04','low':63,'high':63,'lot':2000,'minLots':2}]}
def getrow(x,name):
    return next(r for r in x['issues']+x['pipeline'] if r['symbol']==name)
class CalendarTests(unittest.TestCase):
    def test_parse_undated_and_listing(self):
        rows=u.schedule(broker(),TODAY)
        self.assertEqual(len(rows),3);self.assertEqual(rows[1]['status'],'pipeline')
        self.assertEqual(rows[2]['listingGain'],5)
    def test_seed_and_no_duplicate_acko(self):
        x=u.refresh(OLD,TODAY,NOW,fixture_get())
        self.assertEqual(x['checked'],TODAY)
        a=getrow(x,'ACKO');self.assertEqual(a['filing'],'2026-12-24')
        self.assertEqual(a['name'],'Acko Technology & Services Limited')
        self.assertEqual(getrow(x,'TEST')['lot'],141)
        self.assertEqual(getrow(x,'UTAZZO')['status'],'postponed')
        self.assertNotIn('opens',getrow(x,'UTAZZO'))
        self.assertEqual(getrow(x,'UTAZZO')['priorOpens'],TODAY)
        self.assertTrue(all(not r.get('status') for r in x['issues']))
    def test_missing_without_notice_is_review(self):
        x=u.refresh(OLD,TODAY,NOW,fixture_get(noticehtml=blanknotice()))
        self.assertEqual(getrow(x,'UTAZZO')['status'],'review')
    def test_schedule_failure_does_not_relabel_fresh(self):
        x=u.refresh(OLD,TODAY,NOW,fixture_get(fail=(u.INDEX,u.NSE_CURRENT)))
        self.assertEqual(x['checked'],'2026-12-25');self.assertEqual(x['sources']['schedule']['state'],'unavailable')
        self.assertEqual(getrow(x,'UTAZZO')['status'],'postponed')
        self.assertTrue(any(r.get('filing') for r in x['pipeline']))
    def test_notice_failure_preserves_cancellation(self):
        x=u.refresh(OLD,TODAY,NOW,fixture_get())
        y=u.refresh(x,TODAY,NOW,fixture_get(fail=(u.BSE,)))
        self.assertEqual(getrow(y,'UTAZZO')['status'],'postponed')
        self.assertNotIn('opens',getrow(y,'UTAZZO'))
    def test_revised_schedule_persists(self):
        x=u.refresh(OLD,TODAY,NOW,fixture_get())
        act=broker_row('UTAZZO','Utazzo Services','SME',date='4 – 6 Jan 2027',listing='11 Jan 2027',id=9876)
        dt=detail('04 Jan 2027','06 Jan 2027','11 Jan 2027')
        y=u.refresh(x,TODAY,NOW,fixture_get(active=act,detailhtml=dt))
        r=getrow(y,'UTAZZO')
        self.assertEqual(r['opens'],'2027-01-04')
        self.assertEqual(r['resolvedNoticeDate'],'2026-12-24')
        z=u.refresh(y,TODAY,NOW,fixture_get(active=act,detailhtml=dt))
        self.assertEqual(getrow(z,'UTAZZO')['opens'],'2027-01-04')
    def test_conflict_quarantines(self):
        x=u.refresh(OLD,TODAY,NOW,fixture_get(detailhtml=detail('29 Dec 2026')))
        self.assertEqual(getrow(x,'TEST')['status'],'review')
        self.assertNotIn('opens',getrow(x,'TEST'))
    def test_bad_structure_and_date(self):
        for text in ['<h1>Blocked</h1>',broker().replace('Closed IPOs','Lost headings'),broker().replace('28th','38th')]:
            with self.assertRaises(ValueError):u.schedule(text,TODAY)
    def test_official_notice_url(self):
        x=u.notices(notice(),'BSE',TODAY);self.assertEqual(x[0]['status'],'postponed')
        self.assertEqual(u.notices(notice().replace('www.bseindia.com','example.com'),'BSE',TODAY),[])
    def test_no_other_products(self):
        x=u.schedule(broker(active=broker_row('I','ABC InvIT')+broker_row('E','Equity Company')),TODAY)
        self.assertEqual([r['symbol'] for r in x],['E','ACKO','DONE'])
    def test_duplicate_recognized(self):
        with self.assertRaises(ValueError):
            u.schedule(broker(active=broker_row('T','Test Industries')+broker_row('T2','Test Industries Limited',id=6541)),TODAY)
if __name__=='__main__':unittest.main(verbosity=2)
