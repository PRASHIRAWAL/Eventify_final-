# Eventify++ V4 Multi-Committee Event Lifecycle Case Study

This case study follows two real demonstration proposals through parallel committee workflows and a controlled conflict-resolution continuation. The names and records are synthetic. **Current persistent demo state:** CodeSprint is published with a confirmed Computer Lab 1 reservation; Build with Google AI remains recommended and unresolved. **Resolution continuation:** a copy of the demonstration database was used to verify the alternative-slot approval flow. That copy is not the persistent demo and did not alter its pending conflict.

## Events and verified schedule

| Detail | Event A — CodeSprint Hackathon | Event B — Build with Google AI |
|---|---|---|
| Committee | CESA | GDG |
| Date | 20 January 2027 | 20 January 2027 |
| Requested venue | Computer Lab 1 | Computer Lab 1 |
| Event time, IST | 10:00–16:00 | 12:00–15:00 |
| Setup and cleanup | 30 min each; occupancy 09:30–16:30 | 30 min each; occupancy 11:30–15:30 |
| Registration | Team; capacity 50, expected 45, max team size 4 | Individual; capacity 35, expected 30 |
| Planned budget | ₹15,000 | ₹8,000 |
| Proposal PO mapping | PO1, PO2, PO5, PO9, PO11 | PO1, PO5, PO10 |
| Persistent demo state | Published; confirmed reservation | Recommended; approval blocked by conflict |

These values were read from the V4 demonstration database. CodeSprint has five registrations and the two accepted teams described later. Build with Google AI has no registration in the persistent database while it remains unpublished.

## Overall event lifecycle

```mermaid
flowchart LR
  A[Institute setup] --> B[Member drafts proposal]
  B --> C[ERAE preview and corrective actions]
  C --> D[Member submits to convenor]
  D --> E{Convenor review}
  E -->|revise| B
  E -->|recommend| F[Institute admin review]
  F --> G{Venue and mandatory gates pass?}
  G -->|return with suggestion| B
  G -->|reject with reason| X[Rejected with history]
  G -->|yes: atomic approval| H[Budget approved and event published]
  H --> I[Student discovery and registration]
  I --> J[Event execution and check-in]
  J --> K[Expenses, evidence and feedback]
  K --> L[Complete event and release eligible certificates]
  L --> M[EIAE snapshot and independent admin review]
  M --> N[Analytics, lessons and handover]
```

The schedule decision is a hard gate in the approval route and at the database layer. ERAE helps users understand missing or weak evidence; its score does not substitute for a valid reservation.

## Responsibilities and stage outputs

| Stage | Responsible role | User action | System/engine and backend validation | Output / next action |
|---|---|---|---|---|
| 1. Institutional setup | Institute Admin | Create committees, invite users, configure appointments and venues | Role authorization, institute scope, activation and term checks; venue records validate capacity and schedule fields | Four current-year committee teams and five available/maintained venue records |
| 1. Student onboarding | Student; Admin issues invitation | Activate account, complete profile and set interests/notifications | Activation token and rate limits; student-scoped profile | Independently authenticated student account |
| 2. Proposal creation | Committee Member | Enter event, goals, budget, venue, times, buffers, registration and PO mapping | Input constraints, committee scope, IVAE checks; proposal revision/document generation | Draft plus generated Word proposal and readiness findings |
| 3. Convenor review | Committee Convenor | Inspect evidence, revise or request change, then recommend | Current appointment, own-committee scope, optimistic event version and proposal revision history | Returned draft or recommended proposal; notification and history entry |
| 4. Conflict decision | Institute Admin | Compare overlapping requests and send a structured suggestion or return/reject | Recomputed buffered intervals, facility/capacity/accessibility fit, current reservations and blocks | Returned competing proposal, explicit reason and suggested schedule/venue |
| 5. Resubmission and approval | Member, Convenor, Admin | Authorized user revises; convenor forwards; admin approves | Fresh readiness/availability check; `BEGIN IMMEDIATE` transaction; unique overlap triggers; budget and reservation consistency | One approved reservation, budget authorization and publication, or transaction rollback |
| 6. Registration | Student | Register individually or form/join a permitted team; accept invitation | Published state, registration deadline, capacity, mode, team size, unique registration and explicit consent | Persisted registration, accepted team links and eligible private ticket |
| 7. Execution | Convenor and authorized committee staff | Start event and scan tickets | State/version checks; ticket hash validation; duplicate scan tracking; event/committee scope | Ongoing/completed history and attendance records |
| 8. Finance and feedback | Member/Convenor, Student, Admin | Upload receipt and claim; review claim; publish form; submit eligible feedback | Upload validation and digest; independent financial review; registration and feedback uniqueness | Reviewed expense evidence and attendee feedback |
| 9. Integrity and reporting | Committee staff, independent Admin | Generate report/audit and review snapshot | Evidence reconciliation, source fingerprint, stale checks and reviewer independence | Stored JSON report, immutable assessment, decision and actionable findings |
| 10. Continuity | Convenor and successor Convenor | Draft lessons/risks, attach report references/template, review and publish | Current committee term and independent review; published handover becomes read-only | Archived, traceable committee knowledge for a later term |

