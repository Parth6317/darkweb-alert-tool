from flask import Flask, render_template, jsonify
import sqlite3
from datetime import datetime

app = Flask(__name__)
DB_FILE = "alerts.db"

def get_all_alerts():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM alerts ORDER BY timestamp DESC")
    rows = c.fetchall()
    conn.close()
    return rows

def get_stats():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM alerts")
    total = c.fetchone()[0]

    c.execute("SELECT COUNT(DISTINCT site) FROM alerts")
    sites = c.fetchone()[0]

    c.execute("SELECT COUNT(DISTINCT keyword) FROM alerts")
    keywords = c.fetchone()[0]

    c.execute("SELECT keyword, COUNT(*) as cnt FROM alerts GROUP BY keyword ORDER BY cnt DESC LIMIT 1")
    top = c.fetchone()
    top_keyword = top[0] if top else "N/A"

    conn.close()
    return {"total": total, "sites": sites, "keywords": keywords, "top_keyword": top_keyword}

@app.route("/")
def index():
    alerts = get_all_alerts()
    stats = get_stats()
    return render_template("index.html", alerts=alerts, stats=stats)

@app.route("/api/alerts")
def api_alerts():
    alerts = get_all_alerts()
    data = [{"id": r[0], "site": r[1], "keyword": r[2], "timestamp": r[3]} for r in alerts]
    return jsonify(data)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
