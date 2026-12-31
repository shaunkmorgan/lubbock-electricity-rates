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


## Evergreen Facebook content (separate from current rates)

The existing Facebook Publisher job can now schedule approved educational and renewal/savings photo posts with clickable links in the caption in the same runner. No new cron schedule, job, secret, paid API, or always-on server. Automatic execution retains the existing successful scheduled-collection trigger and `FACEBOOK_AUTO_PUBLISH=true` switch; the evergreen step is independent of the rate step's outcome once dependencies are installed. The existing rate validation, ZIP grouping, weekly rate cap, and receipt checks remain unchanged. The rate retry guard accepts a missing rate artifact only if GitHub explicitly confirms the market-write step was skipped; failed or uncertain rate writes still block retries.

### Monthly approval and preview
- On the 25th, prepare the following month's captions. Keep draft ideas in Markdown; the machine-readable queue is `content/batches/YYYY-MM.json`.
- January 2027 has eight approved graphics/captions; `approved: false` means **never write them to Meta**, including automatic runs. Each monthly batch has `month`, `approved` (boolean), and `posts` with `date`, `category`, `caption`, `headline` (8–105 characters) and `theme` (education, renewal, savings, moving). Dates are unique; Mondays are education and Wednesdays renewal/savings. Each caption includes the personalized enrollment URL and renewal captions also include the published reminder form.
- Review the exact batch. After Shaun explicitly approves the wording/dates, set that batch's `approved` to true and commit. Editing an approved batch requires new review; reset approval before changing it. Do not insert customer data or credentials.
- In Actions → Facebook Publisher → Run workflow (main), choose **evergreen-preview** to read Page state and preview both approved and pending drafts without publishing anything. The **evergreen-schedule** manual mode schedules approved posts only; it never runs the rate publisher. The default manual dry-run and rate-specific modes remain rate-only.
- A successful scheduled collection also automatically queues approved evergreen posts for up to 35 days ahead, so a missed collector run does not normally interrupt the next several weeks.
- Native scheduled time: 11:00 AM America/Chicago on Monday/Wednesday. If a previously missed slot can still be recovered, use a later safe time on the same day or the next Tuesday/Thursday (not Friday). Older posts expire instead of flooding the feed. Up to two evergreen posts in a calendar week, 12 per run; skip a slot within 60 minutes of another scheduled Page post. No stale rate figures in evergreen.
- The evergreen publisher renders original 1080×1080 PNGs with four branded palettes and submits each via the existing Meta photo scheduling path. Full captions and links remain unchanged. The existing rate graphics are untouched. No AI image API is used.

### Safeguards and troubleshooting
- Stable markers `#LPBEYYYYMMDD` identify each original evergreen date; check both published (45-day window) and scheduled posts before planning and again before every write. Rate-post markers remain separate.
- The preview artifact also includes every PNG with its filename, SHA-256, headline and theme in the manifest. For each Meta write, record pending, accepted/unverified, and scheduled/verified status in `evergreen-previews-<attempt>` (60-day retention). Do not retry a POST automatically. A request not verifiably scheduled stops the evergreen run.
- The retry guard inspects previous unsuccessful/superseded attempts in the 45-day window and fails closed if the evergreen write might have happened and the artifact is missing or uncertain. Manual scheduling uses the same guard. A dry-run remains possible without clearing the guard. If blocked, inspect the exact failed attempt and Meta Business Suite, then resolve the uncertainty with the maintainer before attempting another write. Do not delete scheduled posts to force a retry.
- Offline tests: `python -m unittest discover -v`. The new tests use a fake Meta Page, test missing/uncertain responses, no writes for unapproved drafts, repeat run behavior, date recovery, caps and link validation. Live Meta response behavior must still be confirmed via a controlled approved scheduling run.