## Stage 1 — Institutional setup

The institute administrator creates CESA, GDG, CSI and Student Council, invites their committee members and convenors, and records 2026–2027 appointments with role, designation and department. The application represents the appointment as a committee-term record; it is not just a label on a user account. Five students activate separate student accounts and set different interests and notification preferences.

The admin records Main Auditorium (300), Seminar Hall A (120), Computer Lab 1 (60), Computer Lab 2 (40) and College Multipurpose Hall (200), with their configured facilities, accessible status, locations and permitted categories. Maintenance blocks, where needed, are time intervals and participate in the same conflict checks as bookings. Venue administration remains a distinct section in the admin portal.

## Stage 2 — Parallel event proposal creation

The CESA member creates CodeSprint as a team-based hackathon. The form records a capacity of 50, expected attendance of 45, maximum team size four, ₹15,000 planned budget, Computer Lab 1, computer/Wi-Fi/projector requirements, exact event time and setup/cleanup interval. The latest proposal maps PO1, PO2, PO5, PO9 and PO11. A generated Word document is attached to the proposal revision history.

In parallel, the GDG member creates Build with Google AI as an individual workshop for 35 with expected attendance 30 and a ₹8,000 planned budget. It requests Computer Lab 1, the 12:00–15:00 event interval plus 30-minute setup and cleanup, and maps PO1, PO5 and PO10. It too has generated Word proposal revisions.

Each member can run the IVAE-backed availability finder and the ERAE preview. Assessments explain known checks, mandatory blockers, warnings and next steps. An assessment result does not reserve a room. The current Build with Google AI readiness snapshot predates the later confirmation of CodeSprint’s reservation and is consequently stale for the live conflict state; the administrator sees the current conflict through allocation checks.

```mermaid
flowchart LR
  subgraph CESA[CESA · CodeSprint]
    CM[Member enters team mode, capacity 50, max 4, ₹15k] --> CV[IVAE checks Lab 1 and 09:30–16:30 occupancy]
    CV --> CR[ERAE, PO1/2/5/9/11, Word revision]
    CR --> CC[CESA Convenor review and recommend]
  end
  subgraph GDG[GDG · Build with Google AI]
    GM[Member enters individual mode, capacity 35, ₹8k] --> GV[IVAE checks Lab 1 and 11:30–15:30 occupancy]
    GV --> GR[ERAE, PO1/5/10, Word revision]
    GR --> GC[GDG Convenor review and recommend]
  end
  CC --> IA[Institute Admin sees competing proposals]
  GC --> IA
  IA --> CK[Recheck one shared venue calendar and buffered interval]
```

## Stage 3 — Convenor review

The CESA convenor reviews CodeSprint’s proposal, PO mappings, budget, exact schedule, facility needs and readiness details, then recommends it. The GDG convenor independently reviews Build with Google AI and recommends it. Proposal changes create revisions rather than overwriting prior generated documents. State history records who acted and why, and in-app notifications tell the next role that the proposal is ready for review.

Convenors can request revisions and, where permitted, make schedule/proposal corrections before forwarding. A change is validated and creates a new proposal document/revision. The admin receives a forwarded proposal only after the convenor’s action; a member cannot directly publish an event.

## Stage 4 — Venue conflict detection

CodeSprint’s buffered occupancy is `[09:30, 16:30)` and Build with Google AI’s is `[11:30, 15:30)`. The intersection is `[11:30, 15:30)`, four hours. The interval test is the standard half-open overlap rule: `a.start < b.end && b.start < a.end`.

At first both proposals can be pending because a pending proposal is a competing request rather than a confirmed reservation. Once CodeSprint is approved, Computer Lab 1 has a confirmed reservation across setup, event and cleanup. The admin’s attempt to approve Build with Google AI then returned HTTP 409 (“Reservation overlaps setup or event time”). The service rechecks the interval at approval, and SQLite overlap triggers reject any conflicting concurrent insert. Therefore both proposals may be forwarded, but both cannot obtain confirmed reservations for the same overlapping buffered interval.

