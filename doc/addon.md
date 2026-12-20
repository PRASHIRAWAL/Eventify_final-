> Historical document. See [V4 release notes](update_v4.md) for the active system.

# Eventify++ Add-on Plan: Simple Changes and New Features

Reviewed: 13 December 2026

This document is a practical upgrade plan for Eventify++. The early version was created while we were learning. It has useful screens and ideas, but many values are still hardcoded, stored in the browser, or disconnected from the backend. The goal now is to make the same product reliable, maintainable and technically distinctive.

## Main change in one sentence

Move Eventify++ from “different dashboards showing demo data” to “one shared event record used by every dashboard.”

## What should change first

### 1. Use one backend and one database

Current problem:

- Some screens use `localStorage`.
- Some APIs use SQLite.
- Student authentication uses MongoDB.
- The old Flask application is separate from the FastAPI application.
- An event approved in one browser may not exist on the server.

Change:

- Use FastAPI as the main application.
- Use one database for users, committees, events, registrations and reports.
- Make every dashboard call the API.
- Use browser storage only for temporary UI preferences.
- Remove or clearly isolate the old Flask demo.

Done when: an event created on one device can be approved on another device and is visible to a newly logged-in student.

### 2. Make authentication consistent

Change:

- Use one user table and one token system.
- Use the same role names everywhere: `student`, `committee_member`, `committee_convenor`, `institute_admin`, `zonal_admin`, `main_admin`.
- Replace hardcoded passwords and credentials with environment variables or seeded development accounts.
- Use one frontend token key, for example `eventify_token`.
- Protect every event, document, complaint and report endpoint with server-side permissions.
- Fix the MongoDB ObjectId versus SQL integer identity mismatch by choosing one identity source.

Done when: a user cannot read or edit another committee’s event, document, complaint or report.

## Database models to add or update

The existing `backend/models.py` has useful starting models, but `Event` is too small and several features store JSON strings. Add proper models and relationships.

### Existing model versus required action

| Existing model | Action | Why |
|---|---|---|
| `User` | Update | Add unique identity, active status, consistent role and account timestamps. |
| `Committee` | Update | Add institute, code, active status and proper convenor relationship. |
| `Event` | Major update | Replace overlapping `approved`, `status` and `lifecycle` fields with one state machine and add venue, capacity, budget and version fields. |
| `Proposal` | Update or merge into `Event` | A proposal should create or update one event instead of becoming a separate disconnected record. |
| `Registration` | Update | Add user ID, UUID ticket, capacity status, cancellation and check-in state. |
| `Participation` | Update | Link it to a verified check-in and event result rather than manually entered attendance only. |
| `AuditLog` | Update | Add event ID, request ID, result and structured details. |
| `Complaint` | Update | Add status, assigned reviewer, response, resolution date and optional event ID. |
| `EventPrediction` | Update | Link to `event_id` and record model version, input snapshot and result source. |
| `FeedbackAnalysis` | Update | Link to `event_id`, protect raw feedback and store model metadata. |
| `VenueCheck` | Replace | Use `Venue` and `VenueReservation`; a one-time availability check is not a reservation. |
| `WorkforcePrediction` | Split | Keep the recommendation record, but create `WorkforceAssignment` for actual people and tasks. |
| `CommitteeProfile` | Keep and update | Make it a profile of `Committee`, not a second source of membership truth. |

### New models that should be created

Create these as separate SQLModel tables:

| New model | Minimum purpose |
|---|---|
| `EventStatusHistory` | Permanent history of every event transition. |
| `Venue` | Capacity, facilities, accessibility and active venues. |
| `VenueReservation` | Confirmed time blocks, including setup and teardown. |
| `Team` | One team registered for one event. |
| `TeamMember` | Users belonging to a team; replaces the JSON member list. |
| `CheckIn` | QR scan, time, scanner and duplicate-scan status. |
| `Budget` | Planned and approved amount for an event. |
| `Expense` | Actual spending, receipt, category and approval status. |
| `EventDocument` | Versioned proposal, approval, receipt and report files with hashes. |
| `WorkforceAssignment` | Person, task, shift, status and approval for event staffing. |
| `FeedbackForm` | Questions and publishing status for one event. |
| `FeedbackResponse` | Anonymous or consent-based response linked to an event. |
| `Notification` | Approval, assignment, registration and cancellation notifications. |
| `ModelRun` | Reusable record of any prediction, its inputs, output and model version. |

Do not create duplicate models for the same concept. For example, use one `Event` table for an event and one `EventStatusHistory` table for its history; do not keep separate browser-only event objects for each dashboard.

