import sqlite3
from datetime import datetime

DB_FILE = "alerts.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            site TEXT,
            keyword TEXT,
            timestamp TEXT
        )
    ''')
    conn.commit()
    conn.close()

def save_alert(site, keyword):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "INSERT INTO alerts (site, keyword, timestamp) VALUES (?, ?, ?)",
        (site, keyword, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()
    print(f"[DB] Alert saved: '{keyword}' on {site}")

def get_all_alerts():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM alerts ORDER BY timestamp DESC")
    rows = c.fetchall()
    conn.close()
    return rows
