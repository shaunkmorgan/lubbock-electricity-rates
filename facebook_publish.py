"""Schedule market updates natively in Meta; dry-run by default."""
import argparse, json, os, time
from datetime import datetime, timedelta
from pathlib import Path
import requests
from market_posts import TZ, load, group_quotes, compose, plan_slots, existing_state, scheduled_time
from facebook_graphics import make_chart
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'facebook_previews'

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
    def list_edge(self,edge,params):
        params=dict(params); out=[]
        for _ in range(50):
            r=self.call(self.page+'/'+edge,params=params)
            if not isinstance(r.get('data'),list): raise RuntimeError('Unexpected posts response')
            out.extend(r['data'])
            paging=r.get('paging',{})
            if not paging.get('next'): return out
            after=paging.get('cursors',{}).get('after')
            if not after or after==params.get('after'): raise RuntimeError('Cannot safely paginate duplicate check')
            params['after']=after
        raise RuntimeError('Duplicate check exceeded pagination limit')

    def posts(self,now):
        start=(now-timedelta(days=now.weekday())).replace(hour=0,minute=0,second=0,microsecond=0)
        published=self.list_edge('posts',{'fields':'id,message,created_time','limit':100,'since':int(start.timestamp())})
        scheduled=self.list_edge('scheduled_posts',{'fields':'id,message,scheduled_publish_time','limit':100})
        return list({p['id']:p for p in published+scheduled}.values())

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--schedule',action='store_true')
    parser.add_argument('--one',action='store_true')
    parser.add_argument('--photo',action='store_true')
    parser.add_argument('--not-before')
    a=parser.parse_args(); now=datetime.now(TZ)
    stamp,eligible,skipped=load(ROOT,now,a.not_before)
    mode=os.getenv('FACEBOOK_ZIP_MODE') or 'grouped'
    hour=int(os.getenv('FACEBOOK_FIRST_POST_HOUR') or '9')
    interval=int(os.getenv('FACEBOOK_POST_INTERVAL_MINUTES') or '60')
    cap=int(os.getenv('FACEBOOK_MAX_WEEKLY_POSTS') or '14')
    if not 1<=cap<=14: raise ValueError('Weekly maximum must be 1 through 14')
    if not 0<=hour<=23 or not 15<=interval<=1440: raise ValueError('Invalid scheduling settings')
    year,week,_=now.isocalendar(); marker=f'#LPB{year}W{week:02d}'
    fb=Facebook(); fb.verify()
    covered,count,latest=existing_state(fb.posts(now),marker)
    groups=group_quotes(eligible,mode,covered)
    planned=groups[:min(max(0,cap-count),1 if a.one else cap)]
    slots=plan_slots(now,stamp,len(planned),hour,interval,latest) if planned else []
    OUT.mkdir(exist_ok=True)
    manifest={'collection':stamp.isoformat(),'mode':mode,'skipped':skipped,'already_covered':sorted(covered),'weekly_existing':count,'unscheduled_groups':groups[len(slots):],'posts':[]}
    def save():
        (OUT/'publication_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    save()
    for i,(zips,slot) in enumerate(zip(planned,slots),1):
        message,ranges=compose(zips,eligible,stamp,marker)
        path=OUT/f'{i:02d}_{zips[0]}.png'
        make_chart(ranges,zips,stamp,path)
        rec={'zips':zips,'scheduled_for':slot.isoformat(),'message':message,'status':'preview'}
        manifest['posts'].append(rec); save()
        print(f'\n{slot:%Y-%m-%d %I:%M %p %Z} | {zips}\n{message}')
        if not a.schedule: continue
        # Recheck both published and scheduled posts before every write. Never retry a POST.
        current=datetime.now(TZ)
        fresh_covered,fresh_count,_=existing_state(fb.posts(current),marker)
        if set(zips)&fresh_covered or fresh_count>=cap:
            raise RuntimeError('Weekly state changed; stop and preview again')
        if slot-current<timedelta(minutes=10) or slot-stamp>=timedelta(hours=24):
            raise RuntimeError('Schedule slot no longer safe; stop and preview again')
        rec['status']='request_pending'; save()
        params={'published':'false','scheduled_publish_time':str(int(slot.timestamp())),'unpublished_content_type':'SCHEDULED'}
        if a.photo:
            with path.open('rb') as image:
                result=fb.call(fb.page+'/photos',data={**params,'caption':message},files={'source':('weekly.png',image,'image/png')},post=True)
        else:
            result=fb.call(fb.page+'/feed',data={**params,'message':message},post=True)
        post_id=result.get('post_id') or result.get('id')
        if not post_id: raise RuntimeError('Missing publication ID; inspect Meta Business Suite before retrying')
        rec.update(status='accepted_unverified',response_id=post_id); save()
        for _ in range(5):
            candidates=fb.posts(datetime.now(TZ))
            matching=[p for p in candidates if (p.get('message') or '').strip()==message.strip() and p.get('scheduled_publish_time') and abs((scheduled_time(p['scheduled_publish_time'])-slot).total_seconds())<=60]
            if matching:
                rec.update(status='scheduled_verified',scheduled_post_id=matching[0]['id']); save(); break
            time.sleep(4)
        else: raise RuntimeError('Meta accepted request but schedule could not be verified. Inspect Business Suite before retrying.')
        print('Verified scheduled post:',rec['scheduled_post_id'])
    print('Skipped ZIPs:',skipped)
    print('Unscheduled groups:',manifest['unscheduled_groups'])
    if not a.schedule: print('Dry run: nothing scheduled or published.')
    if not slots: print('No eligible remaining slots/groups.')

if __name__=='__main__':
    try: main()
    except (ValueError,KeyError,RuntimeError,OSError) as e:
        print('Publisher stopped:',str(e) if isinstance(e,(ValueError,RuntimeError)) else type(e).__name__)
        raise SystemExit(1) from None
