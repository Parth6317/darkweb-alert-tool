import requests
from config import BOT_TOKEN, CHAT_ID

def send_alert(message):
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("[ALERT - Telegram skipped, no token set]")
        return
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {"chat_id": CHAT_ID, "text": message}
        res = requests.post(url, data=payload, timeout=10)
        if res.status_code == 200:
            print("[ALERT] Telegram message sent!")
        else:
            print(f"[ALERT] Telegram error: {res.text}")
    except Exception as e:
        print(f"[ALERT ERROR] {e}")