### Update `User`

Add or verify:

- unique email;
- active/disabled status;
- role using one consistent enum;
- password reset and email verification fields;
- `created_at` and `updated_at`.

### Update `Committee`

Add or verify:

- institute ID;
- committee code;
- active status;
- convenor relationship;
- created and updated timestamps.

### Update `Event`

Replace the current mixture of `approved`, `status` and `lifecycle` with one clear status field:

`draft`, `submitted`, `recommended`, `approved`, `published`, `ongoing`, `completed`, `rejected`, `cancelled`.

Add:

- `public_id` or UUID;
- `title`, `description`, `event_type`;
- `committee_id` and `created_by`;
- `start_at`, `end_at`;
- `setup_start_at`, `teardown_end_at`;
- `venue_id`;
- `capacity` and `expected_attendance`;
- `budget_limit`;
- `visibility`;
- `version` for concurrent editing;
- `created_at`, `updated_at`, `published_at`, `completed_at`.

### Add `EventStatusHistory`

Stores every status change:

- event ID;
- old status;
- new status;
- changed by;
- reason or note;
- timestamp.

This makes approvals and rejections traceable.

### Add `Venue` and `VenueReservation`

`Venue` should contain:

- name;
- capacity;
- location;
- facilities;
- accessibility information;
- active status.

`VenueReservation` should contain:

- event ID;
- venue ID;
- start and end time including setup and teardown;
- reservation status;
- created by.

The database must reject overlapping confirmed reservations.

### Update `Registration`

Add:

- server-generated registration UUID;
- user ID instead of relying only on email;
- registration status: `reserved`, `confirmed`, `cancelled`, `checked_in`, `expired`;
- team ID where applicable;
- QR ticket ID and QR hash;
- registration and cancellation timestamps.

Do not mark a ticket confirmed until the database transaction succeeds.

### Add `Team` and `TeamMember`

Do not store team members as one JSON string. Store:

- team ID;
- event ID;
- team name;
- captain user ID;
- member user IDs;
- invitation status.

### Add `CheckIn`

Stores:

- registration ID;
- scanned by;
- scan time;
- entry or exit type;
- device or scan reference;
- duplicate-scan result.

### Add `Budget` and `Expense`

Store planned budget, approved budget, vendor, amount, category, receipt path, approval status and approver. Do not display “funds allocated” unless a ledger record exists.

### Add `EventDocument`

Store:

- event ID;
- document type;
- original filename;
- server filename;
- version number;
- file hash;
- uploaded by;
- approval status;
- uploaded timestamp.

### Update AI models

`EventPrediction`, `FeedbackAnalysis`, `VenueCheck` and `WorkforcePrediction` should all include:

- `event_id`;
- `created_by`;
- `model_name`;
- `model_version`;
- `result_source` with values `model`, `rule_based` or `fallback`;
- input data as structured fields or a protected JSON snapshot;
- confidence or uncertainty;
- created timestamp.

Do not use `committee_id = 1` as a default. Get the committee from the authenticated user and verify membership.

### Improve `AuditLog`

Add:

- event ID;
- request ID;
- action result;
- IP/device metadata only when legally appropriate;
- structured JSON details;
- timestamp.

Audit entries should not be deleted during normal use.

## Features to build in a clear order

### Feature 1: Real event proposal and approval

1. Committee member creates a draft through the API.
2. Convenor reviews and recommends it.
3. Institute admin approves or rejects it.
4. Approval creates a published event record.
5. Student dashboard loads published events from the API.

Replace the current browser arrays such as `pendingEvents`, `approvedEvents` and `rejectedEvents` with API responses.

### Feature 2: Smart venue availability

When an organizer enters an event time, the system should check:

- venue capacity;
- existing reservations;
- setup and teardown time;
- accessibility needs;
- event type restrictions.

If unavailable, return three ranked alternatives and explain why each was selected.

This replaces the current fixed venue rules and gives Eventify++ a useful technical feature.

### Feature 3: Workforce recommendation and assignment

Calculate the required number of people from attendance, venue, event type, complexity and time. Then match real committee members by:

- skill;
- availability;
- current workload;
- role preference.

Allow the convenor to approve or change assignments. Save assignments in the database and notify members.

### Feature 4: Real registration and QR check-in

Remove the hardcoded Google Form flow. Add API registration, capacity limits, cancellation, waitlists, QR tickets and staff scanning.

The student should see the real server status, not a locally created “confirmed” ticket.

### Feature 5: Evidence-based event report

At event completion, combine:

