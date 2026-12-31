"""Schedule approved branded photo posts through the existing verified Meta client."""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from evergreen_posts import TZ, LOOKBACK, LEAD, HORIZON, load_batches, plan
from market_posts import scheduled_time
from evergreen_graphics import make_evergreen
import hashlib

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'evergreen_previews'

def page_posts(fb, now):
    published = fb.list_edge('posts', {'fields':'id,message,created_time','limit':100,
                                      'since':int((now-LOOKBACK).timestamp())})
    scheduled = fb.list_edge('scheduled_posts', {'fields':'id,message,scheduled_publish_time','limit':100})
    return list({p['id']:p for p in published+scheduled}.values())

def run(fb, schedule, directory, out, clock=lambda:datetime.now(TZ), sleep=time.sleep):
    out.mkdir(parents=True, exist_ok=True)
    manifest = {'publishing_mode':'schedule' if schedule else 'dry-run', 'posts':[]}
    def save():
        (out/'publication_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    save()
    approved, pending = load_batches(directory)
    now = clock()
    manifest['unapproved_dates'] = [d.day.isoformat() for d in pending if d.day >= now.date()]
    if not approved and schedule:
        manifest['no_action_reason'] = 'No approved batch; no Meta writes'
        save()
        return manifest
    fb.verify()
    # Dry runs include pending proposals, but they can never enter the write path.
    goals = approved if schedule else sorted(approved+pending,key=lambda d:d.day)
    planned, skipped = plan(goals,page_posts(fb,now),now)
    manifest['skipped'] = skipped
    manifest['posts'] = [{'date':d.day.isoformat(),'marker':d.marker,'message':d.message,
                          'scheduled_for':slot.isoformat(),'timing':reason,
                          'approved':d in approved,'status':'preview'} for d,slot,reason in planned]
    # Render every preview before the first Meta write; an image failure cannot partially publish a batch.
    for rec,(d,slot,reason) in zip(manifest['posts'],planned):
        path = make_evergreen(d,out/f'{d.day.isoformat()}.png')
        rec.update(image=path.name,image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),headline=d.headline,theme=d.theme)
    save()
    for rec,(d,slot,reason) in zip(manifest['posts'],planned):
        print(f"{slot:%Y-%m-%d %H:%M %Z} | {d.marker} | {'approved' if rec['approved'] else 'draft'}")
        if not schedule: continue
        current = clock()
        # Re-check against current Page state and remaining lead time immediately before the only POST.
        fresh,_ = plan([d],page_posts(fb,current),current)
        # Re-evaluate recovery rounding strictly; don't silently change an already previewed slot.
        if not fresh or fresh[0][1] != slot or not LEAD <= slot-current <= HORIZON:
            raise RuntimeError('Evergreen state changed; stop and review before retrying')
        rec['status'] = 'request_pending'
        save()
        with (out/rec['image']).open('rb') as image:
            result = fb.call(fb.page+'/photos',data={'published':'false','scheduled_publish_time':str(int(slot.timestamp())),
                             'unpublished_content_type':'SCHEDULED','caption':d.message},
                             files={'source':(rec['image'],image,'image/png')},post=True)
        post_id = result.get('post_id') or result.get('id')
        if not post_id: raise RuntimeError('Missing publication ID; review Meta Business Suite')
        rec.update(status='accepted_unverified', response_id=post_id)
        save()
        for _ in range(5):
            matches = [p for p in page_posts(fb,clock()) if (p.get('message') or '').strip()==d.message
                       and p.get('scheduled_publish_time')
                       and abs((scheduled_time(p['scheduled_publish_time'])-slot).total_seconds())<=60]
            if len(matches)==1:
                rec.update(status='scheduled_verified',scheduled_post_id=matches[0]['id'])
                save()
                break
            sleep(4)
        else: raise RuntimeError('Evergreen schedule not verified; inspect Meta Business Suite before retrying')
    if not schedule: print('Dry run; nothing written to Facebook.')
    print('Verified evergreen schedules:',sum(p['status']=='scheduled_verified' for p in manifest['posts']))
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--schedule',action='store_true')
    args=p.parse_args()
    from facebook_publish import Facebook
    try:
        run(Facebook(),args.schedule,ROOT/'content'/'batches',OUT)
    except (ValueError,KeyError,RuntimeError,OSError) as e:
        print('Evergreen stopped:',str(e) if isinstance(e,RuntimeError) else type(e).__name__)
        raise SystemExit(1) from None
