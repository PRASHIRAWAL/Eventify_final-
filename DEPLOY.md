# Eventify++ V4 deployment guide (free cloud setup)

This guide deploys the existing FastAPI application and its bundled frontend. It keeps SQLite for local work and uses Neon PostgreSQL in the hosted service. No Render disk or paid database is used.

> **Repository prerequisite:** the intended GitHub repository must be private before the clean source snapshot is pushed. The current `PRASHIRAWAL/Eventify_final-` repository was inspected and is empty, but GitHub reports it as **public**. The owner must change that setting in GitHub or explicitly authorize public source sharing. This guide does not change repository visibility.

## 1. Architecture and free-tier limits

```mermaid
flowchart LR
    Browser -->|HTTPS, same-origin URL| Vercel[Vercel Hobby external rewrite]
    Vercel -->|HTTPS, all paths and cookies| Render[Render Free Web Service<br/>FastAPI + existing frontend]
    Render -->|Pooled PostgreSQL TLS| Neon[(Neon Free PostgreSQL)]
    Operator[Owner or teammate] -->|Direct PostgreSQL TLS<br/>one-off migration and provisioning| Neon
    GitHub[Private GitHub repository<br/>main branch] -->|deploy from commit| Render
    GitHub -->|vercel.json only| Vercel
```

Vercel is an optional reverse proxy. It does not host a second FastAPI application. Render runs `backend.main:app`, which serves the current frontend assets and API. SQLite remains the default when running locally; hosted mode requires PostgreSQL and refuses to fall back to a temporary SQLite file.

The free tiers are suitable for a demonstration, not a production service with availability commitments:

| Service | Free-tier behavior to plan for |
|---|---|
| Render Web Service | Free services have 512 MB RAM, sleep after 15 idle minutes and may restart. Render documents a monthly allowance of 750 free instance hours per workspace. The free service filesystem is ephemeral and has no persistent disk, so all hosted event data and uploaded files must be stored in Neon. |
| Neon Free | 100 compute-unit hours per project per month, 1 GB database storage per project, 5 GB monthly public egress per project, and scale-to-zero after five minutes idle. Neon documents a six-hour instant restore history and one manual snapshot for Free. When quotas are exhausted, compute or writes may be suspended until the period resets. |
| Vercel Hobby | $0 for personal, non-commercial use. Hobby has usage limits and external proxied requests time out after 120 seconds. Use Vercel only if the project use fits the current Hobby terms. |

