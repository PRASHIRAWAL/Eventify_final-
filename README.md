# Eventify++ V4

Integrated Institutional Event Governance and Intelligence System. This is a private review build; ownership and redistribution terms remain subject to the project owner’s review.

## Run locally

Use Python 3.13 and a new virtual environment. SQLite remains supported for local development and demonstration. Choose a database file that does not already exist for a clean installation.

```powershell
py -3.13 -m venv .venv-v4
.\.venv-v4\Scripts\python.exe -m pip install -r requirements-lock.txt
$env:EVENTIFY_DB_URL = 'sqlite:///./eventify-v4-local.db'
.\.venv-v4\Scripts\python.exe -m backend.migrate
.\.venv-v4\Scripts\python.exe -m backend.seed admin@example.edu institute_admin example-institute
.\.venv-v4\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

The seed command prompts for a password. Open <http://127.0.0.1:8000/>. On macOS/Linux, use `python3.13 -m venv .venv-v4`, `.venv-v4/bin/python ...` and `export EVENTIFY_DB_URL='sqlite:///./eventify-v4-local.db'` for the corresponding commands. Keep the development server on localhost.

`EVENTIFY_DB_URL` can select a file-backed SQLite database or PostgreSQL. Without it, the application selects a separate `eventify-v4.db` file; it never falls back to the older V2/V3 database. Hosted mode refuses SQLite and requires PostgreSQL. Do not point local setup at an original or persistent demonstration database unless you have a verified backup and intend to use it.

## Deployment

The reviewed cloud target is GitHub + Render Free + Neon Free PostgreSQL, with an optional Vercel Hobby reverse proxy. The application frontend remains served by FastAPI on Render. See the full [free deployment guide](DEPLOY.md) for account setup, migrations, environment variables, demonstration provisioning, limits, and troubleshooting. No cloud application is considered deployed until its hosted workflows have been verified.

The current Render deployment is available at [eventify-final.onrender.com](https://eventify-final.onrender.com). See the [live deployment audit](doc/LIVE_DEPLOYMENT_AUDIT.md) for public endpoint checks, isolated test results, owner-reported manual verification, and checks that remain blocked.

## Application reference

The four portals cover students, committee members, committee convenors, and institute administrators. The feature reference, workflow case study, and demonstration evidence are linked below.

- [Complete feature reference](doc/FEATURES.md)
- [Event lifecycle workflow case study](doc/WORKFLOW.md)
- [Demonstration and validation report](doc/DEMO_REPORT.md)
- [V4 scheduling](doc/scheduling_v4.md)
- [Architecture](doc/architecture.md)
- [Database model](doc/database.md)
- [Role permissions](doc/permissions.md)
- [API reference](doc/api.md)
- [Assessment methodology](doc/algorithms.md)
- [Testing and validation](doc/testing.md)
- [Security notes](doc/security.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)
- [Contributors](AUTHORS.md)
- [Contribution record](CONTRIBUTIONS.md)
- [Ownership review](COPYRIGHT.md)

## Testing

Install test dependencies using `python -m pip install -r requirements-test.txt`. Run `python -m unittest discover -s tests -v`, `python -m tests.browser`, and `python -m tests.admin_browser`. PostgreSQL integration tests run separately against a disposable database; see [DEPLOY.md](DEPLOY.md#3-clone-and-run-locally). Never point tests at the original or persistent demonstration database.

The versioned SQLite and PostgreSQL schema mechanisms and the explicit hosted demo provisioner are documented in DEPLOY.md. Demo provisioning is opt-in and never runs during application startup.
