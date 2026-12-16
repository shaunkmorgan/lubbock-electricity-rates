"""Build a compact market feed from the existing multi-ZIP collector."""
import csv, json, statistics
from pathlib import Path
from datetime import datetime, timedelta
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
DASH='https://shaunkmorgan.github.io/lubbock-electricity-rates/'
ENROLL='https://www.energyego.co/br/lubbockpowerbroker'
TERMS=(3,6,9,10,12,15,24,36)

def read(name):
    with (DATA/name).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def dt(s): return datetime.fromisoformat(s)
def fixed(r): return 'fixed' in r['plan_type'].lower() and 'variable' not in r['plan_type'].lower()
def build():
    statuses=read('zip_status.csv'); quotes=read('all_zips_latest.csv'); hist=read('zip_summary_history.csv')
    stamp=max((r['run_at'] for r in statuses),key=dt)
    if any(r['run_at']!=stamp for r in statuses): raise ValueError('Mixed run timestamps')
    out={'collected_at':stamp,'source':ENROLL,'dashboard':DASH,'usage_kwh':[500,1000,2000],'units':'cents/kWh','zips':{}}
    for s in statuses:
        z=s['zip_code']; rows=[r for r in quotes if r['zip_code']==z]; entry={'status':s['status'],'plan_count':len(rows),'terms':{}}; out['zips'][z]=entry
        if s['status']!='ok': continue
        if len(rows)!=int(s['plan_count']): raise ValueError(f'Count mismatch {z}')
        for term in TERMS:
            candidates=[r for r in rows if fixed(r) and int(r['term_months'])==term]
            if not candidates: continue
            t={}; entry['terms'][str(term)]=t
            for u in (500,1000,2000):
                k=f'rate_{u}'; best=min(candidates,key=lambda r:float(r[k])); rate=float(best[k]); prior=[r for r in hist if r['zip_code']==z and int(r['term_months'])==term and r['status']=='ok' and r.get(k) and dt(r['run_at'])<=dt(stamp)-timedelta(days=6)]
                p=max(prior,key=lambda r:dt(r['run_at'])) if prior else None
                t[str(u)]={'rate':rate,'provider':best['provider'],'plan':best['plan_name'],'efl':best['efl_english'],'median':round(statistics.median(float(r[k]) for r in candidates),3),'prior_at':p['run_at'] if p else None,'change':round(rate-float(p[k]),3) if p else None}
    (DATA/'market_summary.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    primary=out['zips'].get('79414',{}); lines=[f'Lubbock electricity rate update | {dt(stamp).date():%B %d, %Y}', '', 'ZIP 79414 — lowest listed fixed rates at 500 kWh/month:']
    if primary.get('status')=='ok':
        for term in (6,12,24,36):
            r=primary['terms'].get(str(term),{}).get('500')
            if r: lines.append(f"{term} months: {r['rate']:.1f}¢/kWh" + (f" ({r['change']:+.1f}¢ vs prior weekly snapshot)" if r['change'] is not None else ''))
        lines+=['','Rates and availability may change; delivery charges may change. Check the plan’s Electricity Facts Label before enrolling.','Compare plans for your ZIP: '+ENROLL,'Lubbock Power Broker']
    else: lines=['No Facebook draft: primary ZIP collection did not succeed.']
    (DATA/'facebook_draft.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Generated market_summary.json and facebook_draft.txt')
if __name__=='__main__': build()
