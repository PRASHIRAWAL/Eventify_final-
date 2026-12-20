# Eventify++ V4 Feature Reference

## Project overview

Eventify++ is an **Integrated Institutional Event Governance and Intelligence System**. It connects student committees, committee convenors, an institute administrator and students through one role-scoped event lifecycle. The application is built with FastAPI, SQLModel/SQLAlchemy, SQLite and a vanilla JavaScript browser interface. Event times are represented as epoch timestamps and presented in IST. The current schema is version 9.

This reference documents behavior present in the V4 source and database model. A proposal score is advisory; it does not grant approval. A dashboard is not a separate data source: its counts and details are calculated from persisted events, registrations, attendance, financial records, feedback and reviews.

## Role-based functionality

### Committee Member

- **Overview and navigation:** View the member’s committee-scoped summary, current events, proposal work and notifications. Navigation separates Overview, Events, Calendar, Documents, Team, Tools and Notifications.
- **Event creation and proposals:** Create and edit owned committee proposals with description, category, objectives, event date and exact start/end instants, setup and cleanup periods, venue, attendance and registration capacity, accessibility and facility requirements, registration mode and maximum team size, budget and Programme Outcome (PO) mappings.
- **Venue selection:** Query the shared allocator for eligible venues and time alternatives. Eligibility considers active state, institute scope, category, registered capacity, accessibility, required facilities, reservations, maintenance blocks and pending proposals.
- **Readiness:** Preview or request a stage-dependent Event Readiness Assessment Engine (ERAE) evaluation. Review category checks, mandatory blockers, advisory warnings, evidence and corrective actions. Stored snapshots have a version and source fingerprint; a changed proposal or source makes a prior result stale.
- **Documents:** Generate versioned Word proposals, attach supporting material, inspect proposal revision history and access files authorized for the member’s committee and event.
- **Participation and execution:** View registration and team rosters, initiate authorized check-in scans, review attendance and manage feedback forms, reports and certificate release where the event lifecycle permits.
- **Budget and expenses:** Submit event expense claims with linked receipt documents; track pending/approved/rejected decisions and remaining approved budget.
- **Reports and notifications:** Request event report snapshots and receive in-app notices about proposal changes, decisions, registrations and related activity.
- **Four planning tools:** Run Event Success Predictor, Event Feedback Analyzer, Venue Availability and Capacity Finder, and Workforce Predictor. See [Independent planning tools](#independent-planning-tools).

### Committee Convenor

- **Committee overview:** See the convenor’s own committee events, proposals, budget, performance and directory information.
- **Proposal review:** Inspect member submissions, exact schedule, venue issues, facilities, PO mapping, readiness findings and generated revision history. Request revisions, add authorized corrections during review, and recommend a proposal to the administrator. Changes produce a new proposal revision and notifications.
- **Priority review:** Mark and inspect urgent proposals through the priority review workflow; priority does not bypass required checks or administrative approval.
- **Event execution:** Move a published event into ongoing status, coordinate the event, and complete it through the authorized lifecycle route.
- **Attendance and check-in:** Use permitted scanner workflows to validate tickets, record check-ins and surface duplicate scans. Role and event scope are checked on the server.
- **Budget and performance:** Review planned/approved budget and committee analytics based on the committee’s stored events and evidence.
- **Feedback and certificates:** Publish a feedback form and initiate certificate release for eligible participants under the application’s check-in and feedback rules.
- **Continuity:** Prepare a committee handover using current-term records, selected reports and an optional reusable event template. An independent current convenor reviews it; published handovers are archived.

### Institute Admin

- **Institutional overview:** View database-derived institutional summaries and notifications.
- **Committee administration:** Create and edit committees; invite committee members, convenors and students; manage appointments and term history for academic years; inspect committee rosters and access scopes.
- **Event approvals:** Review forwarded proposals, proposal revisions, readiness and conflict context. Approve/publish, return with a reason or structured schedule suggestion, or reject with a reason. Reservation and budget approval are committed with publication in one transaction.
- **Venue management:** Maintain venue capacity, facilities, allowed categories, access needs, location and active state. Create and release time-bounded maintenance blocks. The calendar displays event time and buffered occupancy, confirmed bookings, competing requests and blocks.
- **Conflict resolution:** Compare proposals, inspect ranked venue or time alternatives, and send structured suggestions. A suggestion does not itself change the proposal or reserve a venue; the authorized committee user revises and forwards it before final approval.
- **Institutional documents and finance:** Access authorized institute/committee event documents, review receipts and expenses, and monitor proposed and approved budgets.
- **Analytics:** Filter institution-level event records by academic year, date, category, status, venue and committee where supported. Drill-down is permission checked. The analytics include event states, expected/registered/verified participation, budget and approved spend, feedback summaries, venue use when operating hours are configured, and approval timing when histories support it.
- **Integrity review:** Inspect immutable post-event integrity snapshots and independently review a current snapshot. If evidence changed after generation, the review is rejected as stale and a new assessment is required.

### Student

- **Event discovery and calendar:** Browse published or ongoing events available to the student, view event details and calendars, and inspect own participation.
- **Interest notifications:** Maintain event interests and notification preferences; matching event notices are based on stored profile settings and event categories. Notifications are in-app.
- **Registration and waitlists:** Register as an individual, open participant or via a team according to event mode. Capacity and event timing are checked; waitlist order and promotion are handled by the registration workflow. A student can cancel an eligible registration.
- **Teams and consent:** Create an event team where permitted, invite eligible students and wait for each invitee to explicitly accept. Team size, duplicate membership and registration constraints are validated.
- **Tickets:** Obtain a private QR ticket for an eligible registration. Ticket codes are not placed in public event data; staff scans record attendance and duplicate attempts.
- **Feedback, complaints and certificates:** Submit eligible feedback once, raise an event complaint, and retrieve released certificates for eligible attendance/feedback records.
- **Participation history:** View personal event registrations, team status, tickets and certificate history. Students cannot view internal readiness or integrity assessments.

## Integrated system mechanisms

### 1. Intelligent Venue Allocation Engine (IVAE)

**Purpose.** Find a venue and interval that satisfy an event’s operational requirements, and explain conflicts before approval.

**Inputs.** Institute-scoped active venues; event category; requested capacity; accessibility; required facility list; venue ID; exact event start and end; setup start and cleanup end; confirmed reservations; active maintenance blocks; and competing proposals.

**Method.** The allocator validates the buffered half-open interval `[setup_start, teardown_end)`, then filters venues that fail scope, active, category, capacity, accessibility, facility, reservation or maintenance checks. It computes pending-request conflicts separately from confirmed reservations. Candidate alternatives are ordered to favor the requested venue, then smaller spare capacity and shorter time shift, with stable ID tie-breaking. Time alternatives are searched in 30-minute shifts within the configured seven-day search window and the result is bounded to six suggestions.

**Outputs and integration.** Proposal forms and member tools receive eligible venues, issues, competing-request information and ranked slots. Convenors and administrators receive conflict context; administrators can issue a structured suggestion. On approval the service rechecks current availability and persists a reservation atomically with approval. Database triggers independently reject overlapping confirmed reservations or active maintenance blocks.

**Limits.** Pending proposals are visible as conflicts, but only confirmed reservations and active blocks occupy the database-enforced reservation table. The allocator’s search is bounded rather than an exhaustive future calendar optimizer. Historical date-only events retain their legacy whole-day interval and are not assigned invented clock times.

### 2. Event Readiness Assessment Engine (ERAE)

**Purpose.** Give explainable, stage-dependent evidence and corrective actions before event approval and during execution.

**Scoring categories.** The deterministic V1 assessment assigns weights: Documentation **25**, Venue and scheduling **25**, Budget **20**, Institution **15**, Operations **15** (100 total). Each category proportionally earns weight for its applicable checks. Coverage (known checks / all checks) is reported separately from the score. A failed mandatory check is a blocker irrespective of the numeric score. Without blockers, status is Ready at 85 or above, Needs improvement from 60 to below 85, and Not ready below 60.

**Checks.** Proposal completeness and valid PO mappings; current generated proposal revision; interval and venue availability; competing request warning; planned budget; active committee appointment and authorized status history; capacity and registration mode; and, at execution stage, a matching confirmed reservation and approved budget. Unknown evidence remains unknown rather than being silently marked as pass.

**Persistence and integration.** A preview returns a live assessment without storing a run. Explicit assessment requests store immutable model-run snapshots with stage, version, evidence and source fingerprint. Member and convenor screens show findings and actions; admin approval separately applies mandatory workflow checks. A prior snapshot is stale when its proposal or source records change.

**Limits.** ERAE is a transparent checklist and score, not a learned probability of success, a legal/compliance certification or an approval authority. A high score cannot waive a blocker, venue conflict or role permission.

### 3. Event Integrity and Accountability Engine (EIAE)

**Purpose.** Reconcile completed-event evidence and make gaps reviewable without making an automated misconduct finding.

**Inputs and rules.** The engine inspects checked-in registrations and nonduplicate entry scans; capacity and expected attendance; approved, pending and rejected expenses against the approved budget; receipt linkage, content digest, review status and reuse; current approved proposal/attachments and PO codes; venue reservation and event execution transitions; eligible feedback responses and response coverage; open complaints; and linked status/audit history.

**Scoring.** Attendance **25**, Finance **25**, Documentation **20**, Execution **10**, Feedback **10**, Traceability **10**. Checks report evidence, blockers, warnings, coverage, discrepancies and corrective actions. Findings describe records needing reconciliation; they do not label a user dishonest or infer intent.

**Snapshots and review.** An assessment stores a canonical JSON source fingerprint and result in an immutable model-run snapshot. Only an independent institute administrator can review it. A changed evidence fingerprint or event version makes an assessment stale. The review decision is separately recorded and the original assessment content remains immutable.

**Integration and limits.** The event report includes assessment and reconciliation data. A report is a stored JSON snapshot, not a generated PDF. The engine verifies record consistency and linkage; it cannot establish the real-world truth of a receipt or prove that a physical activity occurred.

### 4. Institutional Intelligence and Analytics

Institute and committee analytics aggregate persisted events, event-state histories, registrations, distinct verified check-ins, budgets, approved expenses, feedback and venue reservations. Available views include event counts/status, academic-year and time/category/committee groupings, expected and verified attendance, registration, approved budget and spend, feedback ratings and keyword themes, and approval turnaround where a usable state sequence exists. Venue booked hours and utilization are shown only when relevant operating-hours configuration is present. Filters and drill-down queries enforce institute and committee access.

The Event Success Predictor uses a trained 5-nearest-neighbour classifier only when at least ten eligible completed-event examples exist and both outcome classes have at least three examples. Eligible labels use attendance at least 80% of expected and mean feedback at least 4/5. Inputs are normalized event facts; the output is a class vote, with leave-one-out accuracy reported for the training set. The tool returns an insufficient-data result when the sample requirements are unmet. A vote is not a calibrated probability and historical performance is not a guarantee.

The Feedback Analyzer reads actual stored ratings/comments or an explicitly supplied CSV and uses keyword groups to summarize themes. It is rule-based text analysis, not a trained language model. No metric, example row or prediction should be inferred where underlying records are absent.

### 5. Institutional Knowledge and Continuity

The handover mechanism creates a current committee-term record with convenor-authored summary, risks and lessons; derived financial values; selected current event report IDs; and an optional template copied from a prior event’s actual proposal fields and PO mapping. A current, independent convenor can review and publish it. Published handovers are archived and cannot be edited through the normal workflow. Historical event records remain subject to existing institute and committee scope rules.

The application does not automatically invent lessons, reconstruct missing historical records, or guarantee cross-year comparisons when academic-year metadata is absent. Templates copy selected event details; they do not clone approvals, attendance, tickets or other lifecycle evidence.

## Independent planning tools

Exactly four planning and analysis tools are available:

| Tool | Implemented method | What the result means |
|---|---|---|
| Event Success Predictor | Trained 5-NN on eligible persisted completed-event outcomes when the sample threshold is met | Historical class vote and holdout summary; otherwise an explicit insufficient-data response |
| Event Feedback Analyzer | Rating summaries and keyword/theme rules over actual comments or supplied CSV | Descriptive themes, not sentiment-model probabilities or causal conclusions |
| Venue Availability and Capacity Finder | IVAE-backed rule checks and ranked available intervals | Feasibility findings and alternatives, not a booking until approval commits a reservation |
| Workforce Predictor | Rule-based estimate from event scale, complexity, venues and activity inputs | Aggregate planning counts by coordination/support category; it does not manage named staff, assignments, shifts or workforce records |

Rule-based feasibility and evidence assessments are not machine-learning predictions. The success classifier is trained only from the qualifying event history described above; this V4 build does not download a model or rely on fabricated training rows.

## Supporting software functionality

- **Authentication and authorization:** Invitation/activation, password-hashed accounts, bearer or session-cookie login, logout/revocation, role dependencies and server-side scope checks. Login and activation routes are rate limited. Invitation delivery is not an external email service; administrators must distribute the activation information through an approved channel.
- **Institute and committee isolation:** Queries are constrained by the acting user’s institute and, for committee members/convenors, current committee appointment. Protected event and document routes enforce the same access checks server-side.
- **Document generation and versions:** Proposal revisions generate Word documents and preserve revision records. Uploaded files are validated, content-addressed with a digest and served through authorized routes. Receipts require a separate review decision before related expenses can be approved.
- **Audit and notification records:** Operational actions append audit records; administrative actions use an institute-scoped log. Notifications are persisted and displayed in-app.
- **Financial workflow:** Proposal budget approval is tied to event publication; expenses link to evidence and are reviewed separately. Analytics distinguish planned/approved budgets and approved spending.
- **Database safety:** File-backed SQLite, foreign-key enforcement, migration via schema versions, interval indexes, foreign-key and integrity checks, transaction helpers, and database triggers against overlapping confirmed reservation/active block intervals. V4 requires file-backed SQLite; in-memory and network database URLs are not supported.
- **Responsive interface:** Browser workflows exercise representative 375px and 1280px widths. Layout support does not certify WCAG conformance.
- **Persistence:** Demonstration and local data remain in the selected SQLite file across application restarts. Test and migration activities should use isolated paths.

## Role-based permissions matrix

The matrix summarizes ordinary workflow permissions; every request remains subject to object scope, lifecycle state and server validation.

| Action | Student | Committee Member | Committee Convenor | Institute Admin |
|---|:---:|:---:|:---:|:---:|
| View public published event details/calendar | ✓ | ✓ | ✓ | ✓ |
| View private draft/committee event evidence | — | Own committee | Own committee | Authorized institute scope |
| Register, cancel own registration, accept own team invitation | ✓ | ✓ as student account only | ✓ as student account only | ✓ as student account only |
| Create/revise committee event proposal | — | Own committee | Own committee during permitted review states | — |
| Run proposal readiness preview/assessment | — | Own committee | Own committee | Authorized forwarded events |
| Forward proposal to institution | — | — | Own committee | — |
| Publish or reject an institution proposal | — | — | — | ✓ |
| Manage committee records, invitations, appointments | — | — | — | ✓ |
| Manage institute venues and maintenance blocks | — | — | — | ✓ |
| Run check-in scan | — | Authorized committee staff | Authorized committee staff | Authorized administrative workflows |
| Submit event expense / review evidence | — | Submit in own committee event | Submit/review committee workflow | Review and approve/reject |
| Submit feedback / raise own complaint | ✓ | ✓ as eligible participant | ✓ as eligible participant | ✓ as eligible participant |
| Release certificates for eligible participants | — | Permitted event workflow | Permitted event workflow | Institution oversight routes |
| View internal integrity assessment | — | Own event/committee scope | Own event/committee scope | Institute scope and independent review |
| Review integrity snapshot | — | — | — | Independent admin only |
| Institution-wide analytics and administration logs | — | — | — | ✓ |
| Committee handover authoring/review | — | — | Current committee term; independent review | Institute visibility as authorized |

Portal role does not automatically grant student participation privileges. A staff member uses student registration endpoints only if that account is also an eligible student role, which the role model does not provide in this demonstration.

## Feature limitations

- Local development defaults to a file-backed SQLite database. Hosted mode supports PostgreSQL; the current free Render configuration uses one web-service process and Neon PostgreSQL, not a multi-region deployment design.
- There is no external email/SMS delivery service. In-app notifications do not guarantee delivery outside an active account.
- Success prediction needs a materially larger and balanced historical sample than the demonstration provides. Accuracy from a small local history would not establish general predictive quality.
- Feedback themes are keyword-based and can miss context, negation, language variants and sarcasm.
- Analytics rely on accurate persisted records and academic-year labels. Missing operating hours, incomplete histories or absent expected-attendance values limit derived rates.
- Integrity checks detect missing, inconsistent or changed evidence; human reviewers must interpret context. They cannot independently verify physical attendance or supplier authenticity.
- Internal readiness/integrity assessments are staff-only and are not student-facing. A numeric score is not an approval or misconduct determination.
- The event report is a persisted JSON record; a standalone PDF report generator is not implemented.
- Accessibility and responsive checks are practical workflow checks rather than a formal conformance audit. Production deployment, proxy policy, backups and access monitoring need environment-specific operations.
