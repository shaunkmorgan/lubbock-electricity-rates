"""Pure validation, grouping and scheduling logic for Lubbock market posts."""
import csv, json, math, re
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

TZ=ZoneInfo('America/Chicago')
TERMS=(6,12,24,36)
ENROLL='https://www.energyego.co/br/lubbockpowerbroker'
DASH='https://shaunkmorgan.github.io/lubbock-electricity-rates/'
def parse(s):
    d=datetime.fromisoformat(s)
    if d.tzinfo is None: raise ValueError('Missing timestamp timezone')
    return d.astimezone(TZ)

def load(root, now, not_before=None):
    def read(name):
        with (root/'data'/name).open(encoding='utf-8-sig',newline='') as f:
            return list(csv.DictReader(f))
    s=json.loads((root/'data/market_summary.json').read_text(encoding='utf-8'))
    stamp=parse(s['collected_at'])
    if not timedelta(0)<=now-stamp<timedelta(hours=24) or now.isocalendar()[:2]!=stamp.isocalendar()[:2]:
        raise ValueError('Stale, future, or previous-week data')
    if not_before and stamp<parse(not_before): raise ValueError('Data predates triggering collection')
    statuses=read('zip_status.csv'); quotes=read('all_zips_latest.csv')
    if len({r['zip_code'] for r in statuses})!=len(statuses) or any(parse(r['run_at'])!=stamp for r in statuses):
        raise ValueError('Invalid ZIP statuses or mixed collection timestamps')
    if set(s['zips'])!={r['zip_code'] for r in statuses}: raise ValueError('Summary and status ZIP sets differ')
    result={}; skipped={}
    for status in statuses:
        z=status['zip_code']; entry=s['zips'][z]; rows=[r for r in quotes if r['zip_code']==z]
        if not re.fullmatch(r'\d{5}',z): raise ValueError('Invalid ZIP')
        if status['status']!=entry['status']: raise ValueError(f'{z}: status mismatch')
        if status['status']!='ok':
            skipped[z]=status['status']; continue
        if not rows or len(rows)!=int(status['plan_count']) or len(rows)!=int(entry['plan_count']):
            raise ValueError(f'{z}: plan count mismatch')
        if any(not stamp<=parse(r['collected_at'])<=now for r in rows): raise ValueError(f'{z}: stale/mixed quote timestamps')
        rates={}; changes={}
        for term in TERMS:
            candidates=[r for r in rows if int(r['term_months'])==term and 'fixed' in r['plan_type'].lower() and 'variable' not in r['plan_type'].lower()]
            if not candidates: continue
            vals=[Decimal(r['rate_1000']) for r in candidates]
            if any(not v.is_finite() or v<=0 for v in vals): raise ValueError(f'{z}: invalid rate')
            item=entry['terms'][str(term)]['1000']; rate=Decimal(str(item['rate']))
            if rate!=min(vals): raise ValueError(f'{z}: summary rate mismatch')
            rates[term]=rate
            if item.get('prior_at') and item.get('change') is not None:
                prior=parse(item['prior_at']); delta=Decimal(str(item['change']))
                if prior<stamp and delta.is_finite(): changes[term]=(delta,prior)
        if not {12,24}.issubset(rates):
            skipped[z]='missing 12/24 month plans'; continue
        result[z]={'rates':rates,'changes':changes}
    if '79414' not in result: raise ValueError('Primary ZIP failed validation; no publication')
    return stamp,result,skipped

def group_quotes(eligible,mode,covered=()):
    remaining={z:r for z,r in eligible.items() if z not in covered}
    if mode=='single': return [['79414']] if '79414' in remaining else []
    zips=sorted(remaining,key=lambda z:(z!='79414',z))
    if mode=='individual': return [[z] for z in zips]
    if mode=='citywide': return [zips] if zips else []
    if mode!='grouped': raise ValueError('Invalid FACEBOOK_ZIP_MODE')
    groups={}
    for z in zips:
        key=tuple(sorted(remaining[z]['rates'].items()))
        groups.setdefault(key,[]).append(z)
    return list(groups.values())

def compose(zips, eligible, stamp, marker):
    ranges={}
    for t in TERMS:
        vals=[eligible[z]['rates'][t] for z in zips if t in eligible[z]['rates']]
        # For citywide, show only terms available in every included ZIP.
        if len(vals)==len(zips): ranges[t]=(min(vals),max(vals))
    lines=['⚡ Lubbock Electricity Market Watch',f'Rates collected {stamp:%B %d, %Y}', 'ZIP codes: '+', '.join(zips),'','Lowest listed fixed-rate offers at 1,000 kWh/month:']
    for t,(lo,hi) in ranges.items():
        v=f'{lo:.1f}¢' if lo==hi else f'{lo:.1f}–{hi:.1f}¢'
        suffix=''
        cs=[eligible[z]['changes'].get(t) for z in zips]
        if cs and cs[0] is not None and all(c==cs[0] for c in cs):
            delta,prior=cs[0]
            suffix=f' ({delta:+.1f}¢ vs. {prior:%b %d})' if delta else f' (unchanged vs. {prior:%b %d})'
        lines.append(f'• {t} months: {v}/kWh'+suffix)
    if any(lo!=hi for lo,hi in ranges.values()): lines.append('Ranges show differences in the lowest listed offers across these ZIP codes.')
    lines+=['','Advertised rates include delivery at this usage. Rates and availability may change; check your address and Electricity Facts Label before enrolling.', 'Compare plans: '+ENROLL, 'See ZIP-by-ZIP rates: '+DASH,'',marker+' '+' '.join('#LPBZ'+z for z in zips)]
    return '\n'.join(lines),ranges

def plan_slots(now,stamp,count,hour,interval,latest=None):
    if not (0<=hour<=23 and 15<=interval<=1440 and 1<=count<=14): raise ValueError('Invalid timing/count settings')
    start=now.replace(hour=hour,minute=0,second=0,microsecond=0)
    earliest=now+timedelta(minutes=20)
    if latest: earliest=max(earliest,latest+timedelta(minutes=interval))
    while start<earliest: start+=timedelta(minutes=interval)
    out=[]
    for i in range(count):
        slot=start+timedelta(minutes=i*interval)
        # Never turn Friday quotes into next-day advertisements.
        if slot.date()!=stamp.date() or slot-stamp>=timedelta(hours=24): break
        out.append(slot)
    return out

def scheduled_time(value):
    try: return datetime.fromtimestamp(int(value),TZ)
    except (ValueError,TypeError): return parse(value)

def existing_state(posts,marker):
    covered=set(); count=0; latest=None
    for p in posts:
        msg=p.get('message') or ''
        if marker not in msg.split(): continue
        zips=re.findall(r'#LPBZ(\d{5})\b',msg)
        covered.update(zips or ['79414']) # legacy v2.3 marker
        count+=1
        if p.get('scheduled_publish_time'):
            d=scheduled_time(p['scheduled_publish_time'])
            if latest is None or d>latest: latest=d
    return covered,count,latest
