> Historical document. See [V4 release notes](update_v4.md) for the active system.

# Eventify++ current status

Reviewed 12 December 2026 · main · commit `129b129` · local Windows checkout

> **Historical V3 audit.** This file describes an earlier application snapshot and is retained for development history. Its findings are not a current V4 feature or security assessment. Use [FEATURES.md](FEATURES.md), [DEMO_REPORT.md](DEMO_REPORT.md) and [WORKFLOW.md](WORKFLOW.md) for verified V4 behavior. V3 files and models marked as legacy are not included in the deployable V4 source tree.

**Eventify currently supports a single-browser demonstration of an event lifecycle.** A convenor can prepare an event, an institute administrator can review it, and a student can see approved events using the same browser profile and origin. These screens exchange browser data. A student on another device will not automatically see the event. Several real APIs exist alongside this demonstration, but the pages do not consistently use them.

## What can be trusted today?

| What the screen says | What actually happened | Status |
|---|---|---|
| Approved or added to calendar | The browser updated event lists or calendar entries. There is no matching event creation call to SQL. | Browser only |
| Ticket confirmed | A Google Form opened and the browser recorded an event ID immediately. The form may never have been submitted. | Demo |
| Venue available | A fixed set of rules passed. No booking or conflict check was made against reservations. | Demo |
| Feedback sent | The question list was saved locally with a sent flag. | Browser only |
| Report uploaded | The server may have saved a file, **or the error handler may have marked the event complete locally**. Check the server record. | Partial |
| Funds allocated | The admin interface updated its sample data or displayed a message. No financial transaction was recorded. | Demo |
| Predicted success | An API returned a score. The same response format covers model inference and a hand-written fallback. | Mixed |
| Service healthy | The API process answered. Its health route always returns true even when MongoDB fails. | Limited check |

## Evidence and scope

