"""Offline tests: no API credentials, no remote calls."""
import json
import tempfile
import unittest
from unittest.mock import patch
from io import BytesIO
from datetime import date, datetime, timedelta
from pathlib import Path
from evergreen_posts import Draft, TZ, load_batches, plan, slot_for
from evergreen_publish import run
from evergreen_retry_guard import previous_attempts, write_possible
from publisher_retry_guard import manifest_safe, market_step_skipped
from public_links import ENROLL, RENEWAL_FORM, BROKER_FOOTER, with_broker_footer
from PIL import Image
from evergreen_graphics import make_evergreen

NOW = datetime(2027,1,1,12,tzinfo=TZ)
MON = Draft(date(2027,1,4),'education','Compare your actual usage. '+ENROLL,'Compare your actual usage','education')
WED = Draft(date(2027,1,6),'renewal','Request a free reminder: '+RENEWAL_FORM+'\n'+ENROLL,'Request a free renewal reminder','renewal')


class FakeFacebook:
    page='123'
    def __init__(self, mode='ok'):
        self.mode=mode
        self.scheduled=[]
        self.published=[]
        self.requests=[]
        self.verified=False
    def verify(self):
        self.verified=True
    def list_edge(self,edge,params):
        return list(self.published if edge=='posts' else self.scheduled)
    def call(self,endpoint,data,post,files):
        assert self.verified and endpoint=='123/photos' and post
        assert data['published']=='false'
        assert files['source'][2]=='image/png'
        assert files['source'][1].read(8)==b'\x89PNG\r\n\x1a\n'
        self.requests.append(data)
        if self.mode=='fail': raise RuntimeError('uncertain mock failure')
        if self.mode=='ok':
            self.scheduled.append({'id':str(len(self.requests)), 'message':data['caption'],
                                   'scheduled_publish_time':data['scheduled_publish_time']})
        return {'id':str(len(self.requests))}


