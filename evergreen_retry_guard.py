"""Refuse evergreen writes after a potentially uncertain attempt in the scheduling horizon."""
import json
import os
import subprocess
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from market_posts import TZ
from publisher_retry_guard import manifest_safe
from evergreen_posts import load_batches, slot_for

STEP = 'Prepare or schedule evergreen posts'
LOOKBACK_DAYS = 45  # exceeds 35-day schedule window + 1-day recovery


def get(path, params=None):
    url = 'https://api.github.com/repos/'+os.environ['GITHUB_REPOSITORY']+'/'+path
    if params: url += '?'+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],
                                           'Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req,timeout=30) as response:
        return json.load(response)


def previous_attempts(runs, current_id, current_attempt):
    result = []
    for run in runs:
        if str(run['id']) == str(current_id): continue
        n = int(run['run_attempt'])
        # Inspect every earlier attempt, including reruns whose final attempt succeeded.
        result.extend((run['id'],a) for a in range(1,n))
        if run['status']=='completed' and run['conclusion'] not in ('success','skipped','neutral'):
            result.append((run['id'],n))
        elif run['status']!='completed' and run['status'] not in ('queued','waiting','pending','requested'):
            raise RuntimeError('Earlier publisher run still active; retry later')
    result.extend((current_id,a) for a in range(1,current_attempt))
    return list(dict.fromkeys(result))


def write_possible(jobs):
    """Missing jobs are ambiguous. A known skipped/unstarted step cannot write."""
    if not jobs or any(not isinstance(job.get('steps'),list) for job in jobs): return True
    steps = [step for job in jobs for step in job.get('steps',[]) if step.get('name')==STEP]
    # Pre-feature runs and jobs that never reached this step have no such step.
    if not steps: return False
    return any(s.get('conclusion')!='skipped' for s in steps)


def safe_attempt(run_id, attempt):
    path=f'actions/runs/{run_id}/attempts/{attempt}/jobs'
    jobs=[]
    for page in range(1,11):
        batch=get(path,{'per_page':100,'page':page})['jobs']
        jobs.extend(batch)
        if len(batch)<100: break
    else: return False
    if not write_possible(jobs): return True
    with tempfile.TemporaryDirectory() as temp:
        result=subprocess.run(['gh','run','download',str(run_id),'--repo',os.environ['GITHUB_REPOSITORY'],
                               '--name',f'evergreen-previews-{attempt}','--dir',temp],
                              capture_output=True,timeout=60)
        if result.returncode: return False
        try:
            return manifest_safe(json.loads((Path(temp)/'publication_manifest.json').read_text()))
        except (OSError,ValueError): return False


def main():
    now=datetime.now(TZ)
    approved,_=load_batches(Path(__file__).resolve().parent/'content'/'batches')
    if not any(slot_for(d,now)[0] is not None for d in approved):
        print('No approved evergreen posts in scheduling window; no writes possible.')
        return
    start=(now-timedelta(days=LOOKBACK_DAYS)).astimezone(timezone.utc)
    runs=[]
    for page in range(1,11):
        batch=get('actions/workflows/facebook_publish.yml/runs',
                  {'branch':'main','created':'>='+start.isoformat(timespec='seconds').replace('+00:00','Z'),
                   'per_page':100,'page':page})['workflow_runs']
        runs.extend(batch)
        if len(batch)<100: break
    else: raise RuntimeError('Too many prior runs to inspect safely')
    attempts=previous_attempts(runs,os.environ['GITHUB_RUN_ID'],int(os.environ['GITHUB_RUN_ATTEMPT']))
    blocked=[(r,a) for r,a in attempts if not safe_attempt(r,a)]
    if blocked:
        raise RuntimeError(f'Uncertain evergreen attempt(s): {blocked}. Review Meta and manifests; do not blindly retry.')
    print(f'Checked {len(attempts)} earlier unsuccessful or superseded evergreen attempts.')

if __name__=='__main__':
    try: main()
    except Exception as error:
        print('Evergreen retry guard stopped:',str(error) if isinstance(error,RuntimeError) else type(error).__name__)
        raise SystemExit(1) from None
