import csv,json,tempfile,unittest
from pathlib import Path
from datetime import datetime,timedelta
from decimal import Decimal
from market_posts import *
from collection_guard import reusable_snapshot
from publisher_retry_guard import manifest_safe, unsuccessful_runs

class TestMarketPosts(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); (self.root/'data').mkdir()
        self.stamp=datetime(2026,12,18,6,20,tzinfo=TZ); self.now=self.stamp+timedelta(minutes=30)
        self.status=[]; self.rows=[]; self.summary={'collected_at':self.stamp.isoformat(),'zips':{}}
        for z in ('79414','79407','79416','79413'):
            ok=z!='79413'; n=2 if ok else 0
            self.status.append(dict(zip_code=z,status='ok' if ok else 'no_plans_confirmed',plan_count=n,run_at=self.stamp.isoformat()))
            terms={}
            if ok:
                for t,v in [(12,'14.0'),(24,'14.8' if z!='79416' else '15.1')]:
                    terms[str(t)]={'1000':{'rate':v,'change':None}}
                    self.rows.append(dict(zip_code=z,term_months=t,plan_type='Fixed',rate_1000=v,collected_at=self.stamp.isoformat()))
            self.summary['zips'][z]={'status':self.status[-1]['status'],'plan_count':n,'terms':terms}
        self.write()
        (self.root/'zip_codes.txt').write_text('79414\n79407\n79416\n79413\n')
    def tearDown(self): self.tmp.cleanup()
    def write(self):
        for name,rows in [('zip_status.csv',self.status),('all_zips_latest.csv',self.rows)]:
            with (self.root/'data'/name).open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
        (self.root/'data'/'market_summary.json').write_text(json.dumps(self.summary))
    def test_modes(self):
        stamp,e,skipped=load(self.root,self.now)
        self.assertEqual(group_quotes(e,'grouped'),[['79414','79407'],['79416']])
        self.assertEqual(len(group_quotes(e,'individual')),3)
        self.assertEqual(group_quotes(e,'single'),[['79414']])
        self.assertEqual(len(group_quotes(e,'citywide')),1)
        self.assertEqual(skipped,{'79413':'no_plans_confirmed'})
        msg,ranges=compose(group_quotes(e,'citywide')[0],e,stamp,'#LPB2026W51')
        self.assertEqual(ranges[24],(Decimal('14.8'),Decimal('15.1')))
        self.assertIn('14.8–15.1¢',msg); self.assertNotIn('79413',msg)
        self.assertIn(ENROLL,msg); self.assertIn(RENEWAL,msg)
        self.assertEqual(msg.count(BROKER_FOOTER),1)
        self.assertNotIn('/br/energyego',msg)
    def test_schedule(self):
        slots=plan_slots(self.now,self.stamp,14,9,60)
        self.assertEqual(len(slots),14); self.assertEqual(slots[0].hour,9); self.assertEqual(slots[-1].hour,22)
        self.assertEqual(plan_slots(self.now.replace(hour=21),self.stamp,14,9,60)[-1].hour,23)
        self.assertEqual(plan_slots(self.now,self.stamp,2,9,60,slots[3])[0].hour,13)
    def test_duplicates(self):
        marker='#LPB2026W51'
        state=existing_state([{'message':marker+' #LPBZ79414 #LPBZ79407','scheduled_publish_time':int(self.now.timestamp())},{'message':marker}],marker,self.stamp)
        self.assertEqual(state.covered,{'79414','79407'}); self.assertEqual(state.count,2)
        self.assertEqual(state.unknown_count,2)
        _,e,_=load(self.root,self.now)
        self.assertEqual(group_quotes(e,'grouped',state.covered),[['79416']])
    def test_stale(self):
        with self.assertRaises(ValueError): load(self.root,self.now+timedelta(days=1))
        with self.assertRaises(ValueError): load(self.root,self.now,self.now.isoformat())
    def test_mismatch(self):
        self.summary['zips']['79407']['terms']['12']['1000']['rate']='1'
        self.write()
        with self.assertRaises(ValueError): load(self.root,self.now)
    def test_primary_failure(self):
        self.status[0]['status']='error_retry_needed'; self.summary['zips']['79414']['status']='error_retry_needed'; self.write()
        with self.assertRaises(ValueError): load(self.root,self.now)
    def test_stale_quote(self):
        self.rows[0]['collected_at']=(self.stamp-timedelta(days=1)).isoformat(); self.write()
        with self.assertRaises(ValueError): load(self.root,self.now)

    def test_thursday_posts_do_not_block_friday(self):
        marker='#LPB2026W51'
        zips=['79401','79403','79404','79406','79407','79410','79411','79412','79413','79414','79415','79416','79423','79424']
        older=[{'message':'Rates collected December 17, 2026\n'+marker+' '+' '.join('#LPBZ'+z for z in group)}
               for group in (zips[:7],zips[7:])]
        state=existing_state(older,marker,self.stamp)
        self.assertEqual(state.covered,set()); self.assertEqual(state.count,2)
        self.assertEqual(state.older_count,2)
        _,e,_=load(self.root,self.now)
        self.assertEqual(len(group_quotes(e,'grouped',state.covered)),2)

    def test_same_day_recollection_remains_covered(self):
        marker='#LPB2026W51'
        _,e,_=load(self.root,self.now)
        msg,_=compose(['79414','79407'],e,self.stamp,marker)
        self.assertIn('#LPBC20261218',msg)
        new_stamp=self.stamp+timedelta(hours=3)
        state=existing_state([{'message':msg}],marker,new_stamp)
        self.assertEqual(state.covered,{'79414','79407'})
        self.assertEqual(state.count,1)
        self.assertEqual(group_quotes(e,'grouped',state.covered),[['79416']])

    def test_old_pending_and_mismatched_marker_block(self):
        marker='#LPB2026W51'
        old={'message':'Rates collected December 17, 2026\n'+marker+' #LPBZ79414',
             'scheduled_publish_time':int(self.now.timestamp())}
        conflict={'message':'Rates collected December 17, 2026\n'+marker+' #LPBC20261218 #LPBZ79407'}
        state=existing_state([old,conflict],marker,self.stamp)
        self.assertEqual(state.covered,{'79414','79407'})
        self.assertEqual(state.older_pending,1); self.assertEqual(state.unknown_count,1)

    def test_no_yesterday_rates_even_under_24h(self):
        with self.assertRaises(ValueError): load(self.root,self.stamp+timedelta(hours=19))
        self.assertEqual(plan_slots(self.stamp+timedelta(hours=19),self.stamp,1,9,60),[])

    def test_delay_and_final_slot(self):
        noon=self.now.replace(hour=12,minute=5)
        self.assertEqual(plan_slots(noon,self.stamp,1,9,60)[0].hour,13)
        late=noon.replace(hour=23,minute=15)
        self.assertEqual(plan_slots(late,self.stamp,2,9,60),[late+timedelta(minutes=20)])
        self.assertEqual(plan_slots(late.replace(minute=45),self.stamp,1,9,60),[])

    def test_guard_reuses_complete_and_retries_partial(self):
        self.assertEqual(reusable_snapshot(self.root,self.now),self.stamp)
        (self.root/'zip_codes.txt').write_text('79414\n79407\n79416\n79413\n79415')
        with self.assertRaises(ValueError): reusable_snapshot(self.root,self.now)
        (self.root/'zip_codes.txt').write_text('79414\n79407\n79416\n79413')
        self.status[-1]['status']='error_retry_needed'
        self.summary['zips']['79413']['status']='error_retry_needed'
        self.write()
        with self.assertRaises(ValueError): reusable_snapshot(self.root,self.now)

    def test_receipt_fresh_and_reused(self):
        receipt={'collected_at':self.stamp.isoformat(),'reused':False}
        verify_collection_receipt(receipt,self.stamp,(self.stamp-timedelta(minutes=1)).isoformat())
        with self.assertRaises(ValueError): verify_collection_receipt(receipt,self.stamp,self.now.isoformat())
        receipt['reused']=True
        verify_collection_receipt(receipt,self.stamp,self.now.isoformat())
        with self.assertRaises(ValueError): verify_collection_receipt(receipt,self.stamp+timedelta(minutes=1),self.now.isoformat())
        with self.assertRaises(ValueError): verify_collection_receipt(receipt,self.stamp,(self.now+timedelta(days=1)).isoformat())

    def test_uncertain_retry_guard(self):
        for status in ('request_pending','accepted_unverified','unknown'):
            self.assertFalse(manifest_safe({'publishing_mode':'schedule','posts':[{'status':status}]}))
        self.assertFalse(manifest_safe({'posts':[]}))
        self.assertTrue(manifest_safe({'publishing_mode':'schedule','posts':[]}))
        self.assertTrue(manifest_safe({'publishing_mode':'schedule','posts':[{'status':'scheduled_verified'},{'status':'preview'}]}))
        self.assertEqual(unsuccessful_runs([
            {'id':1,'run_attempt':1,'status':'completed','conclusion':'failure'},
            {'id':2,'run_attempt':1,'status':'completed','conclusion':'success'},
            {'id':3,'run_attempt':2,'status':'completed','conclusion':'cancelled'},
            {'id':4,'run_attempt':1,'status':'in_progress','conclusion':None}],4),[(1,1),(3,2)])

if __name__=='__main__': unittest.main()
