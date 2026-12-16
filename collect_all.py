"""Collect each ZIP independently; preserve primary ZIP legacy feed."""
import csv, subprocess, sys, time, html, shutil
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
import publish_rates as legacy
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
TERMS=(3,6,9,10,12,15,24,36)
USAGES=(500,1000,2000)
FIELDS=legacy.FIELDS

def write(path, fields, rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    tmp.replace(path)

def read(path):
    return legacy.read(path) if path.exists() else []

def summarize(zips,status,quotes,stamp):
    out=[]
    for z in zips:
        for term in TERMS:
            row=dict(run_at=stamp,zip_code=z,status=status[z]['status'],term_months=term)
            candidates=[r for r in quotes if r['zip_code']==z and int(r['term_months'])==term and 'fixed' in r['plan_type'].lower() and 'variable' not in r['plan_type'].lower()]
            for u in USAGES:
                k=f'rate_{u}'
                if candidates:
                    best=min(candidates,key=lambda r:Decimal(r[k])); row[k]=best[k]; row[f'plan_{u}']=best['provider']+' / '+best['plan_name']; row[f'efl_{u}']=best['efl_english']
            out.append(row)
    return out

def main():
    zips=list(dict.fromkeys(x.strip() for x in (ROOT/'zip_codes.txt').read_text().splitlines() if x.strip() and not x.startswith('#')))
    if not zips or any(len(z)!=5 or not z.isdigit() for z in zips): raise ValueError('Invalid ZIP list')
    stamp=datetime.now(ZoneInfo('America/Chicago')).isoformat(timespec='seconds'); status={}; quotes=[]
    for z in zips:
        for attempt in range(2):
            before=set((ROOT/'results').glob(f'rates_{z}_*.csv'))
            try:
                p=subprocess.run([sys.executable,str(ROOT/'scrape_rates.py'),z],timeout=210,cwd=ROOT)
                if p.returncode==3:
                    status[z]=dict(zip_code=z,status='no_plans_confirmed',plan_count=0,run_at=stamp); break
                if p.returncode: raise RuntimeError(f'exit {p.returncode}')
                paths=set((ROOT/'results').glob(f'rates_{z}_*.csv'))-before
                if len(paths)!=1: raise ValueError('Expected one new CSV')
                path=paths.pop(); rows=read(path)
                if not rows or any(r['zip_code']!=z for r in rows): raise ValueError('Wrong ZIP or empty CSV')
                for r in rows:
                    if not r['provider'] or r['provider']=='UNKNOWN' or not r['plan_name'] or int(r['term_months'])<1 or any(not Decimal(r[k]).is_finite() or Decimal(r[k])<=0 for k in ('rate_500','rate_1000','rate_2000')): raise ValueError('Invalid quote')
                if z=='79414':
                    # Preserve old history and URLs using existing validated publisher.
                    subprocess.run([sys.executable,str(ROOT/'publish_rates.py'),str(path)],check=True,cwd=ROOT)
                quotes.extend(rows); status[z]=dict(zip_code=z,status='ok',plan_count=len(rows),run_at=stamp); break
            except Exception as e:
                print(f'{z} attempt {attempt+1}: {e}',flush=True)
                status[z]=dict(zip_code=z,status='error_retry_needed',plan_count='',run_at=stamp)
                if attempt==0: time.sleep(5)
        time.sleep(2)
    summary=summarize(zips,status,quotes,stamp)
    sf=['run_at','zip_code','status','term_months']+[f'{kind}_{u}' for u in USAGES for kind in ('rate','plan','efl')]
    stf=['run_at','zip_code','status','plan_count']
    write(DATA/'all_zips_latest.csv',FIELDS,quotes)
    write(DATA/'all_zips_history.csv',FIELDS,read(DATA/'all_zips_history.csv')+quotes)
    write(DATA/'zip_status.csv',stf,status.values())
    write(DATA/'zip_status_history.csv',stf,read(DATA/'zip_status_history.csv')+list(status.values()))
    write(DATA/'zip_summary.csv',sf,summary)
    write(DATA/'zip_summary_history.csv',sf,read(DATA/'zip_summary_history.csv')+summary)
    # Static HTML, no JS required. Explicit blanks on failed/no-plan ZIPs.
    esc=lambda x:html.escape(str(x))
    headers=['ZIP','Status','Plans']+[f'{t} mo' for t in TERMS]
    parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Lubbock electricity rates</title><style>body{font:16px system-ui;margin:2rem;color:#173047}table{border-collapse:collapse;width:100%}td,th{padding:.6rem;border:1px solid #ccd5dc;text-align:left}th{background:#edf3f8}.scroll{overflow:auto}</style><h1>Lubbock electricity rates</h1>',f'<p>Collection: {esc(stamp)}. Lowest advertised fixed rates in cents/kWh at each usage; EFL terms not independently verified. Blank means no verified quote for that term in this run.</p>']
    for u in USAGES:
        parts += [f'<h2>{u:,} kWh/month</h2><div class="scroll"><table><thead><tr>'+''.join(f'<th>{esc(h)}</th>' for h in headers)+'</tr></thead><tbody>']
        for z in zips:
            rs={r['term_months']:r for r in summary if r['zip_code']==z}
            vals=[z,status[z]['status'],status[z]['plan_count']]+[rs[t].get(f'rate_{u}','—') for t in TERMS]
            parts.append('<tr>'+''.join(f'<td>{esc(v)}</td>' for v in vals)+'</tr>')
        parts.append('</tbody></table></div>')
    parts.append('<p><a href="data/zip_summary.csv">Summary CSV with winning plans and EFLs</a> · <a href="data/all_zips_latest.csv">All current quotes</a> · <a href="data/zip_status.csv">ZIP status</a> · <a href="data/latest.csv">79414 legacy feed</a> · <a href="data/zip_summary_history.csv">Historical summaries</a></p></html>')
    (ROOT/'index.html').write_text('\n'.join(parts),encoding='utf-8')
    print(status)
if __name__=='__main__': main()
