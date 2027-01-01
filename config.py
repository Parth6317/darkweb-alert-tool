import os

# 🔐 Tor proxy
TOR_PROXY = "socks5h://127.0.0.1:9050"

# 🌐 Sites to monitor
ONION_SITES = [
    "http://example.com",  # clearnet test
    # "http://duckduckgogg42xjoc72x3sjasowoarfbgcmvfimaftt6twagswzczad.onion",
]

# 🔍 Keywords to search
KEYWORDS = [
    "yourname",
    "youremail@gmail.com",
    "yourcompany",
    "leak",
    "breach",
    "dump",
]

# 🤖 Telegram Bot Config
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