```mermaid
flowchart TD
  P[Admin reviews recommended proposal] --> F{Venue, category, capacity, access and facilities fit?}
  F -->|no| S[Return with eligible venue/time suggestion]
  F -->|yes| C{Buffered interval conflicts with confirmed booking or active block?}
  C -->|yes| R[409; no reservation, budget approval or publication]
  R --> O{Resolve request}
  O -->|change venue/time| S
  O -->|await manual decision| W[Leave competing proposal pending]
  O -->|not acceptable| X[Reject with recorded reason]
  S --> M[Committee member makes authorized revision]
  M --> E[Recalculate IVAE and ERAE; create new revision]
  E --> V[Convenor forwards revised proposal]
  V --> P
  C -->|no| T[Atomic transaction: reservation + budget + published state]
  T -->|database race finds overlap| R
```

## Stage 5 — Conflict resolution and isolated continuation

### Persistent demonstration state

The admin’s attempted Build with Google AI approval was rejected by the live venue check. The persistent database remains deliberately unresolved: CodeSprint is published, the GDG proposal remains recommended, and no Build with Google AI registration is accepted. This is the state available for manual review.

### Verified continuation on an isolated database copy

The allocator was queried with the GDG proposal’s actual capacity, facilities, accessibility, category and date requirements. Computer Lab 2 has capacity 40 and is accessible, but it has no registered projector; it therefore fails the proposal’s projector requirement. The valid recommendation was a later slot in Computer Lab 1: **event 17:00–20:00; setup 16:30; cleanup through 20:30**. The setup interval starts exactly at the confirmed booking’s 16:30 end, so the intervals are adjacent, not overlapping.

In the isolated rehearsal, the institute administrator sent that structured venue/time suggestion and returned the proposal for changes. The GDG convenor reviewed the suggestion; an authorized committee user revised the proposal; the system generated the next proposal revision and re-evaluated feasibility/readiness; the convenor forwarded it; and the administrator approved it. The normal route then committed a confirmed reservation, approved ₹8,000 budget and published status in one transaction. The persistent demo database was not changed by this sequence.

| Event | Persistent demo request | Verified isolated continuation |
|---|---|---|
| CodeSprint Hackathon | Lab 1, 09:30–16:30 occupancy; confirmed | Unchanged: Lab 1, 09:30–16:30 |
| Build with Google AI | Lab 1, 11:30–15:30 occupancy; competing, pending admin decision | Revised in copy to Lab 1, 16:30–20:30 occupancy; non-overlapping, published |

The alternative schedule comparison is specific to this event’s actual constraints and allocator result. It is not an assertion that Lab 2 is suitable.

## Stage 6 — Publication and student participation

Published events appear in student event discovery and calendars and can trigger interest-matched in-app notifications. Registration requests are checked against event state, deadline, registration mode and capacity. When capacity is exhausted, the system uses its waitlist rules rather than silently exceeding the limit.

In the persistent demo, all five students are registered for CodeSprint. ByteForce’s captain is Ishita Kulkarni; Kabir Joshi and Sana Thomas accepted invitations as members. LogicLabs’ captain is Vihaan Patel; Meera Krishnan accepted the invitation. The students are individual registered participants with valid ticket records, and ticket scans record verified participation. Team membership is not treated as accepted until the invitee consents.

Build with Google AI has individual registration mode. It has no registrations in the persistent demo because it is not published. In the isolated continuation after the alternative schedule was approved, the normal individual registration and ticket APIs accepted the synthetic student registrations. Those additional records exist only in that isolated copy.

```mermaid
flowchart LR
  E[Published event] --> D[Student discovers event / calendar]
  D --> M{Registration mode}
  M -->|individual/open| I[Student registration request]
  M -->|team| C[Captain creates team and registers]
  C --> N[Invite member]
  N --> A{Invitee explicitly accepts?}
  A -->|no| Q[Membership stays unaccepted]
  A -->|yes| R[Accepted membership and eligible registration]
  I --> L{Capacity available?}
  R --> L
  L -->|no| W[Waitlist according to event rules]
  L -->|yes| T[Persist registration]
  T --> K[Issue private QR ticket]
  K --> S[Authorized staff scans at event]
  S --> X{Already scanned?}
  X -->|yes| U[Record duplicate scan]
  X -->|no| V[Record verified entry]
```

## Stage 7 — Event execution

After publication, the convenor moves the event to ongoing status. Authorized committee staff scan each participant’s QR ticket. The backend validates ticket ownership/event association, records the scanner and scan device, and flags repeated scans. Attendance is based on persisted check-ins, not expected attendance or dashboard placeholders.

Staff can then upload receipts and submit expense claims. Upload validation and content digests protect document handling. The administrator reviews supporting documents and expense claims, keeping proposed budget, approved budget and approved expenditure distinct. On event completion, the convenor records the lifecycle transition with the current event version.

## Stage 8 — Feedback and certificates

Authorized event staff publish a feedback form. Eligible participants submit a single response through their own account. Feedback summaries are derived from actual ratings and comments; keyword topics are transparent heuristics. Certificates are releasable through the supported workflow to participants meeting the implemented eligibility checks, including recorded check-in and feedback. The bootcamp demo contains five eligible awards. Ticket and certificate codes are private and are not included in this document.