class TestEvergreen(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.batches=self.root/'batches'
        self.batches.mkdir()
        self.out=self.root/'out'
        self.fb=FakeFacebook()
    def batch(self, approved, drafts=(MON,WED)):
        (self.batches/'2027-01.json').write_text(json.dumps({'month':'2027-01','approved':approved,
          'posts':[{'date':d.day.isoformat(),'category':d.category,'caption':d.caption,'headline':d.headline or 'A valid sample headline','theme':d.theme if d.category!='renewal' else 'renewal'} for d in drafts]}))
    def publish(self,schedule=True):
        return run(self.fb,schedule,self.batches,self.out,clock=lambda:NOW,sleep=lambda x:None)
    def manifest(self):
        return json.loads((self.out/'publication_manifest.json').read_text())

    def test_pending_and_preview(self):
        self.batch(False)
        self.assertEqual(self.publish()['posts'],[])
        self.assertEqual(len(self.fb.requests),0)
        m=self.publish(False)
        self.assertEqual(len(m['posts']),2)
        self.assertFalse(m['posts'][0]['approved'])
        self.assertTrue((self.out/m['posts'][0]['image']).is_file())
        self.assertEqual(len(self.fb.requests),0)
    def test_render_failure_blocks_all_writes(self):
        self.batch(True)
        with patch("evergreen_publish.make_evergreen",side_effect=ValueError("bad graphic")):
            with self.assertRaises(ValueError): self.publish()
        self.assertEqual(self.fb.requests,[])
        self.assertTrue(manifest_safe(self.manifest()))

    def test_schedule_and_duplicate(self):
        self.batch(True)
        m=self.publish()
        self.assertEqual(len(self.fb.requests),2)
        self.assertTrue(all(p['status']=='scheduled_verified' for p in m['posts']))
        self.assertIn('#LPBE20270104',self.fb.requests[0]['caption'])
        self.assertTrue(all(p['caption'].count(BROKER_FOOTER)==1 for p in self.fb.requests))
        self.assertEqual(self.publish()['posts'],[])
        self.assertEqual(len(self.fb.requests),2)
    def test_footer_does_not_duplicate_old_or_new_captions(self):
        for caption in (MON.caption, with_broker_footer(MON.caption)):
            draft=Draft(MON.day,MON.category,caption,MON.headline,MON.theme)
            self.assertEqual(draft.message.count(BROKER_FOOTER),1)
            for existing_caption in (MON.caption, MON.caption+'\n\n'+MON.marker,
                                     with_broker_footer(MON.caption), draft.message):
                existing={'id':'already-scheduled','message':existing_caption,
                          'scheduled_publish_time':str(int(datetime(2027,1,4,11,tzinfo=TZ).timestamp()))}
                planned,skipped=plan([draft],[existing],NOW)
                self.assertEqual(planned,[])
                self.assertEqual(skipped[0]['reason'],'already_covered')

    def test_uncertain_post_is_not_safe(self):
        self.batch(True)
        self.fb.mode='fail'
        with self.assertRaises(RuntimeError): self.publish()
        self.assertEqual(len(self.fb.requests),1)
        self.assertFalse(manifest_safe(self.manifest()))
        self.fb.mode='invisible'
        with self.assertRaises(RuntimeError): self.publish()
        self.assertFalse(manifest_safe(self.manifest()))
        self.assertEqual(self.manifest()['posts'][0]['status'],'accepted_unverified')
    def test_lookahead_and_delay(self):
        self.assertEqual(slot_for(MON,NOW)[0],datetime(2027,1,4,11,tzinfo=TZ))
        self.assertEqual(slot_for(MON,datetime(2027,1,4,14,0,tzinfo=TZ))[0],
                         datetime(2027,1,4,14,30,tzinfo=TZ))
        self.assertEqual(slot_for(MON,datetime(2027,1,4,20,1,tzinfo=TZ))[0],
                         datetime(2027,1,5,11,tzinfo=TZ))
        self.assertIsNone(slot_for(MON,datetime(2027,1,6,8,tzinfo=TZ))[0])
        self.assertIsNone(slot_for(MON,NOW-timedelta(days=40))[0])
    def test_page_conflict_rate_independent_and_cap(self):
        rate={'id':'rate','message':'#LPB2027W01 #LPBZ79414','scheduled_publish_time':
              str(int(datetime(2027,1,8,11,tzinfo=TZ).timestamp()))}
        self.assertEqual(len(plan([MON,WED],[rate],NOW)[0]),2)
        conflict=dict(rate,scheduled_publish_time=str(int(datetime(2027,1,4,11,tzinfo=TZ).timestamp())))
        planned,skipped=plan([MON,WED],[conflict],NOW)
        self.assertEqual([p[0] for p in planned],[WED])
        self.assertEqual(skipped[0]['reason'],'slot_conflict')
        covered=[{'id':str(i),'message':f'#LPBE2027010{i}','scheduled_publish_time':
                  str(int(datetime(2027,1,5,9+i,tzinfo=TZ).timestamp()))} for i in (2,3)]
        self.assertEqual(plan([MON,WED],covered,NOW)[0],[])
    def test_reject_bad_batch(self):
        for bad in [Draft(MON.day,'education','Generic https://www.energyego.co/br/energyego '+ENROLL),
                    Draft(MON.day,'education','Reserved #LPBE20270105 '+ENROLL),
                    Draft(WED.day,'renewal','Missing form '+ENROLL)]:
            self.batch(True,(bad,))
            with self.assertRaises(ValueError): load_batches(self.batches)
        self.batch('yes')
        with self.assertRaises(ValueError): load_batches(self.batches)
    def test_graphics_render(self):
        approved,pending=load_batches(Path(__file__).parent/'content'/'batches')
        for draft in approved+pending:
            path=make_evergreen(draft,self.out/(draft.day.isoformat()+'.png'))
            with Image.open(path) as image:
                self.assertEqual(image.size,(1080,1080))
                self.assertEqual(image.format,'PNG')

    def test_repo_january_batch(self):
        approved,pending=load_batches(Path(__file__).parent/'content'/'batches')
        self.assertEqual(len([x for x in pending+approved if x.day.month==1 and x.day.year==2027]),8)
        january=[x for x in approved if x.day.month==1 and x.day.year==2027]
        self.assertEqual(len(january),8)
        self.assertTrue(all(d.caption.endswith(BROKER_FOOTER) and d.message.count(BROKER_FOOTER)==1 for d in january))
    def test_market_guard_requires_explicit_skip(self):
        name='Prepare or publish market update'
        for conclusion,expected in [('skipped',True),('failure',False),('success',False)]:
            response={'total_count':1,'jobs':[{'steps':[{'name':name,'conclusion':conclusion}]}]}
            with patch.dict('os.environ',{'GH_TOKEN':'test'}), patch('urllib.request.urlopen',return_value=BytesIO(json.dumps(response).encode())):
                self.assertEqual(market_step_skipped('owner/repo',1,1),expected)
        response={'total_count':1,'jobs':[{'steps':[]}]}
        with patch.dict('os.environ',{'GH_TOKEN':'test'}), patch('urllib.request.urlopen',return_value=BytesIO(json.dumps(response).encode())):
            self.assertFalse(market_step_skipped('owner/repo',1,1))

    def test_guard_attempts(self):
        runs=[{'id':1,'run_attempt':2,'status':'completed','conclusion':'success'},
              {'id':2,'run_attempt':1,'status':'completed','conclusion':'failure'},
              {'id':3,'run_attempt':1,'status':'completed','conclusion':'success'}]
        self.assertEqual(previous_attempts(runs,3,2),[(1,1),(2,1),(3,1)])
        self.assertTrue(write_possible([]))
        self.assertFalse(write_possible([{'steps':[{'name':'Prepare or schedule evergreen posts','conclusion':'skipped'}]}]))
        self.assertTrue(write_possible([{'steps':[{'name':'Prepare or schedule evergreen posts','conclusion':'failure'}]}]))

if __name__=='__main__': unittest.main()