- registrations;
- actual attendance;
- budget and expenses;
- feedback analysis;
- incidents or complaints;
- photos/documents;
- AI predictions versus actual results.

Generate a report with the event ID, data sources, calculation date and reviewer approval.

### Feature 6: Explainable Event Integrity Score

Create one score for planning readiness using visible factors:

- venue conflict risk;
- capacity risk;
- staffing readiness;
- budget readiness;
- document completeness;
- registration demand;
- previous event performance.

Show the score breakdown and recommended fixes. Store the input values, result, model version and reviewer decision.

This should be the main innovation feature instead of several disconnected predictors.

## Files that should be changed

- `backend/models.py`: clean and expand database models.
- `backend/database.py`: add migrations and production database configuration.
- `backend/auth.py` and `backend/deps.py`: unify identity, roles and permissions.
- `backend/committee.py`: use authenticated committee IDs and real event workflows.
- `backend/student_routes.py`: use server registrations, tickets and check-ins.
- `backend/main.py`: remove embedded secrets, restrict CORS and add health/readiness checks.
- `Frontend/student_dashboard.html`: load events and tickets from APIs.
- `Frontend/committee_convenor.html`: create and review server-backed proposals.
- `Frontend/institute_admin.html`: approve actual proposals and show real analytics.
- `Frontend/committee_member.html`: show actual assignments and documents.
- `Frontend/success_predictor.html`, `venue_checker.html` and `workforce_predictor.html`: submit `event_id` and display source/explanation.
- `requirements.txt`: add missing packages such as `python-docx` if the Word generator remains part of the product, and pin compatible versions.
- Add `tests/`: authentication, permissions, state transitions, venue conflicts, registration capacity, QR check-in and report generation.

## Remove or fix from the early version

- hardcoded admin and committee passwords;
- embedded database credentials;
- wildcard CORS;
- debug and credential-revealing routes;
- duplicate JavaScript function definitions;
- fake chart totals and sample event records in production mode;
- local-only approval, ticket, complaint and report confirmations;
- fixed committee ID `1` in AI routes;
- mixed role names such as `inst_admin`, `institute_admin`, `super_admin` and `mainadmin`;
- separate token keys such as `access_token`, `eventify_token` and `eventify_user`;
- file uploads based only on filename extensions;
- marking reports complete when an upload fails;
- storing teams, AI results and document metadata as unvalidated JSON strings where relational tables are needed.

## Simple development plan

### Week 1: Clean foundation

Unify roles and login, remove secrets, create migrations, add tests and make the database start cleanly.

### Week 2: Shared event lifecycle

Create the event models and APIs. Connect committee and admin screens to real event records.

### Week 3: Student participation

Build real registrations, capacity checks, QR tickets and check-in.

### Week 4: Smart planning

Build venue conflict detection, workforce suggestions and the explainable Event Integrity Score.

### Week 5: Evidence and reports

Add document versions, hashes, expenses, feedback linkage and final reports.

## Patent-focused documentation

The strongest candidate is not “an event website.” It is the technical workflow that combines:

1. event planning data;
2. live venue, capacity, workforce and budget constraints;
3. ranked alternatives;
4. explainable recommendations;
5. verified registration and attendance;
6. an evidence-linked audit history.

Document the data flow, database relationships, decision algorithm, conflict-resolution method, examples and measurable improvement. Keep dated architecture diagrams, test results, contributor records and invention notes. A patent professional must perform the prior-art and patentability review before public filing or making patent claims.

Do not call the product “patent pending” unless an application has actually been filed.

## Patent readiness: what we still need to do

The roadmap and database design are not enough by themselves. Complete this checklist before describing Eventify++ as ready for patent filing.

### A. Finish and prove the technical invention

- Implement the shared event lifecycle in the backend.
- Implement the Event Integrity Engine as working code, not only a score displayed on a page.
- Connect venue, capacity, timing, workforce, budget, registration and attendance data to the same event ID.
- Implement the method that detects conflicts and ranks alternative plans.
- Store the reasons behind each recommendation.
- Add real QR registration and check-in records.
- Add the evidence timeline and audit history.
- Test the system with realistic event scenarios and failure cases.

The patent application should describe a working technical process. Screenshots and feature names alone are weak evidence.

### B. Show a technical improvement

Measure the result against the old approach or a simple baseline. Record numbers such as:

- fewer double-booked venues;
- lower planning time;
- fewer staffing shortages;
- improved capacity utilization;
- faster approval-to-publication time;
- fewer false “confirmed” registrations;
- more complete event reports.

