import csv
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

BROKER_URL = 'https://www.energyego.co/br/lubbockpowerbroker'
ZIP = sys.argv[1] if len(sys.argv)>1 else '79414'
HEADLESS = True
OUT = Path(__file__).resolve().parent / 'results'
FIELDS = ['collected_at','zip_code','provider','plan_name','term_months','plan_type','rate_500','rate_1000','rate_2000','efl_english','efl_spanish','source_url','raw_row']

# Rows are inferred from the supplied screenshot. Save diagnostics if the live markup differs.
EXTRACT = r'''() => Array.from(document.querySelectorAll('tr')).map(row => ({
  cells: Array.from(row.querySelectorAll(':scope > td')).map(td => ({
    text: td.innerText.trim(),
    images: Array.from(td.querySelectorAll('img')).map(i => ({alt:i.alt,title:i.title,src:i.getAttribute('src')})),
    links: Array.from(td.querySelectorAll('a')).map(a => ({text:a.innerText.trim(),href:a.getAttribute('href'),onclick:a.getAttribute('onclick'),title:a.title}))
  })), text:row.innerText.trim()
}))'''

def provider_name(cell, plan):
    # Verified plan families from the Dec 11 enrollment snapshot.
    for pattern, name in [(r'^Energy Ego\b','APG&E'),(r'^Luminous\b','Atlantex Power'),(r'^IronHorse\b','IronHorse'),(r'^(Frontier|Platinum)\b','Frontier Utilities')]:
        if re.search(pattern, plan, re.I): return name
    known = [('apg', 'APG&E'), ('atlantex','Atlantex Power'), ('ironhorse','IronHorse'), ('iron horse','IronHorse'), ('truepower','True Power'), ('true power','True Power')]
    text = cell['text']
    meta = ' '.join(str(i.get(k) or '') for i in cell['images'] for k in ('alt','title','src'))
    for key,name in known:
        if key in (text+' '+meta).lower(): return name
    return text or next((i['alt'] or i['title'] for i in cell['images'] if i['alt'] or i['title']), '') or (meta.strip() if meta else 'UNKNOWN')

def parse_row(row, stamp, source):
    cells = row['cells']
    term_i = next((i for i,c in enumerate(cells) if re.search(r'\b\d+\s*months?\b',c['text'],re.I)), None)
    if term_i is None or term_i < 2: return None
    term = cells[term_i]['text']
    rates = {}
    for price, usage in re.findall(r'(\d+(?:\.\d+)?)\s*(?:¢|cents?)\s*@\s*(500|1,?000|2,?000)\b',row['text'],re.I):
        rates[usage.replace(',','')] = price
    if len(rates) != 3: return None
    result = dict(collected_at=stamp,zip_code=ZIP,provider=provider_name(cells[term_i-2], cells[term_i-1]['text']),plan_name=cells[term_i-1]['text'],term_months=re.search(r'\d+',term).group(),plan_type=term,source_url=source,raw_row=row['text'])
    for usage in ('500','1000','2000'): result['rate_'+usage]=rates[usage]
    for lang in ('english','spanish'): result['efl_'+lang]=''
    # Contract Summary immediately follows the rate column; never read TOS.
    rate_i = next((i for i in range(term_i+1,len(cells)) if re.search(r'¢\s*@\s*500\b',cells[i]['text'])),None)
    for cell in cells[rate_i+1:rate_i+2] if rate_i is not None else []:
        for link in cell['links']:
            label = link['text'].lower()
            lang = 'english' if label == 'english' else 'spanish' if label in ('español','spanish') else None
            href = link['href'] or ''
            if lang and href and not href.startswith(('#','javascript:')):
                result['efl_'+lang]=urljoin(source,href)
    return result

