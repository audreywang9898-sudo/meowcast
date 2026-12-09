"""Production window and confirmed publication receipt guards."""
import base64
import json
import os
import sys
from datetime import date, datetime, time, timezone
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

CITIES = {"taipei": ("Asia/Taipei", "latest"),
          "melbourne": ("Australia/Melbourne", "latest/melbourne")}

def within_window(city, day, slot, now=None, *, manual=False):
    now = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(CITIES[city][0]))
    if now.date().isoformat() != day:
        return False
    local = now.time().replace(tzinfo=None)
    if slot == "0700":
        return time(6,45) <= local < time(16,20)
    if slot == "1630":
        # Taipei's manual auto-selector switches to evening at 16:00.
        # Permit that intentional early publish without changing cron windows,
        # Melbourne's window, or the same-local-date freshness check above.
        start = time(16,0) if manual and city == "taipei" else time(16,20)
        return start <= local
    return False

def receipt_already_published(e, city, day, slot):
    if not isinstance(e, dict) or e.get("status") != "published":
        raise ValueError("publication receipt missing or not confirmed")
    for key in ("media_id", "container_id", "run_id", "published_at", "date", "slot"):
        if not e.get(key):
            raise ValueError("missing receipt field: " + key)
    if e["slot"] != slot or e.get("city", city) != city:
        raise ValueError("receipt city/slot mismatch")
    published = datetime.fromisoformat(e["published_at"].replace("Z", "+00:00"))
    if published.tzinfo is None:
        raise ValueError("publication timestamp is not timezone-aware")
    recorded = date.fromisoformat(e["date"])
    requested = date.fromisoformat(day)
    if recorded > requested:
        raise ValueError("receipt newer than requested slot; refusing backward publish")
    return recorded == requested

def read_receipt(city, slot):
    prefix = CITIES[city][1]
    url = ("https://api.github.com/repos/audreywang9898-sudo/meowcast-media/"
           f"contents/{prefix}/published-evidence-{slot}.json?ref=main")
    token = os.environ.get("MEDIA_REPO_TOKEN", "")
    if not token:
        raise RuntimeError("MEDIA_REPO_TOKEN missing; fail closed")
    headers = {"Accept": "application/vnd.github+json",
               "Authorization": "Bearer " + token, "Cache-Control": "no-cache",
               "User-Agent": "meowcast-publication-guard"}
    with urlopen(Request(url, headers=headers), timeout=20) as r:
        data = json.load(r)
    return json.loads(base64.b64decode(data["content"]).decode("utf-8"))

def main():
    mode = sys.argv[1]
    city = os.environ["CITY"]
    day = os.environ["PUBLISH_DATE"]
    slot = os.environ["SLOT"]
    if mode == "window":
        manual = os.environ.get("GITHUB_EVENT_NAME") in ("workflow_dispatch", "push")
        if not within_window(city, day, slot, manual=manual):
            raise SystemExit(f"Expired or premature slot: {city} {day} {slot}; no publication")
        return
    if mode != "dedupe":
        raise SystemExit("Unknown guard mode")
    skip = receipt_already_published(read_receipt(city, slot), city, day, slot)
    print(f"{city} {day} {slot}: " + ("confirmed publication already exists" if skip else "previous-date receipt; eligible"))
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        out.write(f"skip={'true' if skip else 'false'}\n")

if __name__ == "__main__":
    main()

