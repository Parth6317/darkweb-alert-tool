import csv
import io
import secrets
import sqlite3
from datetime import datetime, timedelta

from flask import Response, Flask, abort, jsonify, redirect, render_template, request, session
import db
import weekly
import exposure as monitor
import page_search
import tor_status
import requests
from db import dashboard, review

app = Flask(__name__)
app.config.update(
    SECRET_KEY=secrets.token_bytes(32),
    SESSION_COOKIE_SAMESITE="Strict",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=8192,
    TRUSTED_HOSTS=["localhost", "127.0.0.1"],
)
STATES = ("Open", "Investigating", "Resolved", "False positive")
LEVELS = ("Unrated", "Critical", "High", "Medium", "Low")


@app.before_request
def protect():
    if request.endpoint in ("static", "health"):
        return
    if request.method == "POST":
        token = request.form.get("csrf", "")
        if not token or not secrets.compare_digest(token.encode(), session.get("csrf", "").encode()):
            abort(403)
    elif "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)


@app.after_request
def headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    )
    return response


@app.get("/login")
def legacy_login():
    return redirect("/")


@app.get("/healthz")
def health():
    try:
        db.init_db()
    except sqlite3.Error:
        return jsonify(status="unavailable"), 503
    return jsonify(status="ok")


@app.get("/")
def index():
    rows, last = dashboard()
    return render_template("index.html", alerts=rows, last=last, states=STATES, levels=LEVELS,
                           sources=page_search.sources())


@app.get("/demo")
def demo():
    """Generate fictional rows without opening the local database or proxy."""
    now = datetime.now().replace(microsecond=0)
    rows = []
    names = ["Atlas Labs", "Orion", "support@example.org", "Northwind", "example.org"]
    sites = ["bulletin.example.org", "archive.example.org", "research.example.org"]
    for days, count in enumerate([4, 7, 3, 9, 6, 2, 5, 1, 4, 3, 2, 6, 3, 4,
                                  1, 3, 1, 5, 3, 2, 4, 1, 0, 2, 3, 1, 4, 2]):
        for i in range(count):
            n = len(rows)
            when = now - timedelta(days=days)
            when = when.replace(hour=max(0, when.hour-i))
            rows.append(dict(id=f"demo-{n}", site=sites[n % 3], keyword=names[n % 5],
                             timestamp=str(when),
                               severity="High" if n and n % 5 == 0 else LEVELS[(n * 3 + days + 1) % 5],
                             status=STATES[(n + days) % 4]))
    return render_template("index.html", demo=True, alerts=rows, last=None,
                           states=STATES, levels=LEVELS, sources=[])


@app.get("/exposure")
def exposure():
    return render_template("exposure.html", watches=monitor.summary(),
                           configured=monitor.configured())


@app.post("/api/watchlist")
def add_watch():
    try:
        monitor.add(request.form.get("kind"), request.form.get("value", ""))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except sqlite3.IntegrityError:
        return jsonify(error="Already on your watchlist."), 409
    return "", 201


@app.post("/api/watchlist/<int:item_id>/remove")
def remove_watch(item_id):
    if not monitor.remove(item_id):
        abort(404)
    return "", 204


@app.post("/api/exposure")
def breach_lookup():
    if request.form.get("consent") != "yes":
        return jsonify(error="Confirm authorization before checking."), 400
    try:
        address = monitor.validate("email", request.form.get("email", ""))
        return jsonify(breaches=monitor.lookup(address))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except monitor.LookupFailure as exc:
        return jsonify(error=str(exc)), 502


@app.get("/api/tor")
def tor():
    return jsonify(tor_status.status())


@app.post("/api/search")
def search():
    query = " ".join(request.form.get("query", "").split())
    mode = request.form.get("mode", "partial")
    if mode not in ("partial", "exact"):
        return jsonify(error="Unknown search mode."), 400
    source = request.form.get("source", "")
    if not query or len(query) > 160 or source not in page_search.sources():
        return jsonify(error="Choose a configured source and enter 1 to 160 characters."), 400
    try:
        result = page_search.search_page(source, query, mode)
    except requests.RequestException:
        return jsonify(error="Source unreachable. Check Tor and the configured address."), 502
    except ValueError as exc:
        return jsonify(error=str(exc)), 502
    except LookupError:
        return jsonify(error="Unsupported page encoding."), 502
    return jsonify(result)


@app.get("/api/alerts")
def api_alerts():
    rows, _ = dashboard()
    return jsonify([dict(row) for row in rows])


@app.post("/api/alerts/<int:alert_id>")
def update(alert_id):
    state, level = request.form.get("status"), request.form.get("severity")
    if state not in STATES or level not in LEVELS:
        abort(400)
    if not review(alert_id, state, level):
        abort(404)
    return "", 204


@app.get("/api/alerts/<int:alert_id>/history")
def audit(alert_id):
    return jsonify(db.history(alert_id))


@app.route("/notifications", methods=["GET", "POST"])
def notifications():
    if request.method == "POST":
        db.set_preferences("matches" in request.form, "failures" in request.form)
        return redirect("/notifications?saved=1")
    matches, failures = db.preferences()
    return render_template("notifications.html", matches=matches, failures=failures)


def safe_cell(value):
    text = str(value or "")
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text


@app.get("/reports/weekly.<format_name>")
def weekly_report(format_name):
    offset = request.args.get("week", "0")
    if format_name not in ("json", "pdf") or offset not in {str(i) for i in range(12)}:
        abort(400)
    data = weekly.summary(int(offset))
    if format_name == "json":
        return jsonify(data)
    name = f"shadowwatch-{data['end']}.pdf"
    return Response(weekly.pdf(data), mimetype="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={name}"})


@app.get("/reports/alerts.csv")
def report():
    rows, _ = dashboard()
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    fields = ("id", "timestamp", "site", "keyword", "severity", "status")
    writer.writerow(fields)
    for row in rows:
        writer.writerow(safe_cell(row[key]) for key in fields)
    return Response(output.getvalue(), content_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=alerts.csv"})


if __name__ == "__main__":
    tor_status.start()
    app.run(host="127.0.0.1", port=5000, debug=False)
