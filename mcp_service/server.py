import json, os, urllib.request, csv, io
from datetime import datetime, timezone
from mcp.server.fastmcp import FastMCP
BASE='https://raw.githubusercontent.com/shaunkmorgan/lubbock-electricity-rates/main/data/'
mcp=FastMCP('Lubbock Electricity Market',host='0.0.0.0',port=int(os.getenv('PORT','8000')),stateless_http=True,json_response=True)
def fetch(name):
    with urllib.request.urlopen(BASE+name,timeout=25) as r: return r.read().decode('utf-8-sig')
def summary():
    s=json.loads(fetch('market_summary.json')); s['age_hours']=round((datetime.now(timezone.utc)-datetime.fromisoformat(s['collected_at'])).total_seconds()/3600,1); return s
@mcp.tool()
def get_market_summary(zip_code:str='79414')->dict:
    """Return latest fixed-rate minima, medians, weekly changes and freshness for a ZIP."""
    s=summary(); return {k:v for k,v in s.items() if k!='zips'}|{'zip_code':zip_code,'market':s['zips'].get(zip_code,{'status':'not_tracked'})}
@mcp.tool()
def get_zip_status()->dict:
    """Return latest collection status and plan count for all tracked ZIPs."""
    s=summary(); return {'collected_at':s['collected_at'],'age_hours':s['age_hours'],'zips':{z:{k:v for k,v in x.items() if k!='terms'} for z,x in s['zips'].items()}}
@mcp.tool()
def get_latest_rates(zip_code:str='79414')->dict:
    """Return current broker quotes for the ZIP; never substitute old rates for failed collection."""
    s=summary(); status=s['zips'].get(zip_code,{}).get('status','not_tracked'); rows=list(csv.DictReader(io.StringIO(fetch('all_zips_latest.csv')))) if status=='ok' else []; return {'collected_at':s['collected_at'],'age_hours':s['age_hours'],'status':status,'quotes':[{k:v for k,v in r.items() if k!='raw_row'} for r in rows if r['zip_code']==zip_code]}
@mcp.tool()
def get_rate_history(zip_code:str='79414',term_months:int=24,usage_kwh:int=500,limit:int=30)->list[dict]:
    """Return recent successful historical minimum rates for an exact term and listed usage."""
    if usage_kwh not in (500,1000,2000): raise ValueError('Use 500, 1000 or 2000')
    k=f'rate_{usage_kwh}'; rows=[r for r in csv.DictReader(io.StringIO(fetch('zip_summary_history.csv'))) if r['zip_code']==zip_code and int(r['term_months'])==term_months and r['status']=='ok' and r.get(k)]; return [{'run_at':r['run_at'],'rate':float(r[k])} for r in sorted(rows,key=lambda r:r['run_at'])[-max(1,min(limit,200)):]]
@mcp.tool()
def calculate_bill(volumetric_cents:float,usage_kwh:float,monthly_delivery_fee:float=2.5)->dict:
    """Estimate bill from verified combined volumetric energy and delivery rate, not an advertised average. Excludes taxes."""
    if usage_kwh<=0 or volumetric_cents<0 or monthly_delivery_fee<0: raise ValueError('Invalid inputs')
    bill=usage_kwh*volumetric_cents/100+monthly_delivery_fee; return {'monthly_bill':round(bill,2),'effective_cents':round(bill*100/usage_kwh,3)}
@mcp.tool()
def get_facebook_draft()->str:
    """Read the generated marketing draft; does not publish anything."""
    return fetch('facebook_draft.txt')
if __name__=='__main__': mcp.run(transport='streamable-http')
