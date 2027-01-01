# Running and recovering the dashboard

## Local server

Use the setup instructions in the [README](../README.md). For a long-running
local server, set a password in PowerShell 7 and run Waitress:

~~~powershell
$env:DASHBOARD_PASSWORD = Read-Host -MaskInput 'Local dashboard password'
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:5000 app:app
~~~

Check http://127.0.0.1:5000/healthz for a JSON status. HTTP 503 indicates
missing password configuration or failed database initialization. This
endpoint does not verify scanner activity, Tor connectivity or Telegram.

## Docker Compose

Use Docker with Linux containers. Run from the repository root in PowerShell 7.

~~~powershell
$env:DASHBOARD_PASSWORD = Read-Host -MaskInput 'Local dashboard password'
docker compose up --build --wait dashboard
~~~

Visit http://127.0.0.1:5000. Stop with `docker compose down`. The named
monitor volume persists across restarts. It starts empty and is separate
from the Windows alerts.db. Removing the volume deletes its data.

The scanner is optional. Review config.py before using
`docker compose run --rm --build scanner` for one check. Only the scanner
mounts config.py, read-only. The dashboard and scanner share /data/alerts.db.
The default Tor proxy on localhost refers to the container itself. For a
host-only Tor proxy use the native setup for both processes instead.

## Backups and recovery

Use trusted database files only. Backups contain private plaintext data.
Store protected copies outside the project. Choose a new filename each time.

~~~powershell
.\.venv\Scripts\python.exe maintenance.py backup backups/snapshot.db
.\.venv\Scripts\python.exe maintenance.py restore backups/snapshot.db data/recovered.db
~~~

The SQLite backup API copies committed data. The tool checks database
integrity and foreign keys and refuses to overwrite an existing file.
Stop both processes before switching databases. Set the following in **both**
terminal sessions before restarting them:

~~~powershell
$env:ALERTS_DB = (Resolve-Path data/recovered.db).Path
~~~

Verify the expected alerts, review history and preferences. To return to the
original database, stop both processes, clear ALERTS_DB in both terminals
and restart. Configuration, passwords and Telegram credentials are separate.

For Compose, copy a snapshot out of the volume while the dashboard is running:

~~~powershell
docker compose exec dashboard python maintenance.py backup /data/snapshot.db
New-Item -ItemType Directory -Force backups
docker compose cp dashboard:/data/snapshot.db backups/container-snapshot.db
~~~

Use a unique destination for the copy. To recover that snapshot locally,
use backups/container-snapshot.db as the restore source above.

## Delivery checks

GitHub Actions tests Python 3.10 and 3.12, checks JavaScript syntax, builds
the dashboard and probes its health. A passing version tag produces a
downloadable dashboard image artifact for manual deployment. No registry
credentials or remote server access are needed.
