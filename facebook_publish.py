import os
import json
import argparse
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

PAGE_ID = os.environ["FACEBOOK_PAGE_ID"]
TOKEN = os.environ["FACEBOOK_PAGE_ACCESS_TOKEN"]

BASE_URL = "https://graph.facebook.com"
DRAFT_FILE = Path("data/facebook_draft.txt")
TIMEZONE = ZoneInfo("America/Chicago")


def facebook_request(endpoint, params=None, method="GET"):
    url = f"{BASE_URL}/{endpoint}"
    headers = {"Authorization": f"Bearer {TOKEN}"}
    data = None

    if params:
        encoded = urllib.parse.urlencode(params)

        if method == "GET":
            url += "?" + encoded
        else:
            data = encoded.encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method=method
    )

    try:
        with urllib.request.urlopen(
            request, timeout=30
        ) as response:
            return json.load(response)

    except urllib.error.HTTPError as error:
        print(f"Facebook API error: HTTP {error.code}")
        raise SystemExit(1)


def verify_page():
    result = facebook_request(
        PAGE_ID,
        {"fields": "id,name"}
    )

    if result.get("name") != "Lubbock Power Broker":
        raise RuntimeError("Unexpected Facebook Page.")

    print("Verified Page:", result["name"])


def check_duplicate(marker):
    endpoint = f"{PAGE_ID}/posts"

    result = facebook_request(
        endpoint,
        {
            "fields": "id,message,created_time",
            "limit": 100
        }
    )

    for post in result.get("data", []):
        if marker in post.get("message", ""):
            return True

    return False


def publish(message):
    result = facebook_request(
        f"{PAGE_ID}/feed",
        {"message": message},
        method="POST"
    )

    post_id = result.get("id")

    if not post_id:
        raise RuntimeError("Facebook did not return a post ID.")

    print("Facebook post published successfully.")
    print("Post ID:", post_id)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--publish",
        action="store_true"
    )

    parser.add_argument(
        "--test",
        action="store_true"
    )

    args = parser.parse_args()

    verify_page()

    now = datetime.now(TIMEZONE)
    year, week, _ = now.isocalendar()

    if args.test:
        marker = f"LPB-TEST-{year}-W{week:02d}"

        message = (
            "⚡ Lubbock Power Broker Update\n\n"
            "We're working on a new weekly electricity "
            "market update to help Lubbock residents "
            "stay informed about available electricity "
            "rates and contract options.\n\n"
            "More updates coming soon!\n\n"
            "Compare electricity plans here:\n"
            "https://www.energyego.co/br/lubbockpowerbroker"
        )

    else:
        marker = f"LPB-{year}-W{week:02d}"

        if not DRAFT_FILE.exists():
            raise RuntimeError("Facebook draft is missing.")

        message = DRAFT_FILE.read_text(
            encoding="utf-8"
        ).strip()

        if not message:
            raise RuntimeError("Facebook draft is empty.")

    message += f"\n\n#{marker.replace('-', '')}"
    marker = "#" + marker.replace("-", "")

    if check_duplicate(marker):
        print("This update has already been published.")
        return

    print("\n--- FACEBOOK POST PREVIEW ---\n")
    print(message)
    print("\n--- END PREVIEW ---\n")

    if not args.publish:
        print("Dry run complete. Nothing was published.")
        return

    # Regular market updates remain disabled
    # until data freshness validation is installed.
    if not args.test:
        raise RuntimeError(
            "Automatic market publishing is not enabled yet."
        )

    publish(message)


if __name__ == "__main__":
    main()