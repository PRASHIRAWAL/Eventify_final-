# Eventify++ V4 Live Deployment Audit

**Audit date:** 21 December 2026<br>
**Live application:** [eventify-final.onrender.com](https://eventify-final.onrender.com)<br>
**Source reviewed:** `main` at `097b4f6dcf10538220188b00d94d39df3a97aaa4`<br>
**Result labels:** PASS = evidence observed; FAIL = a confirmed defect; BLOCKED = the check needs access or approval not available; NOT TESTED = outside this audit's executed scope.

## Scope and safety

This review used public HTTP requests, unauthenticated authorization probes, live browser screenshots, and isolated local SQLite/PostgreSQL databases. It did not write to the hosted database, restart Render, alter application code, or deploy changes. The live demonstration conflict and manually created records were left untouched. No original or persistent local SQLite database was used as a test target.

The private hosted credential file was not present at `C:\Users\Windows\.eventify-v4\hosted-demo-credentials-neonbd.json` during the final access check. The local demonstration credentials belong to a local SQLite database and were not tried against the hosted site. Consequently, authenticated live checks requiring those accounts could not be performed safely.

## Architecture and environment

The public application is served by the existing FastAPI application on Render, with PostgreSQL on Neon. Vercel is an optional public reverse proxy; public checks in this audit used the Render URL supplied above. The source contains the FastAPI backend, static frontend and database-backed application. In an earlier owner-reported read-only check, Neon database `neondb` was PostgreSQL 18.7, schema compatibility 9, migration revision 3, with 32 tables; pooled and direct connection endpoints resolved to the same database and that check observed zero users. This is a historical snapshot only, not the current database count or a query repeated during this audit. The owner's later manual account and workflow activity may have changed the contents.

## Live public checks

| Scenario | Expected | Actual evidence | Result |
|---|---|---|---|
| Health endpoint | HTTP 200 and healthy response | `GET /health` returned 200 and `{"ok":true}` | **PASS** |
| Readiness endpoint | HTTP 200 and ready response | `GET /ready` returned 200 and `{"ready":true}` | **PASS** |
| Public application and login | Public pages load | `/` and `/login` returned HTTP 200 | **PASS** |
| API schema endpoint | Public schema endpoint responds | `/openapi.json` returned HTTP 200 | **PASS** |
| Frontend resources | JS, CSS, logo and font load | `/dashboard.js`, `/common.js`, `/style.css`, `/logo.png` and the Poppins font returned HTTP 200 | **PASS** |
| Sensitive response caching | Private and authenticated material must not be cached publicly | Checked responses had `Cache-Control: no-store` | **PASS** for sampled routes |
| Anonymous dashboard/data access | Protected data must reject an anonymous request | `/dashboard`, `/analytics/institute`, `/analytics/committee/1`, `/events/1/readiness`, `/events/1/integrity-audit` and `/events/1/documents/1` returned HTTP 401 | **PASS** |
| Deployed frontend identity | Deployed frontend should correspond to reviewed source | SHA-256 hashes for downloaded `dashboard.js`, `common.js` and `style.css` matched the local `main` commit after normalizing Windows CRLF line endings | **PASS** for these three files |
| Live authenticated sessions and portals | Each role can sign in and use authorized pages | Hosted credential file unavailable; no authenticated live context was created | **BLOCKED** |
| Live cross-committee isolation and document permissions | Foreign-scope requests rejected while allowed requests succeed | Anonymous denial was checked, but authenticated role/scope comparison needs live accounts | **BLOCKED** |
| Live database counts and record reconciliation | Hosted stored data agrees with the portals | Prior owner-reported schema snapshot exists; no current credentialed read-only query was possible | **BLOCKED** for current counts |

An `GET /events` probe returned 405 because that route does not support the tested method; it was not used as an authorization or application failure finding.

### Public screenshots

These are actual screenshots captured from the live application without authentication. They contain no credentials or private records.

| Page | Screenshot |
|---|---|
| Public home | ![Live Eventify++ public home page](images/live-audit/live-home.png) |
| Login | ![Live Eventify++ login page](images/live-audit/live-login.png) |

No authenticated portal screenshots are included because the hosted account credentials were unavailable.

## Existing manual verification

The owner reports that the following hosted workflows were already manually verified: authentication across the four portals, student account creation, event proposal and submission, convenor recommendation, institute administrator approval and publication, student registration, team creation and invitations, QR ticket generation, attendance check-in, feedback submission and certificate release. These are recorded as **PASS (owner-reported manual verification)**, not as workflows rerun by this audit. The audit intentionally did not repeat those writes. The earlier zero-user database snapshot above predates or otherwise does not establish the state after these later manual workflows; no current count is inferred from it.

## Isolated automated verification

The following checks used disposable test databases and local test application instances. They are not live production database tests.

| Scenario | Expected | Actual | Result |
|---|---|---|---|
| Full SQLite backend regression suite | Existing tests pass without touching the persistent demo DB | 45 tests ran: 44 passed and 1 PostgreSQL-only test was skipped because no PostgreSQL URL was supplied to this suite | **PASS** |
| PostgreSQL integration and race suite | PostgreSQL-specific schema, constraints, transaction and persistence behavior passes | `tests/test_postgresql.py`: 1 test passed against disposable PostgreSQL 16 database `eventify_liveaudit_test` | **PASS** |
| Browser workflows | Representative four-role and institute administration workflows complete | Both isolated browser workflows reported passed | **PASS** |
| Booking overlap, buffers and maintenance constraints | Conflicting active reservations/blocks cannot coexist | Regression and PostgreSQL integration cases passed on isolated databases | **PASS** (isolated) |
| Concurrent booking and registration/team races | Concurrent operations preserve constraints and capacity | PostgreSQL integration race checks passed | **PASS** (isolated) |
| Readiness/integrity snapshots and evidence behavior | Snapshot/version and evidence rules hold | Covered by backend regression and PostgreSQL integration suite | **PASS** (isolated) |
| Role, committee and institute authorization | Tests enforce scope and role restrictions | Covered by regression suite and browser workflows | **PASS** (isolated) |
| Migration and clean initialization | Schema initializes/migrates on a clean disposable DB | SQLite migration regression and PostgreSQL fresh initialization/integration checks passed | **PASS** (isolated) |

An earlier suite process was stalled for an unusually long period and then reported one time-sensitive onboarding failure because its fixed future fixture had aged while the process was stalled. A fresh isolated run completed with the 44-pass/one-skip result above. This is a test-fixture timing sensitivity, not a reproduced application defect; long-stalled test runs should be rerun promptly in a fresh process.

## Feature-area audit status

| Feature area | Live status | Isolated status / notes |
|---|---|---|
| Intelligent venue allocation, setup/cleanup, alternatives, maintenance and simultaneous approval prevention | **BLOCKED** for authenticated live examination | **PASS** in regression and PostgreSQL integration coverage; resolution rehearsal is isolated to protect the live unresolved conflict |
| Readiness score, mandatory gates, missing documents, stale detection and recalculation | **BLOCKED** live | **PASS** in isolated backend coverage; live records were not changed |
| Integrity evidence, independent review and stale evidence | **BLOCKED** live | **PASS** in isolated tests and previously reported manual completed-event workflow |
| Financial approval, expenses, audit records and access restrictions | **BLOCKED** live | **PASS** in isolated lifecycle coverage; hosted records not queried during this audit |
| Institutional and committee analytics, continuity and four planning tools | **BLOCKED** for authenticated live reconciliation | **PASS** to the extent covered by isolated regression workflows; no trained prediction claim is made from the small demonstration history |
| Sessions, cross-scope authorization and protected documents | Anonymous protected-route denial **PASS**; authenticated live verification **BLOCKED** | **PASS** in regression and browser tests |
| Hosted PostgreSQL persistence and migration | Readiness endpoint **PASS**; current credentialed inventory check **BLOCKED** | **PASS** in isolated PostgreSQL suite; prior owner-reported Neon schema check noted above |

## Defects, limitations and untested items

No confirmed live application defect was found in the public checks. The two UI validation messages previously reported by the owner (“Event type restricted” and “No eligible participant”) are consistent with category restrictions and existing team membership eligibility; the screenshots alone do not demonstrate a defect.

The following remain unverified live: authenticated access to each portal, authenticated cross-committee and student boundaries, live document download rules, current hosted table counts, exact hosted record reconciliation, current live event conflict details, authenticated alternatives, private dashboard cache behavior, and persistence after a Render restart. Restart verification was not performed because the user explicitly prohibited restarting without approval. **NOT TESTED:** controlled-time production behavior, destructive behavior, load behavior, and concurrent writes against the hosted database; these were deliberately excluded to avoid changing or stressing live data.

## Release-readiness assessment

**Public deployment smoke checks: PASS.** **Isolated regression and PostgreSQL integration checks: PASS.** **Previously completed manual hosted workflows: PASS (owner-reported).** **Complete automated live audit: BLOCKED** until the private hosted credentials are restored through the intended local secret store and authenticated, read-only/live-safe checks can be run. This evidence supports a private technical version freeze for the reviewed source and isolated test result, but not an assertion that every authenticated live feature has been independently reverified in this audit.

No application code change or redeployment is indicated by the evidence collected here. The pre-existing local modification to `scripts/provision_demo.py` was left untouched and must not be confused with an audit change.
