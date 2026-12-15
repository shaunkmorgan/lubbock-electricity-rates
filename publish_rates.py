"""Publish only validated quote rows; retain dated snapshots and a cumulative CSV."""
import csv, sys, re, os
from pathlib import Path
from datetime import datetime
from decimal import Decimal
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
FIELDS=['collected_at','zip_code','provider','plan_name','term_months','plan_type','rate_500','rate_1000','rate_2000','efl_english','efl_spanish','source_url']
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def write(path,rows):
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,extrasaction='ignore');w.writeheader();w.writerows(rows)
    os.replace(tmp,path)
def validate(rows):
    if not rows: raise ValueError('Empty snapshot')
    stamps={r['collected_at'] for r in rows}
    if len(stamps)!=1: raise ValueError('Mixed timestamps')
    stamp=datetime.fromisoformat(next(iter(stamps)))
    if stamp.tzinfo is None: raise ValueError('Missing timezone')
    keys=set()
    for r in rows:
        if r['zip_code']!='79414' or not r['provider'] or r['provider']=='UNKNOWN' or not r['plan_name']: raise ValueError('Invalid quote identity')
        if not all(Decimal(r[k]).is_finite() and Decimal(r[k])>0 for k in ('rate_500','rate_1000','rate_2000')): raise ValueError('Invalid rate')
        if int(r['term_months'])<1: raise ValueError('Invalid term')
        key=tuple(r[k] for k in ('provider','plan_name','term_months','plan_type','rate_500','rate_1000','rate_2000','efl_english'))
        if key in keys: raise ValueError('Duplicate quote')
        keys.add(key)
    return stamp

def main():
    path=Path(sys.argv[1]) if len(sys.argv)>1 else max((ROOT/'results').glob('rates_*.csv'),key=lambda p:p.stat().st_mtime)
    rows=read(path); stamp=validate(rows)
    folder=DATA/'snapshots';folder.mkdir(parents=True,exist_ok=True)
    target=folder/(stamp.strftime('%Y%m%d_%H%M%S%z')+'.csv')
    write(target,rows)
    batches=[read(p) for p in folder.glob('*.csv')]
    batches.sort(key=validate)
    write(DATA/'latest.csv',batches[-1]);write(DATA/'history.csv',[r for batch in batches for r in batch])
    print(f'Published {len(rows)} quotes; {len(batches)} snapshots retained.')
if __name__=='__main__': main()
