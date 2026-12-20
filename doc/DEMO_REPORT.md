# Eventify++ V4 Demonstration and Validation Report

**Review build:** `upgrade/v4` · **Database schema:** 9 · **Demonstration date basis:** Asia/Kolkata (IST)

**Data classification:** Synthetic demonstration records; no real student or institutional records are represented.

## Introduction

Eventify++ is an Integrated Institutional Event Governance and Intelligence System. It supports event proposals, committee review, institutional approval, timed venue reservations, student participation and post-event evidence review through four role-specific portals.

This demonstration was prepared for manual review of the integrated V4 workflow. Its objectives were to show the four portals against persistent, relational data; exercise a real unresolved venue conflict; and inspect a completed event’s attendance, finance, feedback, certificates and integrity evidence. Scope includes the application and its local SQLite demonstration database. It is not a production deployment, load test or external security certification.

## Demonstration environment

The application is a FastAPI/SQLModel Python service with a browser interface served by the application, vanilla JavaScript, and file-backed SQLite. Staff event schedules are stored as epoch timestamps interpreted and displayed in IST. The verified runtime is Python 3.13; the current application database schema is version 9.

The local demonstration service uses `EVENTIFY_DB_URL` to select `.local-backup/v4/eventify-demo-v4.db`. It is separate from the original root `eventify-v2.db`, which remains at schema 6, and from isolated test or migration databases. The application’s default database is `eventify-v4.db`; it does not silently select the legacy V2 file. Demonstration records persist across server restarts. Credentials are intentionally omitted from this report and stored outside tracked files.

## Demonstration setup

### Accounts and committees

Fourteen independent synthetic accounts were provisioned: one institute administrator, four committee members, four committee convenors and five students. The demonstration uses the following committees and current-year appointments:

| Committee | Focus | Member | Convenor |
|---|---|---|---|
| CESA — Computer Engineering Students’ Association | Technical Society | Aarav Mehta, student coordinator, Computer Engineering | Dr. Kavita Deshmukh, faculty convenor, Computer Engineering |
| GDG — Google Developer Groups | Developer Community | Mira Nair, student organizer, Information Technology | Prof. Neel Shah, faculty convenor, Information Technology |
| CSI — Computer Society of India | Professional Society | Rohan Iyer, student chapter secretary, Computer Science | Dr. Farah Khan, faculty advisor, Computer Science |
| Student Council | Student Governance | Ananya Rao, cultural secretary, Electronics and Communication | Prof. Devika Menon, faculty advisor, Student Affairs |

The application stores memberships and faculty appointments as committee-term records for the current academic year. A separate administrator account is retained. Five fictional student profiles have different interests and notification preferences.

### Venues

| Venue | Capacity | Registered facilities | Location and access |
|---|---:|---|---|
| Main Auditorium | 300 | Projector, stage, sound system, microphone, seating | Central Block, ground floor; accessible |
| Seminar Hall A | 120 | Projector, microphone, air conditioning, Wi-Fi | Academic Block, Level 2; accessible |
| Computer Lab 1 | 60 | Computers, Wi-Fi, projector | Technology Block, Lab Wing; accessible |
| Computer Lab 2 | 40 | Computers, Wi-Fi | Technology Block, Lab Wing; accessible |
| College Multipurpose Hall | 200 | Stage, seating, sound system | Student Activities Centre; accessible |

Allowed event categories are configured per venue and are checked together with capacity, required facilities, access needs, active state, reservations and maintenance blocks.

### Events

