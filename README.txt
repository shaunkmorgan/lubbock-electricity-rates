EnergyEgo Rate Tracker v1.1
Replace scrape_rates.py in your existing folder with this version (keep results).
Run: python scrape_rates.py
Browser remains visible for validation. Requires Playwright and Chromium as before.
This version selects the largest plan table and checks its row count against Total Plans, corrects known provider names by plan family, and reads EFL URLs only from the contract summary cell. It stops without publishing a CSV if the catalog count does not match. Pagination is not implemented. Missing or dynamic EFL links require inspection of the saved JSON/HTML. No scheduling or remote uploads yet.
Please send the new CSV and, if links are missing or the run fails, the JSON diagnostics and terminal output. Live website behavior has not been tested by the author.
