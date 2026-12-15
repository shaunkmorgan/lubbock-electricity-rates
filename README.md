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
Friday 6:17 AM America/Chicago, plus manual dispatch. GitHub may delay runs. A failed scrape retries once after one minute; if both fail, no data is committed. The scraper checks the page's reported catalog count and duplicates. The publication step checks timestamp, ZIP, rate values and duplicate quote identity. Results/ diagnostics stay local to the runner and are not published. No EFL contents are downloaded or verified; links are included as displayed. If GitHub is blocked by the site, use your proven local scraper instead; do not bypass restrictions. A successful scrape creates a timestamped snapshot; latest.csv and history.csv are rebuilt from snapshots. Dec 11 was not seeded because v1 had duplicate rows and incorrect provider labels. Scheduled collection continues until you disable it (independent of the 90-day ChatGPT report).

## Local test (optional)
```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python scrape_rates.py
python publish_rates.py
```

If the workflow fails, check Actions logs. Public repositories may have scheduled workflows disabled after 60 days without activity. Check the latest collection timestamp before relying on any report. No paid API is used.
