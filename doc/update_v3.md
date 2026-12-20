> Historical document. See [V4 release notes](update_v4.md) for the active system.

# Eventify++ V3 release notes

19 December 2026 · Branch `v3` · Based on `v2` at `fb43287`

[Four-role feature guide and multi-user walkthrough](features_v3.md) · [Installation](../README.md#first-start-on-windows) · [Test inventory](#test-inventory)

## What changed

| Area | Changes in V3 |
| --- | --- |
| Committee member | New Proposal beside Events, grouped form, one event date, PO1–PO12, conditional team size, updated Word proposal, editable directory profile, document explorer and standalone tools. |
| Committee convener | Committee overview, approval queue, revision dialogs, priority forwarding, shared directory and folders, institute calendar filters, performance and budget views. |
| Joint event management | One event header and approval tracker, role-specific actions and URL-addressable tabs. Feedback drafts, check-in without assignments, receipt review, certificate preview, downloadable reports and chronological history. |
| Institute administrator | Nine independent views. Manage committees, appointments, venues, bookings, approvals, documents and finance. Filter analytics, compare conflicting proposals, suggest dates or venues and use month or week calendars. |
| Students | Existing registration, waitlist, teams, QR tickets, feedback, complaints and certificates remain connected to the revised workflows. Prior registrations and earned certificates remain accessible when a completed event’s committee becomes inactive. The student interface has not received a dedicated redesign in this release. |
| Access control | New faculty accounts need a current appointment. Each protected request checks membership dates and institute scope. Previous reviewers stay in history. Committee-private records remain separate from the institute-wide published calendar. |

### Scheduling and review

New date-only events use the half-open interval from midnight IST to the next midnight. Registration closes when the event date starts. Existing timed schedules retain their precise setup and teardown bounds. Changing the date of a timed proposal deliberately switches it to date-level scheduling.

A pending request does not occupy the venue. The institute can compare requests, leave them pending or return one with comments and optional suggestions. Final approval rechecks capacity, category, accessibility and confirmed overlaps. SQLite serializes the transaction with `BEGIN IMMEDIATE`. Reservation, budget approval and publication commit together. Overlap triggers protect both inserts and updates. The losing request receives HTTP 409 and remains pending. An overlap warning for a different venue cannot override a confirmed booking in the requested venue.

### Compatibility changes

- The old member availability and event workforce, assignment and release operations are retired. Archived records stay in SQLite. The standalone workforce tool returns planning estimates without creating assignments. Existing clients should stop calling `/availability/member`, `/events/{id}/workforce`, `/events/{id}/assign` and `/events/{id}/release/{shift}`.
- Integrity assessments now cover venue readiness, capacity, budget, proposal evidence, registration demand and attendance history. Scores across formula versions are not directly comparable.
- The event-linked and standalone success classifiers share features. Date-level booking length is excluded because an all-day reservation does not establish event duration.
- The dashboard uses the same records for committee and institute views. The institute receives proposals formally forwarded for review. Editing a private draft does not publish it to the administrator.

## Installation and migration

Use Python 3.10 and follow the [Windows setup](../README.md#first-start-on-windows). For an existing installation, stop the running server and back up the code, uploaded content and SQLite database before migration. Set `EVENTIFY_DB_URL` to the same database for migration and startup if using a non-default path. The default file is `eventify-v2.db`. Keep the filename when upgrading.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m backend.migrate
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [the login page](http://127.0.0.1:8000/login). Verify [readiness](http://127.0.0.1:8000/ready) and sign in with an existing account. New installations need an admin account provisioned with the seed command in the README. There are no bundled accounts or passwords.

| SQLite schema | Upgrade behavior |
| --- | --- |
| 4 | Adds nullable profile fields, event date and document category. Older events keep stored timestamps. |
| 5 | Adds committee terms. Existing accounts with committee affiliations receive undated legacy terms on upgrade from earlier schemas. |
| 6 | Adds nullable committee name, description, category and academic year, plus the event’s recorded academic year. A version 5 database keeps its existing terms, including expired and future appointments. |

The migrator initializes an empty file or upgrades versions 1–5. Unknown populated unversioned databases are refused. Missing metadata remains unset. Complete committee information and review appointments through Committees. For rollback, stop the server and restore the matching pre-upgrade code and database backup together. There is no downgrade command. Preserve any newer data separately before restoring.

## Verify the release

Run from the repository root. Both browser runners accept `EVENTIFY_CHROME` pointing to a Chromium executable. They otherwise use installed Chrome. The browser package is a test dependency.

```powershell
.venv\Scripts\python.exe -m pip install playwright==1.56.0
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe -m tests.browser
.venv\Scripts\python.exe -m tests.admin_browser
```

Run the commands as separate processes. The suites use temporary SQLite files, synthetic accounts and random credentials. The browser runners start temporary loopback servers. They do not require the development server or its users. The date-only browser lifecycle advances the event transition clock for check-in. The prediction test uses synthetic historical outcomes only inside its temporary database.

## Test inventory

The [API and database suite](../tests/test_workflow.py) contains the following tests. Each name below follows the `test_` prefix.

| Test | Behavior verified |
| --- | --- |
| `lifecycle` | Draft through completion, registration queue, spending, receipt review, duplicate scans, feedback, complaints and report review. |
| `permissions` | Anonymous requests, wrong-role decisions, stale versions and private event access. |
| `conflict` | Overlap rejection, venue ranking and the SQLite reservation guard. |
| `capacity_race` | Two students compete for one seat. Exactly one is confirmed. |
| `team_consent` | Team invitation, explicit joining and captain cancellation. |
| `draft_revision_and_cancellation` | Revision versions, cancellation, invalidated tickets and released bookings. |
| `onboarding` | Administrator invitation, activation and single-use codes. |
| `return_revise_priority_and_files` | Committee changes, priority forwarding, Word revisions and attachments. |
| `browser_session` | Browser session credentials, dashboard access and logout. |
| `photo_scan` | QR image decoding and check-in. |
| `admin_return_and_publication_preferences` | Institute revisions, notification choices and calendar visibility. |
| `team_certificate_feedback_and_analytics` | Eligibility, feedback consent and uniqueness, PDF contents, aggregate metrics and retained certificate access. |
| `schedule_warning_and_individual_event` | Cross-venue overlap acknowledgement and individual-only registration. |
| `model_refuses_to_invent_prediction` | Insufficient-history result. |
| `v2_migration_preserves_event` | Upgrade of an older event with legacy registration defaults. |
| `trained_model_uses_historical_outcomes` | Classifier behavior when sufficient labeled history exists. |
| `supporting_document_authorization` | File preview, download contents and forbidden access. |
| `day_booking_and_finder` | Date validation, PO restrictions, Word contents, reservation boundaries and conflict search. |
| `member_directory_and_independent_tools` | Profile visibility, CSV validation, independent predictions and workforce estimates. |
| `annual_appointments_and_isolation` | Future handoff, expiry, pending review access and isolation. |
| `faculty_invitation_replacement_and_history` | Appointment required at login, replacement, retained reviewer identity and revocation. |
| `member_term_limits_and_post` | Member transfer, designation, previous notifications, documents and expiry. |
| `admin_directory_and_venues` | Committee creation and editing, unique code, appointments, member post, venue status and institute scope. |
| `simultaneous_competing_approvals` | Concurrent approvals, one confirmed booking, one pending request, suggestions, notification and cancellation. |
| `precise_reservation_keeps_buffered_interval` | Adjacent timed reservations coexist while a conflicting full-day request is blocked. |
| `four_role_multi_user_handoff` | One admin, two conveners, three committee members and two students collaborate under different permissions. |

### Verification on 19 December 2026

All 26 API and database tests passed. Both Chromium workflows passed on isolated databases. The simultaneous approval test returned one HTTP 200 and one HTTP 409. The live upgrade from schema 5 to 6 preserved the original columns and records across all 26 tables. SQLite integrity and foreign key checks passed, and both overlap triggers remained present.

### Browser suites

- [Four-role browser workflow](../tests/browser.py) checks separate logins, committee and venue setup, proposal editing, both revision dialogs, publication, synchronized folders, profile changes, standalone tools, tickets, QR entry, feedback drafts, certificates, charts, navigation and sign-out. It checks layouts at 375 and 1280 CSS pixels.
- [Administrator conflict workflow](../tests/admin_browser.py) prepares competing requests from two committees, compares them, publishes one and confirms the other approval is disabled. It also tests suggestions, venue search, venue editing and reactivation, budget visibility and designation updates.

## Operational limits

The implementation targets a single local SQLite server. Transactions serialize and dashboards retrieve full accessible histories. These tests do not establish production load capacity, physical camera behavior or compatibility with every browser. Keep backups and session secrets out of source control. Review deployment safeguards in the [README](../README.md#decisions-and-limits).
