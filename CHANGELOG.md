# Release notes

## 3.0 Windows preview

- Added a portable Windows executable with a browser dashboard on localhost:5050.
- Added tray controls, an opt-in scheduler and editable desktop JSON settings.
- Added an isolated executable self-test and scanner lifecycle tests.

## 2.7 local preview

- Added weekly exposure summaries and aggregate-only PDF downloads.
- Added daily watchlist coverage tracking and opt-in browser notifications.
- Upgrade dependencies and restart both the dashboard and any running scanner.

## 2.6 local preview

- Added local severity suggestions with supporting examples and a minimum agreement threshold.
- Added a filtered incident summary and a prioritized review button.
- Preserved explicit save and cancellation for all severity changes.

## 2.5 local preview

- Added local watchlists for personal email addresses, usernames and domains.
- Added consent-based HIBP checks and response checklists.
- The scanner now stores sightings in SQLite and sends count-only notifications.

## 2.4 local preview

- Added ShadowWatch navigation, browser settings and light, dark and system themes.
- Added interactive severity filters, status cards and period comparisons.
- Added a separate demo workspace with temporary reviews.
- Included manual search, proxy diagnostics and opt-in portable Tor supervision.

## 2.0.0-rc.1 — Unreleased

- Added a local dashboard, filtering, charts and incident review.
- Added opt-in recurring checks, duplicate suppression and Telegram preferences.
- Added review history, CSV export and printable reports.
- Added SQLite recovery tools, a health endpoint and Compose configuration.

### Upgrading from 1.x

Back up alerts.db and keep a private copy of your configuration. Update the
Python dependencies. Supply Telegram credentials through environment variables.
Keep the password-free dashboard and API on localhost.
Existing alerts are retained with Open and Unrated defaults. Review history
starts with the first edit. The first successful check can repeat old matches.

### Before publishing

Verify the container job and run a recovery drill. Review tracked files for
private configuration. Live Telegram and Tor integrations require separate
verification with authorized test sources.
