"""Weekly public market post. No paid advertising. Defaults to dry run."""
import argparse, csv, json, math, os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from facebook_graphics import make_chart

ROOT = Path(__file__).resolve().parent
TZ = ZoneInfo('America/Chicago')
TERMS = (6, 12, 24, 36)
ENROLL = 'https://www.energyego.co/br/lubbockpowerbroker'

def parse(s):
    d = datetime.fromisoformat(s)
    if d.tzinfo is None: raise ValueError('Missing timestamp timezone')
    return d.astimezone(TZ)

def read_csv(name):
    with (ROOT/'data'/name).open(encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))

def prepare(now, not_before=None):
    summary = json.loads((ROOT/'data/market_summary.json').read_text(encoding='utf-8'))
    stamp = parse(summary['collected_at'])
    if not timedelta(0) <= now-stamp < timedelta(hours=24): raise ValueError('Data is stale or dated in the future')
    if now.isocalendar()[:2] != stamp.isocalendar()[:2]: raise ValueError('Data is from a different week')
    if not_before and stamp < parse(not_before): raise ValueError('Data predates triggering collection run')
    statuses = read_csv('zip_status.csv')
    status = [r for r in statuses if r['zip_code']=='79414']
    primary = summary['zips']['79414']
    if len(status)!=1 or status[0]['status']!='ok' or primary['status']!='ok' or parse(status[0]['run_at'])!=stamp: raise ValueError('Primary ZIP failed or timestamps disagree')
    rows = [r for r in read_csv('all_zips_latest.csv') if r['zip_code']=='79414']
    if not rows or len(rows)!=int(status[0]['plan_count']) or len(rows)!=int(primary['plan_count']): raise ValueError('Plan count mismatch')
    rates={}; changes={}
    for term in TERMS:
        candidates=[r for r in rows if int(r['term_months'])==term and 'fixed' in r['plan_type'].lower() and 'variable' not in r['plan_type'].lower()]
        if not candidates: continue
        values=[float(r['rate_1000']) for r in candidates]
        if any(not math.isfinite(v) or v<=0 for v in values): raise ValueError('Invalid rate')
        item=primary['terms'][str(term)]['1000']; rate=float(item['rate'])
        if not math.isclose(rate,min(values),abs_tol=1e-8): raise ValueError('Summary disagrees with raw quotes')
        rates[term]=rate
        change=item.get('change')
        if change is not None and math.isfinite(float(change)): changes[term]=float(change)
    if not {12,24}.issubset(rates): raise ValueError('Required 12- and 24-month offers missing')
    y,w,_=now.isocalendar(); marker=f'#LPB{y}W{w:02d}'
    lines=['⚡ Lubbock Electricity Market Watch', f'Rates collected {stamp:%B %d, %Y} | ZIP 79414', '', 'Lowest listed fixed rates through Lubbock Power Broker at 1,000 kWh/month:']
    for t,v in rates.items():
        delta=changes.get(t); suffix='' if delta is None else (' (unchanged vs. prior snapshot)' if round(delta,1)==0 else f' ({delta:+.1f}¢ vs. prior snapshot)')
        lines.append(f'• {t} months: {v:.1f}¢/kWh'+suffix)
    lines += ['', 'Rates include advertised delivery costs at this usage. Availability and regulated delivery charges may change. Check your ZIP and Electricity Facts Label before enrolling.', 'Compare plans: '+ENROLL, '', marker]
    return '\n'.join(lines), marker, rates, stamp

class Facebook:
    def __init__(self):
        self.page=os.environ['FACEBOOK_PAGE_ID']; self.token=os.environ['FACEBOOK_PAGE_ACCESS_TOKEN']
        if not self.page.isdigit() or not self.token: raise ValueError('Missing or invalid Facebook credentials')
        version=os.getenv('FACEBOOK_GRAPH_VERSION','').strip('/')
        if version and not __import__('re').fullmatch(r'v\d+\.\d+',version): raise ValueError('Invalid Graph version')
        self.base='https://graph.facebook.com/'+(version+'/' if version else '')
    def call(self, endpoint, *, params=None, data=None, files=None, post=False):
        try:
            response=requests.request('POST' if post else 'GET', self.base+endpoint, headers={'Authorization':'Bearer '+self.token}, params=params, data=data, files=files, timeout=(10,60), allow_redirects=False)
            if not response.ok or response.is_redirect: raise RuntimeError(f'Graph API HTTP {response.status_code}; inspect Meta permissions or token validity')
            result=response.json()
            if 'error' in result: raise RuntimeError('Graph API returned an error')
            return result
        except requests.RequestException:
            raise RuntimeError('Graph API connection failed; verify Page before retrying a publish') from None
    def verify(self):
        r=self.call('me',params={'fields':'id,name'})
        if r.get('id')!=self.page or r.get('name')!='Lubbock Power Broker': raise RuntimeError('Unexpected Page identity')
    def duplicate(self, marker, now):
        start=(now-timedelta(days=now.weekday())).replace(hour=0,minute=0,second=0,microsecond=0)
        params={'fields':'id,message,created_time','limit':100,'since':int(start.timestamp())}
        for _ in range(50):
            r=self.call(self.page+'/posts',params=params)
            if not isinstance(r.get('data'),list): raise RuntimeError('Unexpected posts response')
            for p in r['data']:
                if marker in p.get('message',''): return p['id']
            paging=r.get('paging',{})
            if not paging.get('next'): return None
            after=paging.get('cursors',{}).get('after')
            if not after or after==params.get('after'): raise RuntimeError('Cannot safely paginate duplicate check')
            params['after']=after
        raise RuntimeError('Duplicate check exceeded pagination limit')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--publish',action='store_true'); p.add_argument('--photo',action='store_true'); p.add_argument('--not-before'); a=p.parse_args()
    now=datetime.now(TZ); message,marker,rates,stamp=prepare(now,a.not_before)
    output=ROOT/'facebook_preview.png'; make_chart(rates,stamp,output)
    fb=Facebook(); fb.verify(); prior=fb.duplicate(marker,now)
    print(message)
    if prior: print('Already posted:',prior); return
    if not a.publish: print('Dry run: no post created.'); return
    if a.photo:
        with output.open('rb') as image: result=fb.call(fb.page+'/photos',data={'caption':message,'published':'true'},files={'source':('weekly.png',image,'image/png')},post=True)
    else: result=fb.call(fb.page+'/feed',data={'message':message},post=True)
    post_id=result.get('post_id') or result.get('id')
    if not post_id: raise RuntimeError('No publication ID returned; check Page before retrying')
    print('Published ID:',post_id)
    # Photo upload IDs may be photo IDs; verify using the Page posts endpoint.
    import time
    for _ in range(3):
        if fb.duplicate(marker,now): print('Verified weekly marker on Page'); return
        time.sleep(3)
    raise RuntimeError('Publication response received but Page verification pending; inspect Page before retrying')

if __name__=='__main__':
    try: main()
    except (ValueError,KeyError,RuntimeError,OSError) as e:
        # Do not log response bodies or credentials.
        print('Publisher stopped:',str(e) if isinstance(e,(ValueError,RuntimeError)) else type(e).__name__)
        raise SystemExit(1) from None