- **Verified locally** on [port 8000](http://127.0.0.1:8000/). The root, all 15 HTML files under Frontend (legacy V3 file not included in the V4 source tree), health and OpenAPI returned HTTP 200. The [API schema](http://127.0.0.1:8000/docs) listed 31 paths. Serving HTML only confirms that the page is accessible.
- **Verified with synthetic data.** A Workshop prediction with publicity 7, complexity 2, budget 8,000 and 50 registrations returned a score and analysis fields. A two-row CSV containing “great event” and “poor food” returned positive and negative classifications respectively. These checks establish response behavior, not accuracy.
- **Verified locally.** All 14 tables in the local SQLite database were empty, including users, committees, events and registrations. The MongoDB startup check logged a DNS error. The success model loaded with a scikit-learn version warning (trained with 1.7.2, loaded with 1.4.1.post1).
- **Source review** covers the remaining behavior below. No privileged accounts were created, no external form was submitted and no real approvals, financial actions or uploads were performed. Browser interactions, Word output, protected routes and the separate Flask application were not tested end to end.
- **Status terms** — *API* means server code exists. *Browser only* means the result is in memory or local storage. *Demo* identifies fixtures, simulated success or display-only controls. *Partial* identifies a missing connection, failed dependency or conflicting implementation.

## 1. Applications and storage

| Component | Current behavior | Limit |
|---|---|---|
| [FastAPI entry point](../backend/main.py) | Uvicorn serves the committee and student routers, public tools, then static HTML at the root. | Page files are publicly retrievable. JavaScript role checks do not protect server data. |
| [SQL storage](../backend/database.py) and [models](../backend/models.py) | SQLModel creates missing tables. Default database is `sqlite:///./eventify.db`, overridable with `EVENTIFY_DB_URL`. | Relative path depends on the launch folder. [migrate.py](../backend/migrate.py) calls table creation only. It does not upgrade existing columns or populate accounts. |
| Student storage | Startup connects to a fixed MongoDB service and selects `eventify_db.students`. A failed ping leaves the collection unavailable. | Signup and student login are blocked in this run. Other pages still load. |
| Browser storage | Events, documents, tickets, calendars, local notifications and repository data use separate keys. Storage listeners, timers and manual refresh update views. | Same browser profile, protocol, hostname and port required. Even localhost and 127.0.0.1 have different storage. Clearing site data can erase the only copy. Switching accounts can reveal prior users’ data. |
| Files | Server proposal attachments, event reports, student evidence and generated Word files use local disk. Dashboard repositories also contain browser records. | A browser file card does not establish a server file exists. Local files need backups and retention controls. |
| Flask application (legacy V3 file not included in the V4 source tree) | Separate templates, session login and Python utilities. See section 7. | Starting FastAPI does not start Flask or share its session. |

**Local runtime difference.** Python 3.10 uses a project virtual environment with system packages enabled. SQLModel 0.0.24 was installed there because the pinned 0.0.8 failed with the installed SQLAlchemy. The running setup differs from [requirements.txt](../requirements.txt). The Word generator imports `docx` but the manifest omits `python-docx`. A clean install has not been verified.

## 2. Entry, accounts and permissions

- Landing page (legacy V3 file not included in the V4 source tree) — Static product overview, calendar promotion, login and signup links. HackOver 3.0, Neon Night and Startup 101 are promotional cards. Their calls to action lead to login. They do not query approved events.
- Signup (legacy V3 file not included in the V4 source tree) and student auth helper (legacy V3 file not included in the V4 source tree) — The student form collects name, email and password confirmation. It posts to `/api/auth/register`. The server checks duplicate email, hashes the password, inserts a MongoDB student and returns a token. College is optional on the server and absent from this form.
- Login (legacy V3 file not included in the V4 source tree) — Student credentials go to `/api/auth/token`. Staff credentials go to `/api/auth/sql/token`. The role determines the destination among student, member, convenor, institute admin and main admin. There is no dedicated zonal dashboard. SQL registration at `/api/auth/sql/register` creates a student, not a staff account.
- [Authentication](../backend/auth.py) — Salted PBKDF2-SHA256 hashes use 120,000 iterations. HS256 tokens default to eight hours. [Session checks](../backend/deps.py) cast the token subject to an integer SQL user ID. MongoDB sends a string ObjectId. Even with MongoDB restored, this conversion can fail. Several student handlers then treat the returned SQL user as a dictionary. `/api/auth/me` returns the SQL user directly and needs an explicit public response schema to exclude the password hash.
- **Demo accounts.** [seed.py](../backend/seed.py) defines one convenor, two members, one institute admin, one main admin and CESA VIT. It contains fixed identities and passwords and can change roles of existing users. Startup does not run it. None of these accounts existed in the inspected database.
- **Role mismatch.** SQL defines `institute_admin` and `mainadmin`. Several [committee API](../backend/committee.py) checks expect `inst_admin` and `super_admin` instead. A dashboard user can therefore be denied final approval or report upload. Some checks accept `zonal_admin`.
- **Session mismatch.** Login writes `access_token`, `user_data`, `eventify_user` and `userRole`. Some code reads `eventify_token`. Logout handlers clear different subsets. A previous identity, role or ticket list can remain. There is no complete password reset, email verification or session revocation flow in the exposed routes.

## 3. Student experience

See student dashboard (legacy V3 file not included in the V4 source tree) and [student routes](../backend/student_routes.py). The five routes below use the prefix `/api/students`.

| Feature | How it works | Shortcoming |
|---|---|---|
| Dashboard and discovery | The later definition of `loadAvailableEvents` combines `approvedEvents` with approved entries in `eventify_calendar_events`, removing duplicate IDs. Calendar updates listen for local changes. | An earlier reader uses `committeeEvents` and is overridden. The featured Code Clash 2026 panel is fixed. No shared event catalogue is fetched. |
| Individual and team registration | The modal accepts up to four members. Submission stores `pendingRegistration`, opens one hardcoded Google Form for every event and immediately registers the parsed ID locally. | Team details are not submitted through this handler to the server. Closing the form does not cancel the ticket. No capacity reservation or external submission check. |
| Server registration | `POST /register-event/{event_id}` attempts a MongoDB update, checks SQL for duplicate email/event pairs and stores team details. | Unused by the modal. Identity conversion is incompatible. The two writes have no shared transaction and the Mongo update occurs first. |
| My Tickets | The browser matches `studentRegistrations` against visible events and labels matches confirmed. `GET /my-tickets` separately queries SQL by email. | The key is shared across users on the same origin. The page does not load the SQL ticket list. No check-in validation. |
| Profile, Hall of Fame and Stash | `PUT /profile` attempts to update name, college and avatar in MongoDB. `GET /hall-of-fame` reads participation and sums prize money. | The dashboard does not call these routes. No participation entry or payout workflow was found. Displayed prize data is not a verified balance. |
| Complaint box | Sends committee ID, subject, body and optional proof to `POST /submit-complaint` using a bearer token. The handler writes proof to disk and attempts a SQL complaint. | Fixed committee options, broken identity handling and no saved proof reference on the complaint. A file may remain even if the insert fails. No student-facing tracking or resolution flow. |

## 4. Committee and administrator dashboards

### Members and convenors

Member page (legacy V3 file not included in the V4 source tree) · Convenor page (legacy V3 file not included in the V4 source tree) · Committee data (legacy V3 file not included in the V4 source tree)

| Feature | Implemented behavior | Hardcoded or missing parts |
|---|---|---|
| Identity and team | Both pages read local user data, render profile details, team cards, counts and activity. | Email substrings select Cultural, Sports or Academic, otherwise Technical. The member page fixes convenor status to false. File folders can default separately to Technical Committee. No SQL membership lookup. |
| Committee directory | JavaScript defines Technical, Cultural, Sports and Academic data, with member, event and budget helpers. | Names, contacts, rosters, roles, events and financial figures are bundled fixtures. Helper mutations do not maintain a central directory. |
| Document archive | Members create, edit, save drafts, submit for review and filter by type or status. Convenors have review, approve, reject and request-change controls. The pages use `eventify_docs_<committee>` and `eventify_all_documents`. | Member startup creates samples when no saved list exists. Convenor initialization calls `createSampleData` directly. Annual Tech Fest Proposal, its ₹75,000 budget, approval text, date and attachment metadata are generated examples. These screens do not call the SQL proposal workflow. |
| Event preparation | Convenors enter event details, venue, dates, budget, program outcomes and supporting documents. The UI includes attachment selection, drag and drop, previews and removal. | Browser validation and file previews do not establish durable uploads. A selected browser file cannot be recovered from its name alone. |
| Event review and resubmission | Submit pushes a local event to `pendingEvents`. The convenor can see their events, revise rejected entries, resubmit and update lifecycle state. | Filtering relies on local identity and copied records. No server event creation, authoritative transition checks or cross-device updates. |
| Calendar | Month, week and day views, previous/next, today, event details, upcoming lists, committee colors, counters and refresh use institute and committee calendar arrays. | Local timers and storage events simulate shared updates. Fixed colors and icons classify events. There is no room lock or live institutional calendar integration. |
| Files | Approved, committee and personal folders offer browsing, upload, preview, download, delete and refresh controls. | Both pages supply demo approved documents when records are missing. Personal folders and uploads use browser storage. Metadata, locally available content and real server files are different things. No central permissions or version history. |
| Feedback builder | Convenors start with standard questions, edit types, add, reorder, remove and preview questions. Send appends to `eventify_feedback_forms`. | The status is set to sent locally. No recipient delivery, student response collection or automatic transfer into the CSV analyzer was found. |
| Report generation | The later `generateReport` function sets a flag and shows an alert. A separate modal accepts a report title and file. | No generated report document comes from the alert. Upload uses a fixed localhost URL and the wrong token key, falling back to a literal demo token. Its catch block can mark the local event done without a saved file. |

### Institute administrator

Institute dashboard (legacy V3 file not included in the V4 source tree) combines live browser counts and fabricated analytics. **The missing-login and wrong-role redirects are commented out for local testing.** An admin-looking page is not evidence of an authenticated session.

- **Review queue and event management — browser only.** Pending, approved and rejected cards, rejection reasons, filters, event details and lifecycle counts use local arrays. Approval can add a calendar entry. Rejection and approval publish `lastEventSync`, `syncEventId` and `syncStatus`. Separate document controls update committee copies and local notification lists. Duplicate definitions such as `approveEvent` make earlier implementations unreliable.
- **Calendar — browser only.** Month, week and list views, date navigation, day details and scheduling use `eventify_calendar_events` and `committee_calendar_events`. Skipping calendar entry and approving a document are distinct actions. Calendar export displays a coming-soon message.
- **Analytics — demo.** Sample proposals and activity, event-type charts, committee comparisons, budgets, utilization and performance rankings come from literal records and chart arrays. For example, CESA is given 25 members, 12 events, ₹40,000 and 85% utilization. Some summary counters recalculate from the browser, so charts and counters can disagree.
- **Allocation and reports — demo.** The allocation dialog accepts a committee, amount and purpose. Its success message is not backed by a ledger. Section report generation shows a notification with no background job or downloadable result.
- **Repository — demo.** A sample folder tree groups committees, subcommittees and categories. The initializer advertises 25 files including HackLikePro. Browse, filter, view details and print work on the displayed list. Download is simulated, list export is a placeholder and refresh rebuilds demo data in `eventify_repository`. Refresh can replace local changes.

### Main administrator

Root administration (legacy V3 file not included in the V4 source tree) implements section switching. **The administrative content is a mock-up.** Overview totals such as 52, 9.2k, ₹1.24L and 5.4k, institute records, quick actions, revenue, invoices, fee percentages, server health, resource usage, incidents, audit activity, platform settings and feature flags are static. No management, billing, monitoring, audit-query or configuration API is called. The SQL AuditLog model alone does not populate this screen.

## 5. Planning and analysis tools

### Legacy V3 prediction and feedback tools

The legacy V3 routes and utilities described in this historical audit have been retired from the deployable V4 source tree. Their source files and pickle artifacts are preserved in a private local archive; they are not imported by the active V4 application. The workbook was also archived privately because its provenance and privacy status could not be established. See [FEATURES.md](FEATURES.md) for the active V4 prediction and feedback mechanisms.

### Browser calculators and mock availability

| Tool | Exact basis of the result | What it cannot establish |
|---|---|---|
| Budget analyzer (legacy V3 file not included in the V4 source tree) | Estimate = per-person rate × participants × hours ÷ 3 + ₹5,000, rounded to ₹100. Workshop 150, Seminar 100, Conference 200, Competition 250, Hackathon 300, Cultural 180, fallback 150. Fixed costs are venue 2,000, equipment 1,500, publicity 1,000 and miscellaneous 500. Compares allocation, balance and usage to produce advice. | No vendor quotes, committee balance, actual expenses or saved allocation. |
| Performance analyzer (legacy V3 file not included in the V4 source tree) | Attendance contributes up to 30 points, budget utilization up to 25 with a target of 90%, feedback up to 30 and social reach up to 15 at 1,000. Rounded score capped at 100. Excellent starts at 80 and Good at 60. | User-entered values and fixed advice. No attendance feed, expenditure verification, social integration or historical benchmarking. |
| Workforce predictor (legacy V3 file not included in the V4 source tree) | A delayed mock computes 8 × venue factor + 1.5 × complexity + min(participants ÷ 50, 2), rounds and limits to 5–40. Factors are 1 for L05/default, 1.2 for M101/M312, 2.2 for both grounds and 1.8 for Community Area. Registration/logistics/creative/technical/documentation use 25/30/15/15/15%, rounded up independently. | Suggested people are randomly shuffled from fixed names. Task totals can exceed the recommendation. No availability, skill matching or assignment notification. |
| Venue checker (legacy V3 file not included in the V4 source tree) | Fixed capacities are L05 50, M101 40, M312 80, M315 100, Auditorium 300 and Ground 1 500. Blocks Sundays, noon starts, hackathons below 80 capacity, cultural events in labs and M315 on Monday mornings. An 800 ms delay precedes the result. | No calendar lookup, full interval overlap check or reservation. Book Now has no booking handler. |

### Word proposal generator — server implementation

Form (legacy V3 file not included in the V4 source tree) posts to `/proposal-generator` through a download frame. [Generator](../backend/proposal_generator.py) fills the tracked [Word template](../Proposal%20Format.docx), formats labels and table cells, sums budget items and writes `generated/Proposal_<event_name>.docx`. The form field names matched the API schema. The template layout, budget categories, folder and naming convention are fixed. Repeated names can collide. Downloading a document neither submits a proposal for approval nor creates a SQL event. No login dependency is declared on this route.

## 6. Server workflows that differ from the screens

These routes are defined in [committee.py](../backend/committee.py). They use the SQL authentication dependency. The browser review queues are **not** a view of these tables.

| API group | Server behavior | Integration gap |
|---|---|---|
| `POST /api/committees/{committee_id}/proposals`, `PUT /api/proposals/{proposal_id}` | Creates a draft for an existing committee, accepts proposal metadata and PDF/DOC/DOCX files. Editing blocks recommended, approved and rejected stages. | Submitted records can still be edited. Ownership and committee membership are not consistently enforced. |
| Under `/api/proposals/{proposal_id}` — POST submit, recommend, final-approve, reject and GET download | Draft submission checks the stage. Convenor recommendation and admin decisions update stages and notes. ProposalAudit records actions. Download serves the attached file. | Later decisions do not consistently verify prior stages. Role names differ from the seed. No proposal list route feeds the dashboards. Approval does not publish an Event row. |
| GET and POST `/api/committees/{committee_id}/complaints` | Creates a complaint with an optional member visibility flag. A convenor or designated owner can see all, others see member-visible entries. | The general convenor check is broader than a per-committee check. The student proof flow is separate. No assignment, reply or close endpoint. |
| `POST /api/ai/predict-success` and `/api/ai/analyze-feedback` | Form-based prediction and CSV processing with SQL result records. | Frontend tools call the separate public endpoints in section 5. Public results do not appear in these histories. |
| `POST /api/ai/check-venue` | Parses a date, checks only whether the name is M315, M302, M414, L05, AUDITORIUM, GROUND, M101 or M312 and suggests up to three alternatives. Saves a check. | Different rules and names from the page. No occupancy lookup. |
| `POST /api/ai/predict-workforce` | Uses integer 6 × venue multiplier + 1.5 × complexity, bounded to 5–30, with a task breakdown and SQL record. | Different base, limits and venue map from the browser mock. No staff scheduling. |
| GET `/api/ai/prediction-history`, `feedback-history`, `venue-check-history` | Reads stored analyses and decodes structured results. | **All four AI write paths and all three histories use committee ID 1.** Results can be mixed across committees. There is no equivalent workforce history route. |
| POST `/api/events/{event_id}/upload-report` and GET `/api/events/{event_id}/download-report` | Requires an existing SQL event. Upload accepts PDF/DOC/DOCX, records report metadata and changes event status to Completed Successfully. Download serves the stored file. | Browser event IDs have no guaranteed SQL counterpart. Download checks authentication without a matching event membership check. A local completion badge cannot prove upload. |

## 7. Separate Flask application

The legacy V3 `app.py` (not included in this V4 snapshot) used Jinja templates from the original development repository and cookie sessions. Its login compared fixed administrator and committee credentials. The obsolete template directory contained hardcoded demo passwords and is excluded from this deployable snapshot. Dashboard guards, logout and clear-session routes were separate from V4 session handling. This implementation was reviewed from source only.

| Feature | Implementation | Current limitation |
|---|---|---|
| Admin and committee dashboards | Login redirects by user type. The committee dashboard links to tools. | Admin dashboard and manage-committees templates are empty. No implemented committee management route was found. |
| Text and CSV feedback | Historical V3 implementation archived privately outside the deployable source tree. | Not an active V4 implementation; see [FEATURES.md](FEATURES.md). |
| Success | Historical V3 utility archived privately outside the deployable source tree. | Not an active V4 implementation; see [FEATURES.md](FEATURES.md). |
| Workforce | Python uses base 5, 15 or 30 by scale, default 10, plus one worker per full 100 attendees. Integer fractions split tasks. | The template also runs a JavaScript mock with shuffled members. Neither path schedules people. |
| Reports | Interpolates event name, date, attendance and budget into a summary. | Always describes success, uses 85% success, Excellent team performance, dollar-formatted budget and fixed recommendations. Empty report template. |
| Team and documents | Routes resolve committee context and render templates. | Both templates are empty. No document management is provided by these routes. |

**Confirmed zero-byte files.** Under `templates/admin/` these are `dashboard.html` and `manage_committees.html`. Under `templates/committee/` they are `committee_docs.html`, `report_generator.html`, `success_predictor.html` and `team_info.html`. The files `config.py` and `static/js/script.js` are also empty. Legacy `utils/data_processor.py` and the V3 prediction artifact were archived outside the deployable source tree. Their former presence did not demonstrate live prediction history.

## 8. Hardcoded configuration and release risks

The feature tables above identify sample values and formulas at their point of use. These additional settings affect the whole installation. Secret values are intentionally omitted.

| Location | Fixed or development setting | Action before real use |
|---|---|---|
| [backend/main.py](../backend/main.py) | Embedded MongoDB connection URI, fixed database and collection, 5-second server selection timeout, wildcard CORS origins, methods and headers. | Rotate embedded credentials, use deployment secrets, restrict origins and include dependency readiness checks. |
| [auth.py](../backend/auth.py), [deps.py](../backend/deps.py), [seed.py](../backend/seed.py) | Development signing secret fallback, fixed token algorithm and default lifetime, known seed credentials. | Require a unique signing secret and provision staff securely. Remove fixed passwords from source and history where applicable. |
| app.py (legacy V3 file not included in the V4 source tree) | Fixed Flask secret and login credentials, debug mode and a debug route returning session, committee and admin credential data. | Keep this service private. Remove credential output and debug mode, rotate secrets and retire or isolate the legacy login. |
| Frontend pages | Fixed external Google Form, localhost report URL, sample identities, demo token, static rosters, fixed complaint IDs 1 Cultural and 2 Tech, fixed chart data, third-party scripts, fonts and styles. | Configure integrations per deployment and resolve IDs from a shared directory. The seeded CESA VIT committee is not guaranteed to match the complaint options. Test offline or restricted-network behavior. |
| File and analysis handlers | Local relative paths, fixed filenames, client-provided upload names, extension-based checks and whole-file reads. | Use generated file IDs, size and content validation, access checks and retention rules. Avoid logging raw student feedback. |
| Retired V3 model and workbook artifacts | Preserved in a private local archive after dependency and privacy review. | Not required by the active V4 application; see [FEATURES.md](FEATURES.md). |

## 9. Recommended work and acceptance checks

1. **Restore trustworthy identity.** Resolve MongoDB configuration, unify account IDs, roles and token storage, remove test bypasses and restrict data by committee. Verify each role can reach its own records and cannot read another committee’s files.
2. **Make event state shared.** Connect drafts, decisions, calendar entries and published events to one persisted event ID. Verify an approval in one browser appears in a separate profile after reload, and a rejected event remains unpublished.
3. **Remove misleading confirmations.** Issue tickets only after registration is confirmed. Require a saved report before completion. Test cancelled forms, duplicates, failed uploads and re-downloads. Keep examples behind an explicit demo setting.
4. **Connect remaining tools.** Add reservation conflict checks, persisted budgets, response collection, complaint tracking and real analytics. Replace fixed committee ID 1. Confirm that an empty database shows empty charts and lists.
5. **Make results reproducible.** Test a clean install, distinguish model output from fallback scores, reconcile duplicate formulas and decide whether to maintain Flask. Add automated tests for permissions, state transitions, model failures and file generation.

**Practical demonstration boundary.** Use synthetic data and one browser profile for local workflows. Treat tickets, approvals, room availability, money, performance rankings and report completion as provisional until independently verified against the relevant backend.
