import argparse
import time

from scraper import fetch_onion, extract_text, find_keywords
from alerts import send_alert
from db import preferences, record_check
from config import ONION_SITES, KEYWORDS


def run():
    notify_matches, notify_failures = preferences()
    failures = 0
    for number, site in enumerate(ONION_SITES, 1):
        html = fetch_onion(site)
        if not html or not html.strip():
            record_check(site, None)
            print(f"Source {number} failed.")
            failures += 1
            continue
        matches = find_keywords(extract_text(html), KEYWORDS)
        new = record_check(site, matches)
        print(f"Source {number}: {len(new)} new alerts.")
        if new and notify_matches:
            send_alert(f"{len(new)} new keyword alerts. Review your local dashboard.")
    if failures and notify_failures:
        send_alert(f'{failures} source checks failed during this run.')


def schedule(minutes):
    while True:
        run()
        time.sleep(minutes * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--every", type=int, metavar="MINUTES",
                        help="Repeat after each completed check (5-1440 minutes)")
    interval = parser.parse_args().every
    if interval is None:
        run()
    elif not 5 <= interval <= 1440:
        parser.error("Choose an interval between 5 and 1440 minutes.")
    else:
        try:
            schedule(interval)
        except KeyboardInterrupt:
            print("Schedule stopped.")
