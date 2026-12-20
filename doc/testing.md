# Validation record

## Environment and commands

Windows, Python 3.13.1, Chrome, Playwright 1.56.0. Run from the project root in a disposable environment. The tests create temporary databases and synthetic accounts. Keep EVENTIFY_DB_URL separate from real data even for imports.

```powershell
py -3.13 -m venv .venv-test
$p = ".\.venv-test\Scripts\python.exe"
$env:EVENTIFY_DB_URL="sqlite:///./.venv-test/isolated.db"
& $p -m pip install -r requirements.txt
& $p -m pip install playwright==1.56.0
& $p -m pip check
& $p -m compileall -q backend
& $p -m unittest discover -s tests -v
$env:EVENTIFY_SCREENSHOTS=".venv-test/screens"
& $p -m tests.browser
& $p -m tests.admin_browser
```

Use requirements-lock.txt instead of requirements.txt for the exact Windows runtime resolution used for release review. Chrome must be installed or EVENTIFY_CHROME must point to a compatible executable. Browser timing is machine-dependent. Avoid suspend or system clock jumps during time-sensitive tests.

## Measured results

| Checkpoint | Automated tests passed | Browser workflows passed |
|---|---:|---:|
| A baseline | 33 | 2 |
| B readiness | 34 | 2 |
| C integrity | 35 | 2 |
| D intelligence and handover | 37 | 2 |
| E security | 38 | 2 |
| F baseline before PostgreSQL work | 43 | 2 |

The final Python 3.13.1 SQLite run reported 44 passed, zero failed and one PostgreSQL test skipped because `EVENTIFY_PG_TEST_URL` was deliberately unset. The PostgreSQL integration test was then run separately on a fresh PostgreSQL 16 database and passed, including simultaneous migration initialization, reservation and maintenance overlap prevention, capacity/team races, appointment overlap, immutable records and binary document persistence. Both browser workflows passed on isolated SQLite files. The hosted demo provisioner also completed twice against a separate disposable PostgreSQL demo database and retained the same event IDs, demonstrating idempotent reruns. `pip check` passed and `pip-audit -r requirements-lock.txt` reported no known vulnerabilities during the final review. Starlette still reports a future deprecation of its HTTPX test-client adapter. Logs and synthetic screenshots remain private in the development workspace under `.local-backup/v4`.

Coverage includes server role checks, cross-committee and cross-institute requests, appointments, protected downloads, malformed submissions, stale versions, evidence changes and immutable reviews. Concurrent tests race independent approvals and seat requests. Browser checks cover invitations, draft readiness, timed revisions, conflicts, publication, team consent, receipt and expense decisions, tickets, check-in, feedback, certificates, audit generation and approval, handover publication and template copying. Layout checks run at 375 and 1280 pixels with a non-IST browser context. This is not a complete accessibility or load audit.

A separate disposable original V3 database with a published booking was backed up and migrated from version 6 to 9 twice. All original column values across 26 tables matched, including document bytes and hashes. SQLite foreign-key and integrity checks passed. Other supported version paths use simulated schemas, with additional targeted legacy column removal, rollback and trigger-repair tests. There were no archived historical production fixtures in the test suite.

The test suite exercises the application rather than a deployed reverse proxy. Dependency advisory results and configuration gaps are recorded in [security](security.md). Hosted Render, Neon and Vercel endpoints have not been configured or verified.
