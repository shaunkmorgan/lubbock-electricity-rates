"""Fail closed when an earlier unsuccessful publisher may have made a Meta write."""
import json
import os
import subprocess
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from market_posts import TZ


def unsuccessful_runs(runs, current_run):
    return [(r['id'],r['run_attempt']) for r in runs
            if str(r['id'])!=str(current_run) and r['status']=='completed'
            and r['conclusion'] not in ('success','skipped','neutral')]


def manifest_safe(manifest):
    # An empty manifest or previews prove no write was attempted; verification
    # plus the normal live duplicate check makes a previously verified write safe.
    return (isinstance(manifest,dict)
            and manifest.get('publishing_mode') in ('schedule','dry-run')
            and isinstance(manifest.get('posts'),list)
            and all(isinstance(p,dict) and p.get('status') in ('preview','scheduled_verified')
                    for p in manifest['posts']))


def market_step_skipped(repo, run_id, attempt):
    """Explicit evidence that the rate-writing step was skipped (e.g. evergreen-only mode)."""
    try:
        url=f'https://api.github.com/repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100'
        request=urllib.request.Request(url,headers={
            'Authorization':'Bearer '+os.environ['GH_TOKEN'],
            'Accept':'application/vnd.github+json'})
        with urllib.request.urlopen(request,timeout=30) as response:
            payload=json.load(response)
        jobs=payload['jobs']
        if len(jobs)!=payload['total_count'] or not jobs: return False
        steps=[step for job in jobs for step in job.get('steps',[])
               if step.get('name')=='Prepare or publish market update']
        return bool(steps) and all(step.get('conclusion')=='skipped' for step in steps)
    except (OSError,ValueError,KeyError,TypeError):
        return False


def attempt_safe(repo, run_id, attempt):
    # gh handles GitHub's artifact redirect/auth. Use a fresh temp directory;
    # never execute or trust arbitrary artifact code.
    with tempfile.TemporaryDirectory() as temp:
        result=subprocess.run(['gh','run','download',str(run_id),'--repo',repo,
                               '--name',f'facebook-previews-{attempt}','--dir',temp],
                              capture_output=True,timeout=60)
        if result.returncode: return market_step_skipped(repo,run_id,attempt)
        try:
            return manifest_safe(json.loads((Path(temp)/'publication_manifest.json').read_text()))
        except (OSError,ValueError): return False


def main():
    now=datetime.now(TZ)
    start=now.replace(hour=0,minute=0,second=0,microsecond=0).astimezone(timezone.utc)
    repo=os.environ['GITHUB_REPOSITORY']
    run_id=os.environ['GITHUB_RUN_ID']
    base=f'https://api.github.com/repos/{repo}/actions/workflows/facebook_publish.yml/runs'
    prior=[]
    for page in range(1,11):
        query=urllib.parse.urlencode({'branch':'main','created':'>='+start.isoformat(timespec='seconds').replace('+00:00','Z'),
                                      'per_page':100,'page':page})
        request=urllib.request.Request(base+'?'+query,headers={
            'Authorization':'Bearer '+os.environ['GH_TOKEN'],
            'Accept':'application/vnd.github+json'})
        with urllib.request.urlopen(request,timeout=30) as response:
            runs=json.load(response)['workflow_runs']
        prior.extend(unsuccessful_runs(runs,run_id))
        if len(runs)<100: break
    else:
        raise SystemExit('Cannot safely inspect earlier publisher runs; review manually.')
    # A GitHub rerun keeps its run ID. Inspect all previous attempts too.
    prior.extend((run_id,n) for n in range(1,int(os.environ['GITHUB_RUN_ATTEMPT'])))
    blocked=[(r,a) for r,a in prior if not attempt_safe(repo,r,a)]
    if blocked:
        raise SystemExit(f'Automatic publisher stopped: earlier uncertain publisher attempt(s): {blocked}. '
                         'Review Meta Business Suite and earlier manifests before manually running the publisher.')
    print(f'Checked {len(prior)} earlier unsuccessful attempt(s); no unresolved Meta write found.')


if __name__=='__main__':
    main()