## Stage 9 — Integrity assessment and report

Once an event is completed, the committee can generate an event report and request EIAE assessment. The report snapshot contains stored summaries and reconciliation references; it is JSON-backed data, not a standalone PDF report. The assessment checks attendance scans against checked-in registrations, duplicate/repeated entries, finance and approved receipts, approved proposal/PO documentation, venue reservation and execution history, feedback eligibility and coverage, complaints and action traceability.

The system reports missing evidence, inconsistencies and corrective recommendations without automatically attributing intent or misconduct. The snapshot is immutable and fingerprinted. An institute administrator who did not create the assessment performs an independent review. If evidence changes after the snapshot, the stale assessment must be regenerated before review.

```mermaid
flowchart TD
  C[Event completed] --> G[Generate report snapshot]
  C --> E[Generate EIAE snapshot]
  E --> A[Reconcile check-ins, scans, budget, receipts, docs, feedback, complaints, history]
  A --> F[Fingerprint evidence and store immutable findings]
  F --> R{Independent administrator review}
  R -->|source/version changed| S[Mark stale; regenerate snapshot]
  S --> A
  R -->|current| D[Record review decision separately]
  D --> O[Committee acts on recommendations]
  G --> X[Dashboard, authorized document/report views and continuity references]
  O --> H[Analytics and handover evidence]
```

## Stage 10 — Institutional intelligence and continuity

After completion, event data contributes to committee and institutional analytics: completion status, expected and verified attendance, participation, approved budget and spend, venue use (where operating hours are configured), feedback patterns and proposal/approval turnaround where histories allow calculation. Filters operate over actual academic-year labels, date ranges, committees, categories, venues and statuses; missing source data is not synthesized.

Event Success Predictor training is withheld until the source history meets its ten-event and class-balance thresholds. This five-event demonstration does not establish a trained prediction or meaningful accuracy. Rule-based feedback topics and event-level readiness/integrity scores remain distinguishable from the trained historical classifier.

Convenors can preserve reviewed reports, lessons, risks and a selected proposal template in a committee handover. A later convenor can review and publish the record. Templates carry selected proposal fields and PO mappings only; they do not copy a prior event’s approvals or evidence.

## Required visual reference: four-role interaction

```mermaid
sequenceDiagram
  actor M as Committee Member
  actor C as Committee Convenor
  actor A as Institute Admin
  actor S as Student
  participant V as IVAE / ERAE / EIAE and API
  M->>V: Create proposal, schedule, facilities, budget, POs
  V-->>M: Availability, readiness checks, document revision
  M->>C: Submit proposal
  C->>V: Review, revise or recommend
  V-->>A: Forwarded proposal and conflict context
  A->>V: Check mandatory gates and venue interval
  V-->>A: Conflict or available alternative
  A->>C: Return with structured suggestion
  C->>M: Request authorized revision
  M->>V: Revise and regenerate proposal
  C->>A: Re-forward
  A->>V: Approve proposal
  V-->>S: Published event and interest-based notification
  S->>V: Register, consent to team invite, obtain ticket
  M->>V: Scan ticket; submit evidence and expense
  S->>V: Submit eligible feedback
  C->>V: Complete event; request report and assessment
  A->>V: Independently review current integrity snapshot
```

## Event state transition reference

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> submitted: Member submits
  submitted --> recommended: Convenor forwards
  submitted --> changes_requested: Convenor returns
  changes_requested --> draft: Member revises
  recommended --> admin_changes_requested: Admin returns with reason/suggestion
  admin_changes_requested --> draft: Authorized user revises
  recommended --> published: Admin approval and atomic reservation/budget
  recommended --> rejected: Admin rejection with reason
  published --> ongoing: Convenor starts event
  ongoing --> completed: Convenor completes event
  draft --> cancelled: Authorized cancellation
  published --> cancelled: Authorized cancellation, subject to workflow checks
```

State labels are application values. The history records actor, prior/new state, note and time. Re-forwarding a revised proposal creates a fresh decision path; the database is not directly seeded with fictional approvals for the demonstration workflow.

## Screenshots

The screenshots are actual portal captures of the persistent demonstration state, not renderings of the isolated continuation.

![Actual venue day view with confirmed and competing timed requests](images/demo/venue-day-calendar.png)

![Actual administrator conflict comparison](images/demo/venue-conflict-comparison.png)

![Actual CodeSprint proposal and readiness panel](images/demo/codesprint-proposal-readiness.png)

![Actual student registration and team view](images/demo/student-registration-team.png)

![Actual completed bootcamp integrity report and review](images/demo/bootcamp-integrity-report.png)

![Actual institutional analytics derived from demonstration records](images/demo/institutional-analytics.png)
