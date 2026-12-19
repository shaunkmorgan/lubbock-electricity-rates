"""Offline publisher integration tests: no network, credentials or actual posts."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import ModuleType
from unittest.mock import patch
from market_posts import TZ
import test_market_posts


class FakeDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026,12,18,12,5,tzinfo=TZ).astimezone(tz)


class FakeFacebook:
    page='123'
    def __init__(self,existing):
        self.existing=existing
        self.requests=[]
    def verify(self): pass
    def posts(self,now): return list(self.existing)
    def call(self,endpoint,*,data,files=None,post=False):
        assert endpoint=='123/photos' and post and files is not None
        self.requests.append(data)
        self.existing.append({'id':f'new{len(self.requests)}','message':data['caption'],
                              'scheduled_publish_time':data['scheduled_publish_time']})
        return {'id':f'new{len(self.requests)}'}


class PublisherIntegration(unittest.TestCase):
    def setUp(self):
        # Reuse the small, validated fixture from the pure tests.
        self.fixture=test_market_posts.TestMarketPosts()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.root=self.fixture.root
        self.out=self.root/'facebook_previews'
        # Import a private module copy with stubs for external dependencies.
        req=ModuleType('requests')
        req.RequestException=type('RequestException',(Exception,),{})
        graphics=ModuleType('facebook_graphics')
        graphics.make_chart=lambda ranges,zips,stamp,path:path.write_bytes(b'fake chart')
        with patch.dict(sys.modules,{'requests':req,'facebook_graphics':graphics}):
            spec=importlib.util.spec_from_file_location('publisher_under_test',
                    Path(__file__).with_name('facebook_publish.py'))
            self.pub=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.pub)
        self.fb=FakeFacebook([{'id':'old','message':'Rates collected December 17, 2026\n'
                              '#LPB2026W51 #LPBZ79414 #LPBZ79407 #LPBZ79416',
                              'created_time':'2026-12-17T12:00:00-06:00'}])
    def run_publisher(self,args,cap='14'):
        settings={'FACEBOOK_ZIP_MODE':'grouped','FACEBOOK_FIRST_POST_HOUR':'9',
                  'FACEBOOK_POST_INTERVAL_MINUTES':'60','FACEBOOK_MAX_WEEKLY_POSTS':cap}
        with patch.multiple(self.pub,ROOT=self.root,OUT=self.out,
                            Facebook=lambda:self.fb,datetime=FakeDateTime), \
             patch.object(sys,'argv',['facebook_publish.py']+args), \
             patch.dict(os.environ,settings):
            self.pub.main()
        return json.loads((self.out/'publication_manifest.json').read_text())

    def test_friday_publish_and_same_day_retry(self):
        manifest=self.run_publisher(['--schedule','--one','--photo'])
        self.assertEqual(len(self.fb.requests),1)
        self.assertEqual(manifest['weekly_existing'],1)
        self.assertEqual(manifest['older_collection_posts'],1)
        self.assertEqual(manifest['posts'][0]['status'],'scheduled_verified')
        self.assertEqual(manifest['posts'][0]['scheduled_for'],'2026-12-18T13:00:00-06:00')
        self.assertIn('#LPBC20261218',self.fb.requests[0]['caption'])
        # One remaining group may be published later, but covered ZIPs cannot repeat.
        manifest=self.run_publisher(['--schedule','--one','--photo'])
        self.assertEqual(len(self.fb.requests),2)
        self.assertEqual(manifest['posts'][0]['zips'],['79416'])
        manifest=self.run_publisher(['--schedule','--one','--photo'])
        self.assertEqual(len(self.fb.requests),2)
        self.assertEqual(manifest['posts'],[])
        self.assertIn('already covered',manifest['no_action_reason'])

    def test_weekly_cap_still_counts_prior_day(self):
        manifest=self.run_publisher(['--schedule','--photo'],cap='1')
        self.assertEqual(len(self.fb.requests),0)
        self.assertEqual(manifest['no_action_reason'],'Weekly posting cap reached')

    def test_dry_run_does_not_write(self):
        manifest=self.run_publisher(['--photo'])
        self.assertEqual(len(self.fb.requests),0)
        self.assertTrue(all(p['status']=='preview' for p in manifest['posts']))


if __name__=='__main__': unittest.main()
