import os
import json
import urllib.request
import urllib.error

page_id = os.environ["FACEBOOK_PAGE_ID"]
token = os.environ["FACEBOOK_PAGE_ACCESS_TOKEN"]

url = (
    f"https://graph.facebook.com/{page_id}"
    "?fields=id,name"
)

request = urllib.request.Request(
    url,
    headers={"Authorization": f"Bearer {token}"}
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)

    if str(data.get("id")) != str(page_id):
        raise RuntimeError("Facebook Page ID does not match.")

    print("Facebook authentication successful.")
    print("Page name:", data.get("name"))
    print("Page ID:", data.get("id"))

except urllib.error.HTTPError as error:
    print(f"Facebook API request failed: HTTP {error.code}")
    raise SystemExit(1)

except Exception as error:
    print(type(error).__name__)
    raise SystemExit(1)