"""Aggregate-only weekly reports. All dates use the scanner's local calendar."""
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date, datetime, timedelta
from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

import db

LEVELS = ("Critical", "High", "Medium", "Low", "Unrated")


def summary(offset=0, today=None):
    db.init_db()
    end = (today or date.today()) - timedelta(days=7 * offset)
    start = end - timedelta(days=6)
    before = start - timedelta(days=7)
    until = end + timedelta(days=1)
    with closing(sqlite3.connect(db.DB_FILE)) as conn:
        conn.execute("BEGIN")
        groups = conn.execute("""
            SELECT substr(a.timestamp,1,10), coalesce(r.status,'Open'),
                   coalesce(r.severity,'Unrated'), count(*)
            FROM alerts a LEFT JOIN reviews r ON r.alert_id=a.id
            WHERE a.timestamp >= ? AND a.timestamp < ?
            GROUP BY 1,2,3
        """, (before.isoformat(), until.isoformat())).fetchall()
        coverage, checked, matched = conn.execute("""
            SELECT count(DISTINCT day), count(DISTINCT watch_id),
                   count(DISTINCT CASE WHEN matched THEN watch_id END)
            FROM watch_days WHERE day >= ? AND day < ?
        """, (start.isoformat(), until.isoformat())).fetchone()
    days = {(start + timedelta(days=i)).isoformat(): 0 for i in range(7)}
    levels = Counter()
    previous = active = urgent = 0
    for day, status, severity, n in groups:
        if day < start.isoformat():
            previous += n
        elif day in days:
            days[day] += n
            levels[severity] += n
            if status in ("Open", "Investigating"):
                active += n
                if severity in ("Critical", "High"):
                    urgent += n
    return dict(start=start.isoformat(), end=end.isoformat(), days=days,
                total=sum(days.values()), previous=previous, active=active, urgent=urgent,
                levels={key: levels[key] for key in LEVELS}, coverage=coverage,
                checked=checked, matched=matched)


def pdf(data, sample=False):
    buffer = BytesIO()
    page = Canvas(buffer, pagesize=A4)
    page.setTitle("ShadowWatch | Weekly exposure summary")
    page.setAuthor("ShadowWatch")
    width, height = A4
    ink, teal, sub, pale = "#102639", "#087568", "#465F70", "#EAF2F4"

    def text(x, y, content, size=10, color=ink, bold=False, align="left"):
        page.setFillColor(HexColor(color))
        page.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        method = {"left": page.drawString, "center": page.drawCentredString,
                  "right": page.drawRightString}[align]
        method(x, height-y, str(content))

    def box(x, y, w, h, color, radius=0):
        page.setFillColor(HexColor(color))
        page.roundRect(x, height-y-h, w, h, radius, stroke=0, fill=1)

    box(0, 0, width, 130, ink)
    text(36, 34, "SHADOWWATCH", 12, "#72E5C6", True)
    text(558, 34, "FICTIONAL SAMPLE" if sample else "PRIVATE REPORT", 9, "#DCF3F4", True, "right")
    text(36, 77, "Weekly exposure summary", 26, "#FFFFFF", True)
    text(36, 103, data["start"]+"  to  "+data["end"]+"    /    Local calendar dates", 11, "#C2D8E4")
    metrics = [("Alerts recorded", "total"), ("Still unresolved", "active"),
               ("High or critical active*", "urgent")]
    for i, (label, key) in enumerate(metrics):
        x = 36 + i*178
        box(x, 151, 166, 77, pale, 9)
        text(x+13, 173, label, 10, sub, True)
        text(x+13, 212, data[key], 25, ink, True)
    text(36, 246, "* Includes open and investigating alerts. Ratings and statuses reflect the time of export.", 9, sub)
    text(36, 282, "Daily alert activity", 15, ink, True)
    delta = data["total"] - data["previous"]
    text(558, 282, f"{delta:+d} vs prior 7 days ({data['previous']} alerts)", 10, teal, True, "right")
    peak = max(1, *data["days"].values())
    for i, (day, count) in enumerate(sorted(data["days"].items())):
        x = 73 + 74*i
        h = 92*count/peak
        box(x-18, 410-max(2,h), 36, max(2,h), teal if count else pale, 1)
        text(x, 401-h, count, 10, ink, True, "center")
        text(x, 429, day[5:], 10, sub, False, "center")
    box(36, 448, 522, 1, "#CEDDE3")
    text(36, 480, "Severity at export", 15, ink, True)
    text(323, 480, "Watchlist coverage", 15, ink, True)
    colors = ["#AD3547", "#C75A27", "#B88820", teal, "#7A8995"]
    for i, key in enumerate(LEVELS):
        y = 510 + i*26
        n = data["levels"][key]
        text(36, y, key, 10, sub)
        box(96, y-8, 138, 8, pale, 3)
        if n:
            w = 138*n/max(1,data["total"])
            box(96, y-8, w, 8, colors[i], min(w/2,3))
        text(283, y, n, 10, ink, True, "right")
    if data["coverage"]:
        text(323, 517, f"{data['matched']} of {data['checked']}", 20, teal, True)
        text(323, 537, "identifiers appeared at least once.", 10, sub)
        text(323, 571, f"{data['coverage']} of 7 days", 14, ink, True)
        text(323, 590, "had recorded watchlist checks.", 10, sub)
    else:
        text(323, 516, "No recorded checks", 13, ink, True)
        text(323, 538, "Watchlist exposure is unknown.", 10, sub)
    box(36, 648, 522, 102, pale, 9)
    text(51, 672, "Review priorities", 12, teal, True)
    action = ("Review high and critical alerts first." if data["urgent"] else
              "Check unresolved alerts and assign missing ratings." if data["active"] else
              "Confirm that your intended sources were checked.")
    text(51, 694, action, 11, ink, True)
    text(51, 715, "A keyword match alone does not establish a breach. Missing checks leave gaps in coverage.", 10, sub)
    text(51, 732, "Counts exclude deleted watchlist entries and one-time external lookups.", 10, sub)
    box(36, 785, 522, 1, "#CEDDE3")
    text(36, 806, datetime.now().strftime("Generated %Y-%m-%d %H:%M  |  Aggregate data only"), 9, sub)
    text(558, 806, "1 / 1", 9, sub, True, "right")
    page.showPage()
    page.save()
    return buffer.getvalue()
