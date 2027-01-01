# Dark Web Monitor

**2.0 release candidate** | Python 3.10+ | Flask | SQLite

Track repeated matches, review severity and export incident reports from a
single-user dashboard. The scanner runs separately, so reviewing an alert
never starts a network check.

![Dashboard with daily activity, status breakdown and sample alerts](docs/dashboard.png)

*Screenshots use fictional data.* [Deployment and recovery](docs/operations.md) ? [Release notes](CHANGELOG.md)


Use only with sources you have permission to monitor.
Only .onion requests use the configured Tor proxy. Other URLs are fetched directly.

## Windows quick start

Use Python 3.10 or newer. Run these commands from the repository root in PowerShell.
Skip environment creation if .venv already exists. Install updated dependencies after upgrading.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
~~~

Open http://127.0.0.1:5000. The dashboard works before the first scan.
Sign in using the temporary password printed in the terminal at startup.
Alternatively set DASHBOARD_PASSWORD before starting the app. The temporary
password changes on restart. Restarting also invalidates existing sessions.
Keep this single-user server local. Both the dashboard and /api/alerts require
a signed-in session.

## Review incidents

Select a day on the 7- or 14-day chart to filter the history. Search by site
or keyword and combine status and severity filters. Clear resets the filters.
The charts summarize all alerts independently of the table filters.

![Review history and incident controls](docs/review.png)

Choose Review to set severity and status. Existing and new alerts default to
Open and Unrated. These labels are manual assessments. Marking an alert
Resolved or False positive does not change how the scanner detects repeats.

## Run one check

Review ONION_SITES and KEYWORDS in config.py first. The default example.com is a test.
For onion sources, start your local Tor service and verify TOR_PROXY.
Keep personal values out of commits. Optionally set TELEGRAM_BOT_TOKEN and
TELEGRAM_CHAT_ID in the scanner process environment. No .env loader is included.

In another terminal run:

~~~powershell
.\.venv\Scripts\python.exe main.py
~~~

Each invocation checks each configured source once. The dashboard refreshes every
30 seconds and shows 10 alerts per page. Refreshing does not run a scan.
The status line describes the most recently checked source only.

- A new site and keyword pair creates an alert. A successful check without that
  keyword clears the active match so a later recurrence can alert again.
- Failed requests preserve active matches. No match does not establish safety.
- Telegram receives one count per source with new alerts. Failed deliveries
  are not retried. Check the dashboard for the saved records.
- Sites and matching keywords are stored in plaintext in alerts.db beside db.py.
  Existing alert history is preserved. The first scan after upgrading establishes
  active matches and can repeat earlier alerts.

## Optional scheduled checks

After reviewing the source list, run this in a separate PowerShell terminal:

~~~powershell
.\.venv\Scripts\python.exe main.py --every 30
~~~

The scanner runs immediately and waits 30 minutes after each completed run.
Choose 5 to 1440 minutes. Keep one scanner terminal open and press Ctrl+C
to stop. Starting the dashboard alone never starts scheduled checks.

## Notifications, reviews and reports

- Notifications saves Telegram preferences locally. Changes take effect on
  the next scan. New-match counts default to on. Failure summaries default
  to off and send at most once per run with failed checks.
- Review > Review history shows saved status and severity changes with local
  timestamps, newest first. History begins after this upgrade.
- Download all alerts exports the entire history to CSV. Formula-like fields
  receive a leading apostrophe. Print filtered alerts includes all matching
  pages. Choose Save as PDF in the browser dialog to create a PDF.
- Reports contain full source addresses and keywords. Keep them private.

## Offline tests

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v
~~~