Check the providers’ live plan pages before account setup: [Render Free](https://render.com/docs/free), [Neon plans](https://neon.com/docs/introduction/plans), [Vercel Hobby](https://vercel.com/docs/plans/hobby), and [Vercel limits](https://vercel.com/docs/limits). Free plans and quotas can change.

## 2. Prerequisites

You need:

- GitHub access to the private `PRASHIRAWAL/Eventify_final-` repository, once its owner sets it private.
- Personal accounts for Render, Neon and (optionally) Vercel. Do not enter payment details or choose a paid plan.
- Git and Python 3.13.1. The repository includes `.python-version` to pin Render to that version.
- A terminal: PowerShell on Windows, or Bash on macOS/Linux.
- Permission to create a Neon Free project and a Render Free Web Service. For the optional Vercel proxy, use a personal Hobby account and a repository integration supported by the account.
- A secure place for the Neon connection URLs. They contain database credentials. Do not paste them into source files, issue trackers, screenshots or chat.

Install Git from [git-scm.com](https://git-scm.com/downloads) and Python from [python.org](https://www.python.org/downloads/). Render provides its Python runtime; Python is required locally for bootstrap and optional demo provisioning.

## 3. Clone and run locally

From PowerShell:

```powershell
git clone https://github.com/PRASHIRAWAL/Eventify_final-.git
Set-Location Eventify_final-
git switch main
py -3.13 -m venv .venv-v4
.\.venv-v4\Scripts\python.exe -m pip install -r requirements-lock.txt
$env:EVENTIFY_DB_URL = 'sqlite:///./eventify-v4-local.db'
.\.venv-v4\Scripts\python.exe -m backend.migrate
.\.venv-v4\Scripts\python.exe -m backend.seed admin@example.edu institute_admin eventify-demo
.\.venv-v4\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

`backend.seed` asks for and confirms a password interactively. It creates only the administrator you specify; it does not seed demonstration data on application startup. Open `http://127.0.0.1:8000/` and use the email/password entered at the prompt.

macOS/Linux equivalent:

```bash
git clone https://github.com/PRASHIRAWAL/Eventify_final-.git
cd Eventify_final-
git switch main
python3.13 -m venv .venv-v4
.venv-v4/bin/python -m pip install -r requirements-lock.txt
export EVENTIFY_DB_URL='sqlite:///./eventify-v4-local.db'
.venv-v4/bin/python -m backend.migrate
.venv-v4/bin/python -m backend.seed admin@example.edu institute_admin eventify-demo
.venv-v4/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Use a new database path. Do not point this command at `eventify-v2.db` or the persistent local demonstration database. The app runs migrations on startup as well; explicit migration is useful for checking the database before starting.

Run the regression and browser checks from a test environment with Chrome installed:

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python -m tests.browser
python -m tests.admin_browser
```

The PostgreSQL integration suite uses a separate disposable database:

```bash
EVENTIFY_PG_TEST_URL='postgresql+psycopg://eventify:TEST_PASSWORD@127.0.0.1:5432/eventify_test?sslmode=disable' python -m unittest -v tests.test_postgresql
```

On Windows PowerShell, set `$env:EVENTIFY_PG_TEST_URL` for the test shell. This URL must target a disposable database whose name contains `test`; the test class refuses other names.

## 4. Prepare GitHub

The teammate should clone the reviewed `main` branch of `PRASHIRAWAL/Eventify_final-`. Before importing it into Render or Vercel, an owner must:

1. Set repository visibility to **Private** in GitHub Settings → General → Danger Zone → Change repository visibility. This is a manual owner action; do not push while it remains public.
2. Confirm the repository root contains the reviewed source snapshot and no unrelated initialization files that could be overwritten.
3. Grant Render and Vercel access only to this repository where possible.

The snapshot excludes Git history from the development repository, the untracked implementation prompt and patch, databases, `.local-backup/`, `.env`, credentials, pickles, the retired feedback workbook, bytecode and virtual environments. `.gitignore` continues to exclude local databases, credentials and backups. Review `git status --short` before every commit; do not use `git add .` when local files are present.

## 5. Create the Neon Free database

1. Sign in to the [Neon Console](https://console.neon.tech/).
2. Select **New project** and select the **Free** plan. Choose a project name and a region near Render.
3. Create the project with its default Postgres version and default branch. Do not import or upload a local database.
4. Open **Connect**. Select the database and role created for the project.
5. Enable the connection pooling toggle and copy the pooled connection URL for Render’s runtime.
6. Turn the pooling toggle off and copy the direct URL for migrations and one-off provisioning. Keep the URLs as secrets.
7. Verify `btree_gist` is available to the project. The migration enables it with `CREATE EXTENSION IF NOT EXISTS btree_gist`; Neon lists it as a supported extension. The migration will fail safely if the extension cannot be installed.

The runtime URL uses the `-pooler` hostname and should include TLS, usually `sslmode=require`. Neon’s pooler uses transaction mode. The application migration lock is transaction-scoped (`pg_advisory_xact_lock`), which does not depend on session affinity. Use the **direct** URL for migration/bootstrap work; use the **pooled** URL for the web service. See Neon’s [connection pooling guide](https://neon.com/docs/connect/connection-pooling) and [extension list](https://neon.com/docs/extensions/pg-extensions).

Never use the original schema 6 database or upload either local SQLite database to Neon. To copy a separately authorized schema 9 database, see [SQLite-to-PostgreSQL copy tool](#optional-explicit-sqlite-to-postgresql-copy).

## 6. Deploy the backend on Render Free

The repository includes [`render.yaml`](render.yaml). The dashboard can create the service from the GitHub repository, or you can create a Blueprint from that file. Do not select a paid plan.

1. Sign in at [Render](https://dashboard.render.com/).
2. Select **New → Web Service** (or **New → Blueprint** and select the repository if using `render.yaml`).
3. Connect the private GitHub repository and select `main`.
4. For a Web Service, set root directory to the repository root, runtime to Python, region to a free region near Neon and instance type to **Free**.
5. Enter:

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements-lock.txt` |
| Start command | `sh scripts/start_render.sh` |
| Health check path | `/ready` |
| Python version | `3.13.1` |
| Auto deploy | Off until the owner is ready to deploy reviewed commits |

6. Add the environment variables below. Paste database URLs directly into Render’s environment-variable editor; do not put them in `render.yaml` or Git. After Render displays the service URL, set `EVENTIFY_ALLOWED_ORIGINS` to that exact HTTPS origin (for example `https://your-service.onrender.com`) before testing sign-in. The startup command disables automatic proxy-header trust, so the explicit origin is needed for the HTTPS origin check. If using Vercel, include both Render and Vercel origins separated by a comma.
7. Deploy. Review build and runtime logs. Render Free services do not provide a persistent disk or general shell workflow; the service runs the migration command at startup.
8. Copy the Render URL, such as `https://eventify-v4.onrender.com`, and check `/health` and `/ready`.

`render.yaml` uses Python 3.13.1, the lock file, one Uvicorn worker and the Render-provided `PORT`. `scripts/start_render.sh` refuses SQLite, sets production and secure-cookie flags, runs migrations, then starts FastAPI on `0.0.0.0`. Hosted application startup also refuses SQLite and rejects PostgreSQL URLs without TLS. The application verifies the schema during lifespan startup; migration calls are idempotent and serialized.

Render documents Python version selection through the `PYTHON_VERSION` environment variable or `.python-version` file in [its Python version guide](https://render.com/docs/python-version). Port binding and health checks are covered by [Web Services](https://render.com/docs/web-services) and [Health Checks](https://render.com/docs/health-checks).

## 7. Database migrations and persistent records

For a fresh Neon database, the application creates the SQLModel schema and applies the committed PostgreSQL revisions in `backend/migrations/versions/`:

1. `v0001_core_schema` creates the schema.
2. `v0002_venue_integrity` enables `btree_gist`, backfills venue occupancy and installs the range exclusion constraint and synchronization triggers.
3. `v0003_audit_and_appointment_guards` adds append-only/immutability triggers, appointment checks and indexes.

Migration revision numbers are recorded in `eventify_schema_version`; schema compatibility reports V4 schema 9. A transaction-scoped PostgreSQL advisory lock serializes concurrent migration attempts. Startup refuses unversioned existing PostgreSQL tables rather than adopting them silently.

`EventDocument.content` stores generated proposals, reports, receipts and certificates as database bytes. Other evidence and audit records also remain in PostgreSQL, so they survive Render restarts and redeploys. Keep the one Render service instance at Free tier; multiple web processes are limited to one worker in `scripts/start_render.sh` to reduce database pressure.

The local SQLite migration code and SQLite triggers remain in place. `EVENTIFY_DB_URL` accepts either file-backed SQLite or PostgreSQL. Hosted mode (`EVENTIFY_ENV=production` or Render) requires a PostgreSQL URL and will not silently create a temporary SQLite file.

## 8. Provision the first administrator and demo data

### First administrator

Render Free does not provide a service shell for running the interactive seed command. Run the existing `backend.seed` command once from your trusted local machine with the Neon **direct** URL in `EVENTIFY_DB_URL`. Enter the admin password at the prompt; do not put it in a shell command or source file. The seed command runs the idempotent migration path and creates only the selected administrator.

For Windows, open PowerShell at the repository root. Enter the direct URL at an interactive secure prompt, then run the seed command in the same shell. Clear the environment variable afterwards. Keep the terminal private and don’t include the URL in a transcript:

```powershell
$secureUrl = Read-Host 'Paste the Neon direct URL' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureUrl)
try { $env:EVENTIFY_DB_URL = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
$env:EVENTIFY_ENV = 'hosted'
.\.venv-v4\Scripts\python.exe -m backend.seed admin@example.edu institute_admin eventify-demo
Remove-Item Env:EVENTIFY_DB_URL
Remove-Item Env:EVENTIFY_ENV
```

Use a different email and institute identifier for the actual institution. The prompt asks for the password without echoing it.

### Optional fictional hosted demonstration

The existing `scripts/provision_demo.py` still defaults to the local persistent SQLite demo and remains opt-in. Hosted mode requires an explicit PostgreSQL URL, explicit confirmation and a local credential output path. It uses the existing application workflows and controlled fixture time; it does not run on application startup. It generates fresh high-entropy demo passwords, reuses its local credential file for idempotent reruns, and leaves the CESA–GDG venue conflict unresolved.

Run it from a trusted local machine with a **separate Neon demo project/database**, not a production institution database. Hosted provisioning refuses a database name without `demo`, requires `EVENTIFY_DEMO_MODE=hosted`, an explicit confirmation phrase and a local credential file. The credential file is bound to the sanitized host/database name, so it cannot silently reuse the same passwords against another database. Never commit or share that file publicly. Do not reuse local demo passwords.

Windows PowerShell example (run from the repository root after creating the virtual environment). Paste the direct URL at the secure prompt, not on the command line. Use a Neon database whose database name includes `demo`:

```powershell
$secureDemoUrl = Read-Host 'Paste the dedicated Neon demo direct URL' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureDemoUrl)
try { $env:EVENTIFY_DEMO_DATABASE_URL = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
$env:EVENTIFY_DEMO_MODE = 'hosted'
$env:EVENTIFY_DEMO_CONFIRM = 'I_UNDERSTAND_THIS_WRITES_DEMO_DATA'
$env:EVENTIFY_DEMO_CREDENTIALS_PATH = (Join-Path $HOME '.eventify-v4/hosted-demo-credentials.json')
New-Item -ItemType Directory -Force (Split-Path $env:EVENTIFY_DEMO_CREDENTIALS_PATH) | Out-Null
try { .\.venv-v4\Scripts\python.exe scripts/provision_demo.py } finally {
    Remove-Item Env:EVENTIFY_DEMO_DATABASE_URL,Env:EVENTIFY_DEMO_MODE,Env:EVENTIFY_DEMO_CONFIRM,Env:EVENTIFY_DEMO_CREDENTIALS_PATH -ErrorAction SilentlyContinue
}
```

macOS/Linux equivalent:

```bash
read -rsp 'Paste the dedicated Neon demo direct URL: ' EVENTIFY_DEMO_DATABASE_URL; echo
export EVENTIFY_DEMO_DATABASE_URL
export EVENTIFY_DEMO_MODE=hosted
export EVENTIFY_DEMO_CONFIRM=I_UNDERSTAND_THIS_WRITES_DEMO_DATA
export EVENTIFY_DEMO_CREDENTIALS_PATH="$HOME/.eventify-v4/hosted-demo-credentials.json"
mkdir -p "$(dirname "$EVENTIFY_DEMO_CREDENTIALS_PATH")"
umask 077
.venv-v4/bin/python scripts/provision_demo.py
unset EVENTIFY_DEMO_DATABASE_URL EVENTIFY_DEMO_MODE EVENTIFY_DEMO_CONFIRM EVENTIFY_DEMO_CREDENTIALS_PATH
```

The provisioner makes new high-entropy passwords and writes them only to the local credential file. Store that file in a password manager or similarly restricted location, distribute accounts only to the intended demonstration group, and rotate any shared passwords afterwards. The script creates the four committees, nine staff/admin users, five students, five venues and five events by using authenticated application routes. It creates the registration and team fixtures, attendance, feedback, approved financial evidence, report and integrity review, while leaving Build with Google AI pending against the confirmed CodeSprint reservation. It does not reset an existing database; use a new dedicated demo database for the first run.

The script is destructive only in the ordinary sense that it creates demo records in the selected database; it does not clear the database. Review the target URL and ensure it points to an empty demonstration database before running it. It can be rerun to complete the same fixture set without creating duplicate records.

Do not use the public application’s normal login as a provisioning backdoor. Do not put an admin password, activation codes, session tokens or database URL in GitHub Actions logs or source files.

## 9. Optional Vercel Hobby reverse proxy

The `vercel-proxy/vercel.json` project is a rewrite-only project. It serves no second backend. The Render URL placeholder must be replaced with the actual Render origin before deploying.

1. Sign in to [Vercel](https://vercel.com/).
2. Import the private GitHub repository from your personal account. Choose **Other** if asked for a framework.
3. Set the project root directory to `vercel-proxy/`. Leave build and install commands empty; do not add a FastAPI runtime.
4. Open `vercel-proxy/vercel.json` and replace `https://replace-with-render-service.onrender.com` with the exact HTTPS Render service origin. This is a source change; review and push it to `main`, then redeploy Vercel.
5. Use the free Hobby plan only for personal, non-commercial use consistent with Vercel’s current terms. Complete deployment and open the generated `vercel.app` URL.
6. Add that exact Vercel origin (scheme plus hostname, no path) to Render’s `EVENTIFY_ALLOWED_ORIGINS`, comma-separated if adding a custom domain too. Save and redeploy the Render service.
7. Check the homepage, CSS/JS, `/health`, `/ready`, login, logout and a portal action through Vercel. Browser fetches remain same-origin at the proxy. The rewrite forwards requests and cookies to Render; the backend sets `Cache-Control: no-store`, and the proxy explicitly disables external rewrite caching.
8. For a custom domain, add it in the Vercel project and DNS provider, then add its exact `https://...` origin to `EVENTIFY_ALLOWED_ORIGINS`. Keep HTTPS enabled.

Vercel’s [external rewrites](https://vercel.com/docs/routing/rewrites) preserve the browser URL and forward requests to an external origin. Vercel’s external rewrite caching behavior changed in April 2026, so this project explicitly sets `x-vercel-enable-rewrite-caching: 0`; see [caching external rewrites](https://vercel.com/docs/routing/rewrites#caching-rewrites-to-external-origins). The Vercel Function 4.5 MB request/response limits are documented for Functions; this project uses a rewrite, not a Vercel Function. The Eventify backend itself limits streamed POST bodies to 6,000,000 bytes. Verify representative file uploads/downloads after deployment; do not disable security controls to work around platform limits. External rewrite requests have a 120-second maximum timeout on Vercel.

## 10. Environment variables

| Variable | Required | Purpose / example | Sensitive? |
|---|---|---|---|
| `EVENTIFY_DB_URL` | Yes in Render; optional locally | Pooled Neon URL, `postgresql://...-pooler.../dbname?sslmode=require`. Local SQLite example: `sqlite:///./eventify-v4-local.db`. | Yes for PostgreSQL URL |
| `EVENTIFY_MIGRATION_DB_URL` | Recommended in Render | Direct Neon URL, `postgresql://.../dbname?sslmode=require`, used only for migration calls. | Yes |
| `DATABASE_URL` | Alternative to `EVENTIFY_DB_URL` | Standard platform PostgreSQL URL; normalized to psycopg and TLS by the app if needed. | Yes |
| `EVENTIFY_ENV` | Required in Render | Set `production`; prevents hosted SQLite fallback. `hosted` can be used for the one-off local seed command. | No |
| `EVENTIFY_SECURE_COOKIES` | Required in Render | Set `1`, so login cookies always use HTTPS-only flag behind proxies. | No |
| `EVENTIFY_ALLOWED_ORIGINS` | Required on Render | Exact comma-separated HTTPS origins, beginning with the generated Render origin and optionally adding Vercel/custom origins, e.g. `https://your-service.onrender.com,https://project-name.vercel.app`. No wildcard. | No |
| `PORT` | Render-provided | Render’s listening port; consumed by `scripts/start_render.sh`. | No |
| `PYTHON_VERSION` | Render configuration | `3.13.1`. | No |
| `EVENTIFY_DEMO_MODE` | Hosted demo only | `hosted`; enables explicit cloud provisioning behavior. | No |
| `EVENTIFY_DEMO_DATABASE_URL` | Hosted demo only | Direct URL for the dedicated demo DB. | Yes |
| `EVENTIFY_DEMO_CONFIRM` | Hosted demo only | Exact one-run confirmation string documented above. | No |
| `EVENTIFY_DEMO_CREDENTIALS_PATH` | Optional | Private local output path for generated demonstration credentials. | Path is not secret; file is |

The app supports no `SECRET_KEY` variable; session tokens use existing database login records. Do not invent unconsumed settings. Never log or print connection URLs.

## 11. Post-deployment verification

Check in this order:

- [ ] Render build completed and logs show migrations completed without errors.
- [ ] `https://<render-service>.onrender.com/health` returns `{"ok":true}` and `/ready` returns `{"ready":true}`.
- [ ] The first administrator can log in and out with HTTPS cookies.
- [ ] Committee, Member, Convenor, Institute Admin and Student portals show their correct role-specific views.
- [ ] Cross-committee and cross-institute access is denied.
- [ ] A member can create and submit a proposal; readiness results render.
- [ ] Admin can inspect availability, create maintenance blocks and detect venue conflicts. Simultaneous conflicting approvals must leave at most one confirmed reservation.
- [ ] Convenor/admin approval, budget approval and publication complete atomically.
- [ ] Students can register, waitlist, create teams, accept invitations and download QR tickets.
- [ ] Attendance/check-in, document uploads/downloads, expenses, receipts, feedback, certificates, reports and integrity assessments work.
- [ ] Restart/redeploy Render and confirm database records and document bytes remain.
- [ ] Through Vercel, test assets and all four portal workflows. Inspect response headers and confirm private authenticated responses are not cached.
- [ ] Check one upload near the backend’s supported size and one download through both Render and Vercel. If Vercel rejects payload sizes, use the Render URL for large transfer tests and review current provider limits; do not turn off application protections.
- [ ] Watch Render sleep/wake latency and Neon compute, storage and egress quotas.

## 12. Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| Render exits before listening | Missing PostgreSQL URL, invalid direct URL or Python dependency install error | Inspect runtime logs. Verify `EVENTIFY_DB_URL` is a PostgreSQL URL, migration URL is direct, and build installs `requirements-lock.txt`. Never use SQLite for hosted service. |
| `/health` works but `/ready` returns 503 | Migration incomplete, extension unavailable, schema version/constraint missing | Check logs, verify `btree_gist` extension permission, and rerun the exact committed migration code with a direct URL from a trusted local shell. Do not manually change `eventify_schema_version`. |
| `No module named psycopg` | Lock file not installed or wrong build command | Use `pip install -r requirements-lock.txt` and redeploy. |
| `unversioned tables` migration error | Neon database already contains untracked or partial tables | Do not let startup adopt them. Create a new empty Neon project or investigate and back up the database before any cleanup. |
| Connection timeout or SSL error | Bad URL, wrong Neon hostname, pooled URL typo, or TLS query absent | Copy the pooled and direct URLs again from Neon Connect. Keep `sslmode=require`; use pooler for app and direct for migration. |
| Pooler transaction/session error | Session-level feature used on Neon transaction pool | Use transaction-scoped locks. The migrations use `pg_advisory_xact_lock`; do not substitute session-level advisory locks or temporary tables. |
| Render does not open a port | Service bound to localhost or fixed port | Use the checked-in start script; it binds `0.0.0.0:$PORT`. |
| Render service is slow after idle | Free Web Service sleeps | First request can take about a minute. This is a free-tier limitation. |
| Document data disappears | Code writes a filesystem file instead of the `EventDocument.content` database field | Use the current V4 document endpoints; confirm the stored record in the application. Render filesystem is ephemeral. |
| Vercel 404 | Wrong project root, missing `vercel.json`, or route deployment not completed | Set root to `vercel-proxy/`, verify the JSON, redeploy. |
| Vercel 500 / rewrite origin error | Placeholder or wrong Render origin, Render sleeping or timeout | Replace the placeholder with exact HTTPS Render origin and test it directly first. Vercel external rewrite timeout is 120 seconds. |
| Login works on Render but not Vercel | `EVENTIFY_ALLOWED_ORIGINS` lacks exact Vercel origin or cookies not Secure | Add exact HTTPS Vercel origin and set `EVENTIFY_SECURE_COOKIES=1`; redeploy Render. Keep SameSite Strict. |
| Vercel content seems stale | External rewrite caching configuration missing or overridden | Check `x-vercel-enable-rewrite-caching: 0`, `Cache-Control: no-store`, and inspect Vercel routing configuration. |
| Upload gives 413 | Backend 6 MB POST limit or provider limit | Reduce upload size or use direct Render origin for large file transfer. Do not disable validation. |
| PostgreSQL conflict returns 409 | Expected duplicate/overlap exclusion constraint | Review existing reservation and maintenance periods, including setup/cleanup buffers. A high readiness score cannot override the constraint. |
| Demo provisioning refuses to run | Hosted confirmation missing, invalid URL, production flag set, or incomplete credentials file | Review all `EVENTIFY_DEMO_*` values, ensure dedicated demo DB, and keep credential output file private. Do not remove the explicit confirmation. |
| Provisioning fails partway | One workflow step rejected or existing record has different fixture data | Keep logs private, inspect database state, and rerun idempotently after correcting the cause. Do not drop the database or overwrite existing institute records. |

## 13. Updating, backups and recovery

- Push reviewed commits to private `main`; Render Blueprint can keep auto deploy disabled so an owner chooses the deploy in the dashboard.
- Every release that changes schema should first run local SQLite tests and PostgreSQL integration tests. Review the new migration revision and back up Neon before allowing Render startup to apply it.
- Neon Free currently lists a manual snapshot and six-hour instant restore history. Export a logical backup with `pg_dump` using a direct URL before important changes. Store the backup outside Git and verify it can be restored to a separate test database. Do not assume free-tier provider restore history is a long-term backup.
- Database migrations are forward-only in this implementation. To roll back application code, use Render’s previous deploy/commit only when its schema remains compatible. Do not roll back the database schema by editing revision rows.
- Rotate Neon credentials in Neon, update both Render secret URL variables, redeploy, then revoke the old role/password. Rotate demo account passwords before sharing.
- Inspect Render deploy and runtime logs and Neon connection/usage graphs. Avoid logging free-text feedback or secrets.
- If the Render URL changes, update the Vercel external rewrite destination and `EVENTIFY_ALLOWED_ORIGINS`, review the change, then redeploy both services.
- Preserve local SQLite files as independent local databases. Do not set hosted URLs to local files or copy hosted state over them.

### Optional explicit SQLite-to-PostgreSQL copy

`scripts/migrate_sqlite_to_postgres.py` is a one-off data copy tool for a separately authorized **schema 9** SQLite source and an empty PostgreSQL destination. It opens SQLite read-only, checks schema version/integrity/foreign keys, requires an empty migrated PostgreSQL database, copies all SQLModel tables in foreign-key order, preserves record IDs and binary document content, and refuses a non-empty destination. It is never called during startup.

Do not use it with the original schema 6 database or the persistent local demonstration database. The hosted fictional demo is generated directly in its dedicated Neon database through the explicit demo provisioning script instead.

## 14. Quick checklist

1. [ ] Confirm private repository visibility and correct `main` branch.
2. [ ] Create a Neon Free project; save pooled and direct URLs privately.
3. [ ] Create a Render Free Web Service from `render.yaml` or configure the listed commands.
4. [ ] Set Python 3.13.1, both DB URLs, production mode, secure cookies and `/ready` health check.
5. [ ] Deploy and verify `/health`, `/ready`, and first admin login.
6. [ ] Optionally provision demo records against a dedicated Neon demo database; retain generated credentials locally.
7. [ ] If desired, create Vercel Hobby rewrite project using `vercel-proxy/`, replace the Render URL, and configure allowed origins.
8. [ ] Verify all portal workflows, conflicts, files, cookies, no-cache headers and database persistence.
9. [ ] Monitor free-tier usage, backups, logs and future schema migrations.
