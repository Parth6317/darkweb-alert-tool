import requests
from config import BOT_TOKEN, CHAT_ID


def send_alert(message):
    if not BOT_TOKEN or not CHAT_ID:
        return False
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            data={"chat_id": CHAT_ID, "text": message}, timeout=10,
        )
        if response.status_code == 200:
            return True
    except requests.RequestException:
        pass  # Request exceptions can include the bot token.
    print("Telegram delivery failed. Check the local dashboard.")
    return False
