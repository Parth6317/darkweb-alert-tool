# 🕵️ Dark Web Monitor

A Python-based automated Tor network surveillance and alert system for cybersecurity research and personal data breach monitoring.

> ⚠️ **For academic and authorized use only. Do not deploy against any system without explicit written permission.**

---

## 📌 Features

- 🧅 **Tor Network Integration** — Routes all requests through Tor SOCKS5 proxy to access `.onion` hidden services
- 🔍 **Keyword Detection** — Case-insensitive keyword matching engine to scan scraped content
- 📲 **Telegram Alerts** — Real-time notifications via Telegram Bot API on every scan
- 🗄️ **SQLite Logging** — Persistent database logging of all alert events with timestamps
- 🌐 **Flask Dashboard** — Live browser-based UI to monitor alerts and statistics
- 🔁 **Retry Logic** — Automatic 3-attempt retry for unstable `.onion` connections
- 🧱 **Modular Architecture** — Clean separation of scraper, alerts, database, config, and dashboard

---

## 📁 Project Structure

```
darkweb-alert-tool/
├── main.py          # Main orchestrator — runs the full monitoring pipeline
├── scraper.py       # Tor scraper, HTML parser, keyword matcher
├── alerts.py        # Telegram alert sender
├── db.py            # SQLite database handler
├── config.py        # All settings — Tor proxy, sites, keywords, Telegram
├── app.py           # Flask web dashboard server
├── templates/
│   └── index.html   # Dashboard UI
├── alerts.db        # Auto-created SQLite database (gitignored)
└── README.md
```

---

## ⚙️ Installation

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/darkweb-alert-tool.git
cd darkweb-alert-tool
```

### 2. Install dependencies
```bash
pip install requests beautifulsoup4 flask --break-system-packages
```

### 3. Start Tor
```bash
sudo service tor start
sudo service tor status
```

---

## 🔧 Configuration

Edit `config.py` before running:

```python
# Tor proxy (default — no change needed)
TOR_PROXY = "socks5h://127.0.0.1:9050"

# Sites to monitor
ONION_SITES = [
    "http://example.com",  # clearnet test
    # "http://duckduckgogg42xjoc72x3sjasowoarfbgcmvfimaftt6twagswzczad.onion",
]

# Keywords to search for
KEYWORDS = [
    "yourname",
    "youremail@gmail.com",
    "yourcompany",
    "leak",
    "breach",
]

# Telegram Bot credentials
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
CHAT_ID = 123456789
```

### Getting Telegram credentials
1. Open Telegram → search **@BotFather** → `/newbot`
2. Copy the **Bot Token**
3. Send any message to your bot, then open:
   ```
   https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates
   ```
4. Find `"id"` inside `"chat"` — that's your **Chat ID**

---

## 🚀 Usage

### Run the monitor
```bash
python main.py
```

### Run the dashboard
```bash
python app.py
```
Then open **http://127.0.0.1:5000** in your browser.

### Test Telegram alerts
```bash
python test_telegram.py
```

### Schedule automatic scans (every 6 hours)
```bash
crontab -e
# Add this line:
0 */6 * * * cd ~/darkweb-alert-tool && python main.py
```

---

## 📊 Dashboard Preview

The Flask dashboard provides:
- 📈 **4 stat cards** — Total alerts, sites monitored, unique keywords, top keyword
- 📋 **Alert log table** — Site URL, matched keyword, timestamp
- 🟢 **Live status indicator** with real-time clock

---

## 🔄 How It Works

```
Start → init_db() → Loop through ONION_SITES
           ↓
    fetch_onion(url)  ←— Tor SOCKS5 proxy
           ↓
    extract_text(html) ←— BeautifulSoup parser
           ↓
    find_keywords(text, KEYWORDS) ←— case-insensitive match
           ↓
    Keywords found?
    YES → send_alert() + save_alert()    (Telegram 🚨 + SQLite)
    NO  → send_alert() clean scan notice (Telegram ✅ + continue)
```

---

## 🧪 Testing

| Phase | Target | Result |
|-------|--------|--------|
| Phase 1 | `http://example.com` | ✅ Keyword `example` detected |
| Phase 2 | DuckDuckGo `.onion` | ✅ Fetched via Tor, clean scan |
| Phase 3 | Telegram Bot | ✅ Alerts delivered in real time |
| Phase 4 | Flask Dashboard | ✅ Alert log and stats displayed |

---

## ⚠️ Legal Disclaimer

This tool is developed strictly for **academic, research, and authorized cybersecurity purposes**.

Deploying this tool against any website or network **without explicit written authorization** from the owner is illegal under:
- Information Technology Act, 2000 (India)
- Computer Fraud and Abuse Act — CFAA (USA)
- Computer Misuse Act — CMA (UK)

The developer assumes **no liability** for misuse.

---

## 👨‍💻 Author

**Patel Parth Mukeshbhai**
B.Tech — Computer Science Engineering with Cyber Security
Unitedworld Institute of Technology, Karnavati University
Enrollment: 202407020489 | KU ID: KU2407U644

**Guide:** Dr. Animesh Aggrawal

---

## 📚 References

- [Tor Project Documentation](https://www.torproject.org/docs/)
- [BeautifulSoup4 Docs](https://www.crummy.com/software/BeautifulSoup/bs4/doc/)
- [Telegram Bot API](https://core.telegram.org/bots/api)
- [Flask Documentation](https://flask.palletsprojects.com/)
- [MITRE ATT&CK Framework](https://attack.mitre.org/)
