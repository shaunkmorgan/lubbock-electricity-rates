import csv,json,tempfile,unittest
from pathlib import Path
from datetime import datetime,timedelta
from decimal import Decimal
from market_posts import *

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
    def test_schedule(self):
        slots=plan_slots(self.now,self.stamp,14,9,60)
        self.assertEqual(len(slots),14); self.assertEqual(slots[0].hour,9); self.assertEqual(slots[-1].hour,22)
        self.assertEqual(plan_slots(self.now.replace(hour=21),self.stamp,14,9,60)[-1].hour,23)
        self.assertEqual(plan_slots(self.now,self.stamp,2,9,60,slots[3])[0].hour,13)
    def test_duplicates(self):
        marker='#LPB2026W51'
        covered,count,last=existing_state([{'message':marker+' #LPBZ79414 #LPBZ79407','scheduled_publish_time':int(self.now.timestamp())},{'message':marker}],marker)
        self.assertEqual(covered,{'79414','79407'}); self.assertEqual(count,2)
        _,e,_=load(self.root,self.now)
        self.assertEqual(group_quotes(e,'grouped',covered),[['79416']])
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

if __name__=='__main__': unittest.main()
