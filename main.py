from scraper import fetch_onion, extract_text, find_keywords
from alerts import send_alert
from db import init_db, save_alert
from config import ONION_SITES, KEYWORDS

print(f"[DEBUG] Loaded keywords: {KEYWORDS}")

def run():
    init_db()
    print("\n[*] Starting Dark Web Monitor...\n")

    for site in ONION_SITES:
        print(f"[+] Checking: {site}")
        html = fetch_onion(site)

        if not html:
            print("[!] Failed to fetch site\n")
            send_alert(f"⚠️ Failed to fetch site: {site}")
            continue

        print("[DEBUG] Site fetched successfully")
        text = extract_text(html)

        print("[DEBUG] Sample content:")
        print(text[:200], "\n")

        found = find_keywords(text, KEYWORDS)
        print(f"[DEBUG] Keywords found: {found}")

        if found:
            for keyword in found:
                msg = f"🚨 [ALERT] '{keyword}' found on {site}"
                print(msg)
                send_alert(msg)
                save_alert(site, keyword)
        else:
            msg = f"✅ [SCANNED] {site}\nNo keywords matched. Site is clean."
            print(f"[INFO] No keywords matched\n")
            send_alert(msg)

if __name__ == "__main__":
    run()
