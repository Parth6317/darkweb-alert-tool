# Release notes

## 2.0.0-rc.1 — Unreleased

- Added a password-protected dashboard, filtering, charts and incident review.
- Added opt-in recurring checks, duplicate suppression and Telegram preferences.
- Added review history, CSV export and printable reports.
- Added SQLite recovery tools, a health endpoint and Compose configuration.

### Upgrading from 1.x

Back up alerts.db and keep a private copy of your configuration. Update the
Python dependencies. Supply Telegram credentials through environment variables.
The dashboard and JSON endpoints now require a signed-in session.
Existing alerts are retained with Open and Unrated defaults. Review history
starts with the first edit. The first successful check can repeat old matches.

### Before publishing

Verify the container job and run a recovery drill. Review tracked files for
private configuration. Live Telegram and Tor integrations require separate
verification with authorized test sources.