Keep the test inputs, baseline method, system version, output and date. A patent professional can decide which improvements are relevant, but the team must first create reliable evidence.

### C. Prepare the invention disclosure

Create a private invention document containing:

1. The problem existing event systems fail to solve.
2. The complete Eventify++ solution.
3. A system architecture diagram.
4. A database and data-flow diagram.
5. The event state-transition diagram.
6. The conflict-detection and alternative-ranking steps.
7. The QR verification and evidence-linking steps.
8. At least three detailed examples.
9. Alternative implementations and fallback behavior.
10. Test results showing the technical improvement.

Describe the actual mechanism, not only words such as “AI-powered,” “smart,” “automated” or “centralized.”

### D. Identify the inventors and owners

- List every person who contributed to the inventive technical concept.
- Separate inventors from programmers, designers, testers and supervisors.
- Record each person’s contribution in writing.
- Confirm who owns the code, models, designs, datasets and documentation.
- Obtain written assignments or institutional permissions where required.
- Check whether a college, employer, sponsor or grant has ownership rights.
- Keep dated commits, diagrams, meeting notes and prototype versions.

Inventorship and copyright authorship are not automatically the same thing. A patent professional should review the final inventor list.

### E. Perform a prior-art search

Search before publishing detailed invention material. Search combinations of:

- event scheduling and resource allocation;
- venue conflict resolution;
- workforce assignment;
- QR attendance systems;
- explainable recommendation systems;
- event audit trails;
- registration capacity and waitlists;
- computer-related inventions using multiple constraints.

For every similar patent, paper, product or open-source project, record:

- title and link;
- publication date;
- what it already does;
- what Eventify++ does differently;
- which part of Eventify++ may still be obvious or already known.

Use official patent databases where possible and ask a registered patent agent to review the search. Do not assume that a feature is new because it is new to our team.

### F. Protect confidentiality before filing

- Keep invention diagrams, detailed algorithms and private test results in a restricted repository.
- Use confidentiality agreements before sharing with outside people.
- Do not publish the full technical method in GitHub, a paper, a competition submission or a public demo before taking professional advice.
- Do not disclose source code or detailed claims in presentations unless the disclosure has been approved.
- Record any previous presentation, demo, upload, sale or public use and its date.

Public disclosure can affect patent rights. The applicable rules depend on the country, so obtain advice before relying on any grace period.

### G. Make the Indian computer-related invention position clear

If filing in India, do not frame the invention merely as a business method, event-management idea, mathematical formula or computer program by itself. Explain the concrete technical architecture, data processing, conflict-resolution mechanism, security process and measurable technical result. Review the current [IP India CRI guidelines](https://ipindia.gov.in/resource/patents-resources-guidelines) and Section 3 of the Patents Act with an Indian patent professional.

The product may need a carefully drafted computer-related invention claim. This cannot be solved by adding the words “AI,” “blockchain,” “cloud” or “machine learning.”

### H. Choose a filing strategy with a professional

Ask a patent agent or attorney to advise on:

- provisional versus complete application;
- Indian filing and possible international filing;
- the correct applicants and inventors;
- claim scope;
- drawings and flowcharts;
- disclosure requirements;
- prior-art objections;
- deadlines after a provisional filing.

Do not assume a provisional application guarantees a patent. It creates an early filing position, but the later application must properly describe the claimed invention and the application must continue through the required process.

### Patent readiness gate

Mark Eventify++ **Patent Review Ready** only when all of these are true:

- the core workflow works on the server;
- the proposed models are implemented and tested;
- the technical mechanism is documented;
- measurable improvement is recorded;
- inventors and ownership are confirmed;
- prior-art searching is completed;
- public disclosures are reviewed;
- a patent professional has reviewed the invention disclosure.

Until then, use the status **Patent Candidate — Under Development**, not **Patent Pending**.

## Copyright checklist

Keep ownership records for the original:

- Python, HTML, CSS and JavaScript code;
- UI design, text, diagrams and report templates;
- training code, evaluation code and legally owned datasets;
- logos, illustrations and branding.

Add a `LICENSE`, `NOTICE` or ownership file with contributors, third-party libraries and dataset permissions. Copyright generally protects the original code and creative expression, not the underlying idea, algorithm or feature list.

## Final definition of success

Eventify++ is upgraded successfully when one event can be created, approved, published, registered, checked in, analyzed and closed from separate accounts and devices, while every screen shows data from the same backend event record.

This is engineering and planning guidance, not legal advice. Patent and copyright decisions should be reviewed with a qualified professional in the relevant jurisdiction.
