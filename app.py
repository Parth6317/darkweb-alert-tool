import csv
import io
import secrets
import sqlite3
from datetime import timedelta

from flask import Response, Flask, abort, jsonify, redirect, render_template, request, session
import db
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
