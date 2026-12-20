> Historical document. See [V4 release notes](update_v4.md) for the active system.

﻿# Eventify++ update v1

**13 December 2026** · Branch `feature/eventify-update-v1` · Based on `0976aea`

This update replaces the separate demo workflows with one FastAPI application. A committee member, convenor, institute admin and student can now work on the same event through publication, registration, check-in and reporting. The workflow has been tested locally using distinct accounts in one browser. Separate-device verification and deployment checks remain open.

See the [setup and operating guide](../README.md), [original add-on plan](addon.md) and [pre-upgrade review](current_status.md).

## What changed for users

| User | Workflow available in v1 |
|---|---|
| Visitor | Explore the animated landing page at `/`. Use `/login` to sign in or `/activate` to redeem an institute invitation. |
| Committee member | Set availability, create a draft, map PO1–PO12, check venues, save a Word proposal, attach a PDF or DOCX, submit and respond to requested changes. View assignments, upload evidence and scan tickets when assigned. |
| Committee convenor | Review submissions, return them with a required note, edit a revision directly or send it to the institute. Priority requests appear first with a red alert. Recommend and assign staff, publish feedback questions, open check-in and complete the event. |
| Institute admin | Invite students and organizers, create venues, review proposal details and files, approve and publish or reject with a reason. Review receipts, expenses, scores and reports. |
| Student | Find published events, register, join a waitlist, cancel, form a team by invitation, obtain a QR ticket, submit consented feedback after check-in and track complaints. |
| Zonal and main admins | Inspect events and evidence within their institute. Both roles currently have read-only oversight. |

The public pages and protected dashboard share the Eventify++ logo, locally hosted Poppins fonts, lilac palette and responsive layouts. The dashboard restores navigation, a calendar, activity, document and ticket views, search and notifications. Role-specific controls replace the separate HTML dashboards. The landing guide provides predefined instructions.

### How one proposal moves through the system

1. Saving a draft creates a versioned Word document from the event details and mapped Programme Outcomes. An optional supporting PDF or DOCX of up to 4 MB is retained across edits unless replaced or removed. The generated layout uses IST and differs from the institute's original Word template.
2. Submission sends the proposal to the convenor. Returning it records `changes_requested` and the reason. A member revises and resubmits. A convenor edit keeps it under review. Version checks reject stale edits.
3. A normal or priority recommendation enters the institute queue. Priority affects ordering and highlighting only. The institute admin makes the publication decision.
4. Approval rechecks venue availability, reserves the buffered time, authorizes the proposed budget in full and records approval and publication in one transaction. Published events appear on the calendars of eligible accounts. Cancellation releases the reservation.
5. Registration closes at the scheduled start. Confirmed students can issue tickets. Reissuing invalidates the previous code. The convenor starts check-in and later marks completion. A member or convenor can then generate a report for independent admin review.

Idle dashboards check for changes every 15 seconds and on returning to the tab. Refresh manually after saving edits if needed. Each dashboard session survives reloads. Signing out revokes that session while other signed-in accounts can remain open.

## Comparison with the add-on plan

| Plan area | Implemented and observable | Remaining work or limits |
|---|---|---|
| Foundation and identity | One SQLModel user store, six role names, institute and committee authorization, password hashing, expiring server sessions, HttpOnly browser cookies, API bearer authentication, single-use invitations, health and readiness routes. | Invitations are delivered manually. Add verified email delivery, password recovery, account lifecycle controls and sign-in throttling. Confirm the intended scope of zonal and main administrators. |
| 1. Proposals and approvals | Shared event ID, state history, revision history, generated documents, attachments, changes requested, priority review and admin publication. | Match the official Word template and its detailed income and expenditure fields. Exercise legacy submissions and concurrent review on separate devices. |
| 2. Smart venue availability | Checks capacity, event type, accessibility, setup and teardown. Returns up to three suitable alternatives with reasons. SQLite triggers reject overlapping confirmed reservations. | Add venue editing and deactivation, persist standalone availability decisions where required, and benchmark conflicts and utilization against a baseline. |
| 3. Workforce | Rule-based headcount and task matching use availability, skills, preferences and workload. Convenors assign, change and release members. Members receive in-app notices. | A member has one availability interval. Assignments cover the full buffered event. Add multiple availability windows and independent shifts, then measure actual staffing shortfalls. |
| 4. Registration and check-in | UUID registrations, capacity enforcement, cancellation, queue promotion, teams, hashed QR codes, photo and manual checks, duplicate scan logging and verified attendance. | Test physical devices and larger concurrent loads. Add exit tracking and explicit participation or event-result records if required. |
| 5. Evidence and reports | Budget ledger, expense approval, validated receipt and photo images, hashed versioned files, complaints, consented ratings and downloadable JSON snapshots with source IDs, timestamp and reviewer decision. | Reports aggregate ratings and compare attendance against expectations and staffing against recommendations. Add richer feedback forms, anonymous responses, text analysis and validated model-versus-actual comparisons. Regenerate reports after evidence changes. |
| 6. Event Integrity Score | Stores seven factor scores, corrective suggestions, inputs, rule version, source and reviewer decision. Factors cover venue, capacity, staffing, budget, documents, demand and past attendance. | Validate weights and missing-data handling against historical outcomes. Record uncertainty, baseline performance and limitations before making predictive claims. |

