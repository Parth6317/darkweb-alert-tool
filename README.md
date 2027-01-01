# ShadowWatch | Dark Web Monitor

**3.0 Windows preview** | Python 3.10+ | Flask | SQLite

Track repeated matches, review severity and export incident reports from a
single-user dashboard. Monitoring is opt-in. Reviewing an alert never starts a network check.

![Dashboard with daily activity, status breakdown and sample alerts](docs/dashboard.png)

*Screenshots use fictional data.* [Deployment and recovery](docs/operations.md) | [Release notes](CHANGELOG.md)


Use only with sources you have permission to monitor.
Only .onion requests use the configured Tor proxy. Other URLs are fetched directly.

## Windows desktop app

Double-click **ShadowWatch.exe** in a writable folder. The app opens
[the local dashboard](http://127.0.0.1:5050) in your browser and adds a shield
to the Windows notification area. A second launch opens the existing app.
You do not need a separate Python installation to run the executable.

- Monitoring starts paused. Use **Scan once** or choose 15, 30, 60 or 120
  minutes and select **Start monitoring**. The first scan runs immediately.
  **Stop monitoring** ends the schedule after the current source request.
- Right-click the tray shield to open reports, start or stop checks, edit
  settings or quit. Closing the browser tab leaves the tray app running.
  Desktop notifications require an open dashboard tab. Quitting does not
  stop a separately running Tor proxy or command-line scanner.
- The first launch creates shadowwatch.json beside the executable. Edit
  its sources and keywords arrays, then restart. Defaults use example.com
  and the phrase example domain. Desktop builds never load your config.py.
- The executable uses alerts.db in its own folder. In the repository it
  shares the default database with the Python app. Keep only one scanner
  running. In another folder it starts a separate database. Keep this
  password-free app on localhost. Local users can control scans.
- Tor is separate. Use an existing proxy or the local .tor-home setup
  described below. The executable omits credentials and private settings.

### Build on Windows

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.venv\Scripts\python.exe build_desktop.py
~~~

Quit the desktop app before rebuilding. The build produces an unsigned
executable in the repository root. Run ShadowWatch.exe with --self-test
for a temporary database, tray and server check without scanning.

## Windows Python quick start

Use Python 3.10 or newer. Run these commands from the repository root in PowerShell.
Skip environment creation if .venv already exists. Install updated dependencies after upgrading.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
~~~

Open http://127.0.0.1:5000. The dashboard works before the first scan.
Anyone who can reach the dashboard can view and change local records without
a password. Keep the service on 127.0.0.1 and avoid public tunnels.

## Explore the dashboard

Open [Demo mode](http://127.0.0.1:5000/demo) for fictional alerts covering
28 days. Demo reviews stay in the current page and disappear on reload.
Demo mode uses no live sources, real alert records, exports or messaging.

- **Analytics** compares the last 7 or 14 calendar days, including today,
  with the preceding period. Select a severity to inspect alerts in that
  period or a status card to review all alerts with that status.
- **Settings** controls the appearance, page size and refresh interval.
  Preferences stay in this browser, separately for demo and live views.
  Refresh only reloads the dashboard. It does not schedule source checks.
- Use the top buttons to collapse the desktop sidebar or switch themes.

![Sample period comparison and severity breakdown](docs/analytics.png)

## Local incident analysis

Try [Demo alerts](http://127.0.0.1:5000/demo#alerts) and choose **Review next**.
The summary covers all filtered pages. The queue opens the newest open item
in the highest available priority group: Critical, High, Unrated, Medium, Low.

The browser compares the selected keyword with your entire alert history.
The nearest-neighbor classifier uses at most five other rated alerts for
the same keyword, ignoring case. Exact source matches rank first, followed
by more recent detections. It ignores false positives and unrated records.
It suggests a severity only for open or investigating alerts with at least
three examples and two-thirds agreement. Votes reflect local decisions,
not a probability of exposure. The classifier cannot inspect page content
or independently verify a breach. Repeated mistakes can influence later votes.

Expand **How this works** to inspect the evidence. Using a suggestion edits
the form only. **Save review** records your decision. Summaries use templates,
and no data is sent to an AI provider. Run the classifier tests with
`node --test test_analysis.js`.

![Local analysis with fictional review data](docs/analysis.png)

## Personal exposure monitoring

Open [Exposure](http://127.0.0.1:5000/exposure) to add your own email address,
username or domain. Each run of main.py checks the same configured pages as
the keyword scanner. The default scanner uses example.com only. Adding a watch
does not start the scanner. Restart any scanner running an older version.
Refresh Exposure after a scan to see per-source sightings. A mention alone
does not prove compromise. Failed checks preserve the previous result.

Watchlist values are masked in this view but stored in plain text in SQLite
and backups. Removing an entry deletes its associated sightings from the live
database. Avoid duplicating private identifiers in KEYWORDS, which are
independently logged in full. Telegram watch notifications contain counts only.

The optional [Have I Been Pwned API](https://haveibeenpwned.com/API/v3)
requires a subscription key for real addresses. Supply HIBP_API_KEY to the
dashboard process and restart. Each manual lookup sends the entered email to
HIBP over HTTPS outside Tor only after confirmation. Watchlist checks never
send these values automatically. Results and response checklists are temporary.
Only verified publicly returned breaches are included.

![Exposure panel with a fictional identifier](docs/exposure.png)

## Search an onion page

Manual search defaults to the [Tor Project's public onion homepage](https://onion.torproject.org/)
when no onion source is configured. Try searching for "Tor". This fallback
does not change scheduled checks. To replace it, set ONION_SEARCH_URL in the dashboard environment or add an authorized HTTP
or HTTPS .onion page to ONION_SITES in config.py. Restart the dashboard.
The default example.com entry is excluded. For Compose use ONION_SEARCH_URL
and set TOR_PROXY to a socks5h proxy reachable from the dashboard container.
Native search defaults to socks5h://127.0.0.1:9050.

Open **Live search** and select one page or all configured pages.
Contains matches substrings. Whole phrase requires word boundaries.
Both ignore case and normalize spaces. Results show per-page counts and
up to three highlighted excerpts. Search never follows redirects, visits
linked pages, executes page scripts or sends Telegram alerts. It supports
HTML and plain text up to 2 MB per page. Cancel stops further pages, but
an in-flight server request may finish. Optional recent queries stay in
page memory only. Clear search removes queries and results.

![Multi-page search with fictional results](docs/search.png)

## Tor status

The status page checks the configured SOCKS endpoint every 15 seconds.
A responding proxy does not guarantee that a particular site is reachable.
For Windows portable startup, put the absolute path of a verified Tor Expert
Bundle 16.0.4 Windows x64 directory in an untracked .tor-home file alongside
app.py. The folder should contain tor/tor.exe and data/. The dashboard
checks the expected executable hash before launching. Run python app.py
using the default loopback proxy. It reuses an existing proxy or attempts
startup every 30 seconds if the client exits. The client can remain running
after the dashboard closes. Remove .tor-home and restart the dashboard to
disable supervision. Docker and Waitress use an independently managed proxy.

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
30 seconds and shows 10 alerts per page by default. Refreshing does not run a scan.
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

## Weekly PDF reports and desktop notifications

Open [Reports](http://127.0.0.1:5000/#reports) to compare the last seven local
calendar days (today included) with the previous seven. Choose one of twelve
rolling windows and download an aggregate-only PDF. Changing the table filters
does not change the PDF. Use the separate print option for filtered alert details.

The report counts distinct monitored identifiers checked and matched during
the selected dates. A day counts toward coverage if any watchlist entry was
checked against nonempty page text. Daily records start when the upgraded
scanner runs. Older checks cannot be reconstructed. Deleting an identifier
also deletes its daily records. Ratings reflect current reviews. The dashboard
updates summaries on refresh and never sends PDFs automatically.

In [Settings](http://127.0.0.1:5000/#settings), enable desktop notifications
and grant browser permission. Leave the dashboard open with automatic refresh
enabled. New keyword alerts trigger a count-only browser notification. Existing
alerts, watchlist sightings and demo records do not trigger desktop messages.
An open review delays notifications until a refresh after the dialog closes.
This works independently of Telegram. System notification settings still apply.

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