| Event | Committee | Date and IST time | Venue | Setup / cleanup | Capacity / expected | Registration | Proposed budget | Current status |
|---|---|---|---|---|---:|---|---:|---|
| CodeSprint Hackathon | CESA | 20 Jan 2027, 10:00–16:00 | Computer Lab 1 | 09:30 / 16:30 | 50 / 45 | Team, max 4 | ₹15,000 | Published; reservation confirmed |
| Build with Google AI | GDG | 20 Jan 2027, 12:00–15:00 | Computer Lab 1 | 11:30 / 15:30 | 35 / 30 | Individual | ₹8,000 | Recommended by convenor; admin approval blocked by conflict |
| Cybersecurity Workshop | CSI | 21 Jan 2027, 10:00–13:00 | Seminar Hall A | 09:30 / 13:30 | 100 / 80 | Individual | ₹6,000 | Published |
| Cultural Fest | Student Council | 22 Jan 2027, 14:00–18:00 | Main Auditorium | 13:00 / 18:30 | 250 / 200 | Open | ₹30,000 | Published |
| Web Development Bootcamp | GDG | 15 Nov 2026, 10:00–13:00 | Computer Lab 2 | 09:30 / 13:30 | 35 / 30 | Individual | ₹5,000 | Completed |

Each event has generated proposal documents and proposal revision history. The first four use upcoming dates relative to the demonstration’s setup date; Web Development Bootcamp uses a controlled historical demonstration workflow. Amounts are proposed budgets; approved budget and expense records remain separately represented in the database.

| Event | Latest stored readiness snapshot | Interpretation |
|---|---:|---|
| CodeSprint Hackathon | 93.75 / 100 — Ready | Advisory result; publication still follows the venue and admin approval gates |
| Build with Google AI | 91.67 / 100 — Ready | Older snapshot; current confirmed-booking conflict must be resolved independently |
| Cybersecurity Workshop | 100 / 100 — Ready | Stored rule assessment |
| Cultural Fest | 100 / 100 — Ready | Stored rule assessment |
| Web Development Bootcamp | 100 / 100 — Ready | Stored rule assessment; separate post-event integrity audit is also present |

### Registrations, teams and completed-event records

The five student accounts registered for CodeSprint. Team ByteForce has Ishita Kulkarni as captain with Kabir Joshi and Sana Thomas as members; Team LogicLabs has Vihaan Patel as captain and Meera Krishnan as member. All five team invitations have accepted status. The student registration rows and tickets are persisted; QR ticket codes are private and are not reproduced here.

Cybersecurity Workshop has three student registrations (Students 1, 3 and 5). Cultural Fest has two (Students 2 and 4). Web Development Bootcamp has five historical registrations, five verified check-ins, five feedback responses and five certificate awards. Build with Google AI has no student registrations while unresolved. Its competing proposal is not publicly published.

The completed bootcamp also has a ₹1,200 approved expense linked to an approved synthetic receipt, a generated event report snapshot and an integrity assessment independently reviewed by the institute administrator. These are synthetic records. The event’s historical completion was created with controlled fixture time in the isolated demonstration workflow; the machine clock and production validation rules were not changed.

## Demonstrated functionality

### Committee Member portal

Members can prepare and revise their committee’s proposals, select timed venues and facility requirements, inspect availability recommendations, preview readiness checks, generate Word proposal revisions, and access committee-scoped event records. The CESA view includes CodeSprint’s published proposal, registration and accepted teams. Members also have attendance and check-in functions, budget and expense flows, documents, feedback and certificate operations, reports, notifications and the four planning tools.

### Committee Convenor portal

Convenors review proposals, readiness findings, revision history and budgets; request changes or recommend proposals to the administrator; and coordinate event execution. The GDG convenor view contains the recommended Build with Google AI request and the schedule that conflicts with CESA’s confirmed reservation. Convenors can see conflict warnings, own committee performance information, and completed-event reporting where applicable.

### Institute Admin portal

The administrator can inspect all four committees and their appointments; manage venues and maintenance blocks; review forwarded proposals, venue conflicts and structured schedule suggestions; approve budgets and publish events; review receipts and expenses; and access institute-scoped analytics, documents and integrity assessments. The venue calendar and conflict comparison show the confirmed CESA booking alongside the competing GDG request.

### Student portal