def main():
    OUT.mkdir(exist_ok=True)
    now=datetime.now().astimezone()
    stamp=now.isoformat(timespec='seconds')
    prefix=OUT / now.strftime('rates_'+ZIP+'_%Y%m%d_%H%M%S')
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=HEADLESS)
        context=browser.new_context()
        page=context.new_page()
        try:
            page.goto(BROKER_URL,wait_until='domcontentloaded',timeout=60000)
            page.get_by_role('textbox',name='zip code').fill(ZIP)
            page.get_by_role('button',name='Check Rates').click()
            page.wait_for_function(r"() => /Total\s*Plans\s*:\s*0\b/i.test(document.body.innerText) || !!document.querySelector('#sort')", timeout=60000)
            if re.search(r'Total\s*Plans\s*:\s*0\b',page.locator('body').inner_text(),re.I):
                print('CONFIRMED_ZERO_PLANS'); return 3
            page.locator('#sort').wait_for(timeout=60000)
            page.locator('#sort').select_option('kwh500')
            page.wait_for_url(re.compile(r'[?&]sort=kwh500(?:&|$)'),timeout=60000)
            page.wait_for_function(r"() => /Total\s*Plans\s*:\s*0\b/i.test(document.body.innerText) || Array.from(document.querySelectorAll('a')).some(a=>a.innerText.trim()==='English')", timeout=60000)
            if re.search(r'Total\s*Plans\s*:\s*0\b',page.locator('body').inner_text(),re.I):
                print('CONFIRMED_ZERO_PLANS'); return 3
            page.screenshot(path=str(prefix)+'.png',full_page=True)
            Path(str(prefix)+'.html').write_text(page.content(),encoding='utf-8')
            rows=page.evaluate(EXTRACT)
            import json
            Path(str(prefix)+'.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
            # The full catalog follows the recommended table. Identify it by row count,
            # then require agreement with the page's advertised total.
            tables=page.evaluate(r'''() => Array.from(document.querySelectorAll('table')).map(t => Array.from(t.rows).map(row => ({cells:Array.from(row.querySelectorAll(':scope > td')).map(td=>({text:td.innerText.trim(),images:Array.from(td.querySelectorAll('img')).map(i=>({alt:i.alt,title:i.title,src:i.getAttribute('src')})),links:Array.from(td.querySelectorAll('a')).map(a=>({text:a.innerText.trim(),href:a.getAttribute('href'),onclick:a.getAttribute('onclick'),title:a.title}))})),text:row.innerText.trim()})))''')
            catalogs=[[plan for row in table if (plan:=parse_row(row,stamp,page.url)) is not None] for table in tables]
            plans=max(catalogs,key=len,default=[])
            total=re.search(r'Total\s*Plans\s*:\s*(\d+)',page.locator('body').inner_text(),re.I)
            if not total or len(plans)!=int(total.group(1)):
                raise RuntimeError(f'Catalog validation failed: extracted {len(plans)}, page total {total.group(1) if total else "unknown"}. Inspect diagnostics; no CSV published.')
            keys=[(x['provider'],x['plan_name'],x['term_months'],x['rate_500'],x['rate_1000'],x['rate_2000'],x['efl_english']) for x in plans]
            if len(set(keys))!=len(keys): raise RuntimeError('Duplicate catalog rows; inspect diagnostics.')
            if not plans: raise RuntimeError('No matching plan rows found. Inspect the saved diagnostics; do not treat this as zero available plans.')
            skipped=0
            path=Path(str(prefix)+'.csv')
            with path.open('w',newline='',encoding='utf-8-sig') as f:
                writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(plans)
            print(f'Extracted {len(plans)} plans to {path}')
            if skipped: print(f'WARNING: {skipped} possible plan rows were skipped; inspect diagnostics.')
            for plan in plans: print(f"{plan['provider']} | {plan['plan_name']} | {plan['term_months']} mo | {plan['rate_500']} / {plan['rate_1000']} / {plan['rate_2000']} cents")
            if any(not plan['efl_english'] for plan in plans): print('WARNING: Some EFL links were not exposed as normal URLs. Inspect JSON diagnostics.')
            print('Catalog count validated against page total. Verify EFL links manually before scheduling.')
        except Exception:
            try:
                page.screenshot(path=str(prefix)+'_error.png',full_page=True)
                Path(str(prefix)+'_error.html').write_text(page.content(),encoding='utf-8')
            except Exception: pass
            raise
        finally: browser.close()

if __name__=='__main__':
    sys.exit(main())