## Engineering and data changes

- [Backend](../backend/main.py) and [database](../backend/database.py) replace the Flask entry point, mixed MongoDB identity and browser-only event arrays. Legacy analysis assets and templates remain outside the served application.
- [Schema](../backend/models.py) version 2 supports fresh databases and upgrades version 1 in place. The default file is `eventify-v2.db`. The earlier unversioned database, MongoDB identities and browser data are not imported. Existing drafts need PO mapping before submission.
- [Committee workflows](../backend/committee.py), [proposal generation](../backend/proposal_generator.py) and [student workflows](../backend/student_routes.py) use shared event records. The audit log stores successful actions with request IDs. Failed-action coverage and a retention policy are still needed.
- Proposal revisions, generated files and attachments use shared document records. Verified check-ins provide attendance. Shared model-run records capture workforce, integrity and report outputs. Dedicated trained predictors and a separate committee profile are outside this release.
- Images are decoded and normalized to JPEG. Document downloads require authorization. The application uses same-origin requests. Dependencies are pinned in [requirements.txt](../requirements.txt). The [font license](../Frontend/fonts/LICENSE) accompanies Poppins.

## Verification

| Check | Result and scope |
|---|---|
| [Integration tests](../tests/test_workflow.py) | Nine tests passed. Coverage includes access boundaries, session revocation, invitation reuse, stale drafts, cancellation, return and revision, attachment validation, priority review, venue overlap, concurrent seat allocation, teams, check-in and report approval. |
| [Chrome workflow](../tests/browser.py) | Passed using four accounts in separate tabs in one browser context. Tested mobile and desktop widths, reloads, DOCX upload and download, convenor editing, priority review, publication on four calendars, student registration, ticket code entry, report generation and logout isolation. |
| Local schema upgrade | The local workflow database upgraded from version 1 to 2 and retained its existing draft. This is separate from importing the original application's data. |

Run the checks using the [verification instructions](../README.md#verification). Test databases and credentials are local and excluded from Git. These checks do not establish production capacity, real-camera reliability, or performance improvements.

## Recommended next work

1. **Before a shared pilot**, test two physical devices across one server, including a real phone QR photo, returned proposal, urgent approval, conflicting booking and last-seat race. Verify that unauthorized users cannot access files or unpublished proposals.
2. **Before importing real records**, build a repeatable migration with identity mapping, count reconciliation, backups and a tested rollback. Verify historical records and preserve source files.
3. **Before public deployment**, rotate previously exposed credentials, configure HTTPS and rate limits, implement account recovery, review attachment handling, protect backups and test restore. Measure SQLite write contention, paginate long histories and choose the deployment database from load-test results.
4. **For product completeness**, finish the institute template, flexible shifts, feedback and participation gaps above. Review model quality and reporting with actual institute data under appropriate permissions.
5. **For the add-on evidence checklist**, record dated baseline comparisons for booking conflicts, approval time, staffing, utilization, registration accuracy and report completeness. Keep detailed results, architecture diagrams, data flows, examples, fallback behavior and contribution records in restricted storage.

## Patent and ownership checklist

The plan's current label is **Patent Candidate — Under Development**. The repository does not establish that the review gate has been met. Remaining items include a private invention disclosure, inventor and ownership confirmation, prior-art comparison, disclosure history and confidentiality review, professional review of the Indian computer-related invention position and a filing decision. Add project-level ownership, contributor, asset and dataset permission records. The bundled font license applies to that dependency only.