Students can discover published events, view calendars, register or join waitlists when applicable, accept team invitations, access eligible QR tickets, view notifications and participation, submit feedback and access eligible certificates. The demo accounts show the persisted CodeSprint, Cybersecurity Workshop, Cultural Fest and Bootcamp participation described above.

## Venue conflict demonstration

CodeSprint Hackathon requests Computer Lab 1 on **20 January 2027, 10:00–16:00**, with occupancy **09:30–16:30** after its 30-minute setup and cleanup buffers. It is published and has a confirmed reservation. Build with Google AI requests the same room on the same date from **12:00–15:00**, with occupancy **11:30–15:30**. Its request was forwarded by the GDG convenor and remains in `recommended` status.

The occupied intervals overlap: `[09:30, 16:30)` intersects `[11:30, 15:30)`. Allocation checks the requested event interval and its setup/cleanup interval against active reservations, venue blocks and competing proposals, as well as venue capacity, category, accessibility and facilities. The administrator’s attempted approval returned HTTP 409 because the proposed reservation overlaps the confirmed interval. The approval workflow revalidates availability; a readiness score cannot waive this mandatory gate. Database triggers and transaction locking prevent a second overlapping confirmed reservation even when approvals race.

The administrator’s alternatives were inspected through the live allocator. Computer Lab 2 was **not** eligible because the GDG requirement includes a projector and Computer Lab 2 has no registered projector. A feasible Lab 1 slot begins at **17:00** and runs to **20:00**, with setup at **16:30** and cleanup ending **20:30**. Its occupancy begins exactly when the existing reservation ends, so the half-open intervals do not overlap. The allocator also offers ranked alternatives based on fit and spare capacity.

The conflict was intentionally left unresolved in the persistent demonstration database for manual testing. Separately, a private isolated copy was used to verify the normal resolution sequence: administrator suggestion, convenor review, authorized revision, readiness/availability recalculation, re-forwarding and atomic approval/publication at the alternative Lab 1 time. That rehearsal did not alter the persistent demonstration database.

## Completed-event demonstration

Web Development Bootcamp demonstrates a completed event with five checked-in registrations and matching entry scans against expected attendance of 30, five eligible feedback responses, ₹1,200 approved financial evidence, generated report data and five certificate awards. Its stored integrity result is 100/100, “No discrepancies detected,” and was reviewed by a distinct institute administrator. The assessment reconciles attendance, approved budget and expenses, receipt linkage and digest, proposal/outcome documentation, completion history, feedback eligibility and audit traceability.

The stored report is a database-backed JSON report snapshot with reconciliation and evidence references. The workflow does not produce a standalone downloadable PDF report. The fixture data is synthetic and the historic event progression used controlled time only in an isolated workflow.

## Testing and validation

The current source was revalidated on Python 3.13 against a disposable SQLite file. Results recorded for this review:

| Check | Result |
|---|---|
| Backend regression suite | **44 tests passed** (latest run against isolated database) |
| Browser workflows | **2 passed**: four-role workflow and institute administration workflow |
| Clean installation | Fresh Python 3.13 environment installed locked dependencies, migrated a new isolated file to schema 9 and returned `{"ready":true}` from `/ready` |
| Historical resolution rehearsal | Passed on isolated copy; persisted demo conflict unchanged |
| Full two-event lifecycle rehearsal | Passed on isolated copy: registrations/tickets, check-in, feedback, receipt and expense review, completion, certificates, reports and independent integrity review |
| Role isolation | Covered by regression cases for role authorization, committee/institute scope, appointments and protected downloads |
| Migration | Schema 6 to 9 exercised on isolated fixtures; idempotent migration and historical data preservation checked in the migration tests |
| Concurrent booking and capacity | Race and overlap checks included in backend regression suite; venue triggers reject overlapping active reservations/blocks |
| Team consent | Acceptance and membership exercised by browser and API workflow tests; the five demo team members have accepted status |
| SQLite demo integrity | `PRAGMA integrity_check` returned `ok`; `PRAGMA foreign_key_check` returned no rows |
| Dependency audit | Python 3.13 lock audit reported no known advisories in the inspected dependency set |

