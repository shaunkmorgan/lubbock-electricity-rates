# Lubbock Power Broker — rate tracker v2

Collects the public EnergyEgo enrollment catalog for ZIP 79414. No credentials, customer records, or enrollment actions. Confirm automated collection and redistribution are permitted before activating. Public repository contents and rate history are visible to anyone; use a private repository if you prefer, but its raw feed will not be anonymously readable by ChatGPT.

## Setup
1. Create a new empty GitHub repository named `lubbock-electricity-rates` (public only if you want the public data feed). Do not initialize with a README.
2. Extract this ZIP. Open the extracted folder in VS Code. In the terminal run the commands below, replacing YOUR-USERNAME.

```sh
git init -b main
git add .
git commit -m "Initial EnergyEgo rate tracker"
git remote add origin https://github.com/YOUR-USERNAME/lubbock-electricity-rates.git
git push -u origin main
```

3. On GitHub open Actions > Collect EnergyEgo rates > Run workflow > main > Run workflow. Enable Actions if prompted. If workflow cannot push, check Settings > Actions > General and any organization or branch restrictions on workflow write access.
4. Open the run logs. Confirm the count matches the live catalog and provider names/rates match a manual spot check. Inspect data/latest.csv and data/history.csv for fresh timestamps. The included Dec 15 CSV is a baseline, not proof that a cloud run worked.
5. For a public repo, open `https://raw.githubusercontent.com/YOUR-USERNAME/lubbock-electricity-rates/main/data/latest.csv` and `https://raw.githubusercontent.com/YOUR-USERNAME/lubbock-electricity-rates/main/data/history.csv` in an incognito browser. Send those URLs to ChatGPT to test retrieval before changing the weekly report. No API keys required.

## Schedule and safeguards
Friday at 6:17 AM America/Chicago, with guarded backup attempts at 8:37 AM and 11:23 AM, plus manual dispatch. GitHub may delay or drop scheduled runs. Scheduled attempts reuse an already complete, validated same-day snapshot; missing/partial data triggers a new collection. Manual collection always obtains fresh quotes. Every successful scheduled collection/reuse produces a public timestamp receipt for the publisher and deploys the dashboard. A failed scrape retries once after one minute; if both fail, no data is committed. The scraper checks the page's reported catalog count and duplicates. The publication step checks timestamp, ZIP, rate values and duplicate quote identity. Results/ diagnostics stay local to the runner and are not published. No EFL contents are downloaded or verified; links are included as displayed. If GitHub is blocked by the site, use your proven local scraper instead; do not bypass restrictions. A successful scrape creates a timestamped snapshot; latest.csv and history.csv are rebuilt from snapshots. Dec 11 was not seeded because v1 had duplicate rows and incorrect provider labels. Scheduled collection continues until you disable it (independent of the 90-day ChatGPT report).

## Local test (optional)
```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python scrape_rates.py
python publish_rates.py
```

If the workflow fails, check Actions logs. Public repositories may have scheduled workflows disabled after 60 days without activity. Check the latest collection timestamp before relying on any report. No paid API is used.

## Facebook publisher: delay recovery and duplicate protection
- Automatic publishing remains enabled only for successful scheduled collection workflows on main and when `FACEBOOK_AUTO_PUBLISH=true`. Manual dispatch defaults to dry-run; choose `schedule-one-photo` or `schedule-photo` only after reviewing the preview and Meta Business Suite. Manual collection alone does not auto-publish.
- The publisher verifies the triggering collection receipt, latest validated snapshot, same-day freshness, primary ZIP, exact Page ID/name, existing posts, weekly posting cap and safe scheduling intervals. It cannot publish yesterday's snapshot, even if it is under 24 hours old. The first slot is 9 AM (or configured hour), otherwise the next available future slot with sufficient lead time; no next-day advertisements. Delay near midnight may allow a last same-day slot.
- The weekly marker `#LPB<year>W<week>` still counts all real posts toward the cap. The new collection-date marker `#LPBCYYYYMMDD` and dated legacy captions prevent a previous day's published test from blocking today's update. Same-day reruns/recollections still cannot repeat covered ZIPs. Undated, contradictory, or older pending posts block overlapping ZIPs until reviewed; the app never deletes or cancels posts.
- Backups may retry the publisher after a missing run or a verified-safe earlier failure. Before an automatic retry, earlier unsuccessful runs are inspected for manifests showing only previews or verified posts; an absent or uncertain manifest stops automatic publishing for manual review. Never blindly rerun after an unverified POST.
- The `facebook-previews-<attempt>` artifact contains the publication manifest with collection timestamp, duplicate state, weekly cap, planned/unscheduled groups, explicit no-action reason, and per-post verification. It also contains charts when any groups were planned. Public logs report HTTP operation and numeric Meta code/subcode only, never credentials or raw error text.

Run offline unit/integration tests with `python -m unittest discover -v`. These use fixtures and mocked Meta calls and never make live Facebook requests.


## Customer conversion and renewal reminders
The dashboard and weekly Facebook caption now point to the personalized broker page and the published renewal reminder form directly. The collected rates and publication safeguards are unchanged.

**One-time private Google Form setup:**
1. Sign in to the intended Google account at https://script.google.com/home and create a new project.
2. Copy the contents of `setup/renewal_reminders.gs` into Code.gs; save and run `createRenewalReminderSystem`. Review the Google permission prompt. The script creates an unpublished Form and a private Sheet; it does not send messages or install triggers. If partially initialized, inspect existing files and Script Properties instead of blindly rerunning.
3. Open the Form edit URL shown in the execution log. Review questions and settings; publish the form with responder access for anyone with the link (not editor access). Ensure response summary and sign-in requirements are off. Keep the Sheet private. Test the responder link signed out and check the response reaches the private sheet; remove your test response from both if desired.
4. Share the **public responder URL only** with the dashboard maintainer. Set `RENEWAL_FORM` in `public_links.py` and run `python refresh_dashboard.py` to regenerate the current dashboard HTML without fetching rates. The current responder URL is configured; the phone/text fallback is used only if the form URL is unset.
5. Review the private queue regularly, confirm contract details and consent before follow-up, and honor opt-outs. No automated email is enabled. Never commit personal data to this public repo.

`content/evergreen_drafts.md` holds optional educational and renewal-focused drafts for later review and scheduling. No new workflow, schedule, posting limit or paid service has been added.
