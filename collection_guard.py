"""Determine whether a scheduled retry can reuse today's validated collection."""
import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from market_posts import TZ, load, parse

ROOT=Path(__file__).resolve().parent


def reusable_snapshot(root, now):
    # Reuse only a fully validated collection for the configured ZIP list.
    # Confirmed no-plan ZIPs are acceptable; scraper errors or missing terms aren't.
    stamp, eligible, skipped=load(root,now)
    expected={x.strip() for x in (root/'zip_codes.txt').read_text().splitlines()
              if x.strip() and not x.startswith('#')}
    if (set(eligible)|set(skipped))!=expected:
        raise ValueError('Collection ZIPs differ from configured ZIP list')
    failures={z:s for z,s in skipped.items() if s!='no_plans_confirmed'}
    if failures:
        raise ValueError(f'Incomplete collection: {failures}')
    return stamp


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['check','receipt'])
    parser.add_argument('--reused',choices=['true','false'])
    args=parser.parse_args()
    if args.mode=='check':
        if os.environ.get('GITHUB_EVENT_NAME')!='schedule':
            print('Manual collection requested; collecting fresh data.')
            reuse=False
        else:
            try:
                stamp=reusable_snapshot(ROOT,datetime.now(TZ))
                print(f'Reusing complete same-day collection: {stamp.isoformat()}')
                reuse=True
            except (ValueError,KeyError,TypeError,OSError) as e:
                print(f'Fresh collection needed: {e}')
                reuse=False
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:
            f.write(f'reuse={str(reuse).lower()}\n')
    else:
        if args.reused is None:
            parser.error('--reused is required for receipt')
        stamp=parse(json.loads((ROOT/'data'/'market_summary.json').read_text())['collected_at'])
        receipt={'collected_at':stamp.isoformat(),'reused':args.reused=='true'}
        # Artifact contains only public timestamp and reuse status, not credentials.
        (ROOT/'collection_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        print(f'Collection receipt: {receipt}')


if __name__=='__main__':
    main()
