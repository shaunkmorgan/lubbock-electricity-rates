# Version 2.2 — analytics and read-only MCP

Copy analytics.py and mcp_service/ into your existing repository. Do not replace data/, scraper, or workflow. In .github/workflows/collect.yml add one step immediately after `- run: python collect_all.py` and before the commit step, at the same indentation:

    - run: python analytics.py

The existing `git add data/ index.html` and Pages copy of data/ already include both new files. Commit and push, manually run the workflow. Check data/market_summary.json and data/facebook_draft.txt on GitHub. The history comparison uses the newest successful observation at least six days older; the actual prior timestamp is included, so gaps may be longer than a week. No prior data means null, not zero. Existing dashboard is unchanged.

## MCP deployment (optional, after verifying the feed)
Create a Render web service from the same repository, root directory `mcp_service`, Python runtime, build command `pip install -r requirements.txt`, start command `python server.py`. Free tier if available. The service exposes public pricing only, with no credentials or write tools. Endpoint: your Render service URL + `/mcp`. Test with MCP Inspector using streamable HTTP, then connect as a custom plugin in ChatGPT if supported by your account. This example intentionally has no authentication because it serves only public data; do not add private data. If your connector requires OAuth or authentication, stop and configure supported authentication before connecting. Free hosting can sleep and may have usage limitations. Verify scheduled-task access separately before changing the existing automation.

## Facebook
The workflow generates a draft only. No credentials, posting or ads. Review data/facebook_draft.txt after the run. To enable direct publishing later, use Meta's official Page Feed API with a Page access token and appropriate permissions (pages_manage_posts and applicable related permissions). Meta app setup/review may be required. Store tokens in GitHub Actions secrets, never in the public repository. Add a separate opt-in publishing workflow with a fresh-data check, one post per week, a manual test and a durable record of successful post IDs before enabling unattended publication. Do not retry an ambiguous posting failure blindly. No paid ad spending is part of this upgrade.