The latest backend count is 44, superseding the older 43-test phase checkpoint recorded in `doc/testing.md`. The current browser rerun passed with “Browser workflow passed” and “Institute browser workflow passed.” The local run emits a Starlette deprecation warning about the HTTPX test-client adapter; it is not a test failure. These results are not a penetration test, load test, accessibility certification or reverse-proxy deployment assessment.

## Screenshots

All images below were captured from the running application with synthetic demonstration records. Screenshots omit passwords, tokens and private URLs.

| View | Screenshot |
|---|---|
| Institute administrator overview | ![Institute admin overview with database-backed summary cards](images/demo/admin-overview.png) |
| Committee directory | ![Four committees and appointments in the admin portal](images/demo/committee-directory.png) |
| Venue calendar | ![Timed venue calendar showing the booking and competing request](images/demo/venue-day-calendar.png) |
| Conflict comparison | ![Confirmed CESA reservation and pending GDG request](images/demo/venue-conflict-comparison.png) |
| Proposal and readiness | ![CodeSprint proposal and readiness findings](images/demo/codesprint-proposal-readiness.png) |
| Student registration and team | ![Student portal registration and team list](images/demo/student-registration-team.png) |
| Completed event integrity | ![Bootcamp integrity evidence and independent review](images/demo/bootcamp-integrity-report.png) |
| Institutional analytics | ![Institute analytics derived from event records](images/demo/institutional-analytics.png) |

## Results and limitations

The demonstration successfully shows the four role portals over persistent, linked records; venue and time allocation; a real unresolved request conflict; generated proposal revisions; team consent and student participation; and a completed event with verified evidence and independent review. Analytics in the interface are derived from event, registration, check-in, budget, expense and feedback records. Empty or insufficient historical samples are not replaced with fabricated values.

The local dataset is deliberately small and synthetic. The success predictor requires at least ten eligible completed historical events, with minimum positive and negative examples, before it trains; this demo history is insufficient for a meaningful trained prediction. Feedback topic summaries use transparent keyword rules. Venue utilization percentages require operating-hour configuration. Email delivery is not integrated; invitations and notifications are handled in-app. Browser tests cover representative desktop/mobile widths, not full accessibility conformance. Operational hardening behind a production reverse proxy and performance at institutional scale were not independently verified.

## Conclusion

The demonstration provides a practical, auditable view of Eventify++ V4 from proposal through institutional decision and post-event review. In particular, it shows that explainable readiness findings support decision-making while hard venue rules remain enforceable, and that event analytics and integrity findings are derived from stored evidence. The intentionally unresolved conflict remains available in the persistent demo for hands-on review.

## Hosted demonstration verification

The live Render deployment was subsequently checked without modifying hosted data or restarting the service. `/health` and `/ready` returned HTTP 200; the public home, login page, OpenAPI document and sampled static assets loaded. Sampled protected dashboard, analytics, readiness, integrity and document routes rejected anonymous requests with HTTP 401 and used `Cache-Control: no-store`. Public home and login screenshots are recorded in [the live deployment audit](LIVE_DEPLOYMENT_AUDIT.md).

The owner had already manually verified hosted authentication and the main event lifecycle through certificate release; those results are identified as owner-reported manual checks in the audit. Authenticated automated portal checks and current hosted database record reconciliation were blocked during the audit because the private hosted credential file was unavailable. The isolated suite completed with 44 SQLite regression tests passing, one PostgreSQL-only test skipped in that run, both browser workflows passing, and the PostgreSQL integration suite passing against a disposable database. These isolated checks do not replace authenticated live verification. See [LIVE_DEPLOYMENT_AUDIT.md](LIVE_DEPLOYMENT_AUDIT.md) for the evidence, limitations and release-readiness assessment.
