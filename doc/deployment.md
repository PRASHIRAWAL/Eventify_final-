# Deployment, migration and rollback

Use the locked Windows Python 3.13 installation in the [README](../README.md). Store SQLite on a protected local filesystem outside public directories. Use one Uvicorn process. Keep the service on loopback behind a trusted HTTPS proxy for external access. Forward the correct host and scheme. Configure explicit trusted proxy addresses, disable access logs or redact selectors, and set EVENTIFY_SECURE_COOKIES=1 for HTTPS.

## Controlled upgrade

The server and seed command both run migration. Always set EVENTIFY_DB_URL first. Do not seed an existing installation to upgrade it. Stop writes and retain matching code, environment and settings. Verify the original file location. Use SQLite backup, including committed WAL data, and restore the backup to a separate candidate. Run this only after authorization on the intended installation.

```powershell
$python = ".\.venv-v4\Scripts\python.exe"
& $python -c "import sqlite3,pathlib; p=pathlib.Path('eventify-v2.db').resolve(strict=True); d=pathlib.Path('.local-backup/rehearsal-09'); d.mkdir(parents=True,exist_ok=False); src=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True); b=sqlite3.connect(d/'recovery.db'); src.backup(b); c=sqlite3.connect(d/'candidate.db'); b.backup(c); assert c.execute('pragma integrity_check').fetchone()==('ok',); assert not list(c.execute('pragma foreign_key_check'))"
if ($LASTEXITCODE) {throw "Backup or restore failed"}
$env:EVENTIFY_DB_URL="sqlite:///./.local-backup/rehearsal-09/candidate.db"
& $python -m backend.migrate
if ($LASTEXITCODE) {throw "Stop and inspect the diagnostic"}
& $python -c "import sqlite3; c=sqlite3.connect('file:.local-backup/rehearsal-09/candidate.db?mode=ro',uri=True); assert c.execute('pragma user_version').fetchone()==(9,); assert c.execute('pragma integrity_check').fetchone()==('ok',); assert not list(c.execute('pragma foreign_key_check'))"
```

Compare all previous tables, IDs, status history, terms, reservations, original timestamps and file hashes with the recovery image. Verify the four roles in a controlled environment. Never run automated fixtures against live records. Preserve the previous system until signoff.

Keep writes stopped through cutover or repeat from a fresh image. After authorization, place the verified candidate in protected storage, set a persistent URL for that file and start matching code. Alternatively run the same migration against the original after a fresh verified backup and explicit authorization. Check /ready before reopening service. Unknown populated databases, overlapping records or failed foreign keys require owner resolution. Never bypass checks by editing user_version.

If verification fails, preserve the failed database and any WAL and SHM files, stop the new service, restore earlier matching code and the recovery image to a separate location and recheck integrity. Reconcile intervening writes before switching back. There is no in-place downgrade.
