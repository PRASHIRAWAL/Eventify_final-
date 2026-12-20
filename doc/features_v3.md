> Historical document. See [V4 release notes](update_v4.md) for the active system.

# Eventify++ V3 · Guide to all four portals

[Release notes and test inventory](update_v3.md) · [Setup and operating limits](../README.md)

Eventify connects proposal writing, committee review, institute approval, participation and post-event evidence. A single event record links its revisions, venue reservation, budget, registrations, attendance, feedback, documents, reports and certificate release.

## Who does what

The example deployment uses **one institute administrator**, multiple committees with their own faculty conveners, multiple members in each committee and multiple student accounts. One administrator is the operating model for this walkthrough. The application does not impose a database-wide limit of one administrator.

| Capability | Institute administrator | Faculty convener | Committee member | Student |
| --- | --- | --- | --- | --- |
| Manage committees, appointments and venues | Own institute | View own directory | View own directory | View venue information |
| Invite or activate accounts | Issue invitations | Activate own account | Activate own account | Activate own account |
| Create a proposal | Review forwarded proposals | Create for own committee | Create for own committee | No |
| Edit a draft and submit | No | Own drafts | Own drafts | No |
| Review submitted proposals | After forwarding | Edit, return or forward | Read comments and revise own returned work | No |
| Publish, approve budgets or reject | Yes | Request institute review | No | No |
| Cancel an event | Eligible institute-stage records | Eligible own-committee records | No | Cancel own registration before close |
| Register, join a team and obtain a ticket | Monitor | Monitor own events | Monitor own events | Own registrations and tickets |
| Start check-in and complete an event | Monitor | Yes | No | No |
| Verify QR tickets | Monitor | Own committee | Own committee | Present own ticket |
| Feedback | Review and analyze | Draft, publish and analyze | Draft, publish and analyze | Submit once after verified attendance |
| Documents and expenses | Review and decide | Upload and submit | Upload and submit | Own certificate and ticket |
| Certificates | Monitor and preview released template | Preview and release | Preview and release | Download own eligible certificate |
| Complaints | Review and resolve | Review and resolve | No committee-wide complaint review | Submit and track own complaints |
| Reporting | Institute analytics and independent review | Committee analysis and event reports | Event reports and planning tools | Own participation records |

Permissions are checked by the server. A post such as Treasurer or Chairperson changes the directory entry only. Editing a profile cannot change a role, institute or committee.

## Accounts and multiple users

1. Provision the administrator using the [setup instructions](../README.md#first-start-on-windows).
2. In **Committees**, create the committees that will organize events. Use distinct codes. Supply a name, department or category, description, academic year and operational status.
3. Open each committee. Use **Members** to invite organizers under committee member accounts. Use **Faculty Appointments** to invite professors or assign existing faculty accounts. A faculty account needs a current appointment before sign-in.
4. Use **Accounts · Invite student** on the committee directory for participant accounts. Use a distinct email address for every account. A person with a member account cannot use that account as a student.
5. Deliver each activation code privately. The recipient opens **Activate an invitation**, enters the email and code, and chooses a password of at least 12 characters. Codes expire after 24 hours. Reissuing a pending invitation invalidates its prior code. Email delivery is manual.
6. Sign in through `/login`. Open a fresh login page in another tab to use another account in the same browser. Each session has its own dashboard URL and HttpOnly cookie. Keep these URLs private. Sign out of each session separately. Closing a tab alone does not sign out. Sessions last at most eight hours.
7. The dashboard refreshes idle views periodically. Use **Refresh** after another person acts, especially during a review or while a form is open. A stale proposal version produces a conflict. Reload the current version before trying again.

### Academic years and transfers

- Appointments use inclusive start and end dates in IST. Choose consecutive academic years and a term of at most 366 days. Faculty appointments can be scheduled in advance.
- The appointment workflow supports one current committee per person and one assigned faculty convener per committee at a time. Different committees operate concurrently. Review overlapping terms before confirming a replacement. There is no simultaneous committee switcher for a single account.
- Replacing an appointment closes the overlapping term at the new start boundary. **End term** ends current access or cancels a future term. Expired appointments do not restore previous permissions. Current authority is checked on protected requests, including already-open sessions.
- Historical reviewer identities, decisions and event records remain attached to their original actors. A newly authorized convener can review pending work for the committee.
- Original affiliations migrated without dates remain undated until the administrator assigns terms. Newly invited members initially have membership in the named committee. Use the term editor for annual membership, renewal or transfer.
- Committee calendars show public institute events across committees. Private proposals, participants, documents and committee performance remain scoped. Public visibility in another committee’s calendar grants no management rights.

## Institute administrator

| View | What you can do |
| --- | --- |
| Overview | Follow active committees, completed, upcoming and current-day events, pending requests, conflicts, approved budgets, expenditure and distinct verified participants. Open the corresponding view from a card. Check recent review activity and upcoming events. |
| Events & Approvals | Search and filter by status, committee, category, academic year and date range. Review priority requests, compare booking requests and open the shared event tabs. Approve and publish, return with comments or reject with a reason. Cancel eligible events with confirmation. |
| Calendar | Switch between month and week. Filter by committee, venue and category. Confirmed events appear by default. Optionally include labeled pending requests. Select a listing to view the event. |
| Committees | Search, filter, create, edit, activate or deactivate committees. Inspect each committee’s Overview, Members, Faculty Appointments, Events and Performance tabs. Review contact details, update posts and manage terms. Complete or cancel live events before deactivation. |
| Venues | Search by name, location or facilities. Filter by capacity, date and availability. Create and edit venues, record suitable categories and accessibility, view requests and reservation history, or deactivate a venue to block new approvals. Deactivation preserves existing reservations. |
| Documents | Browse Institute Documents → committee → event → category. Search names and files. Inspect dates, counts, status and versions. Preview or download authorized records from the shared repository. |
| Budget | Compare approved budgets with spending, pending claims, remaining funds and utilization. Open a committee for individual events and receipts. Compare categories and monthly spending. |
| Analytics | Filter by year, dates, committee and category. Review conducted events, registrations, attendance, ratings, completion and venue use. Inspect grouped bars, category donut, monthly trend, rating distribution, expected versus actual attendance and approval stages. |
| Notifications | Read account-specific messages about proposals and other workflow updates. |

### Resolving venue conflicts

**Compare requests** shows the events, organizers, dates, capacity, expected attendance, institute submission times, statuses and alternatives. The administrator can leave requests pending, review one for publication or request a change with suggested dates and venues. Suggestions go to the convener and do not move or confirm a reservation.

Only publication confirms a venue. Competing pending proposals remain possible. A confirmed conflict blocks the second approval even when two tabs send approval requests at nearly the same time. Cancelling a published event releases its reservation and invalidates affected registrations and tickets. Confirmed overlaps in different venues require explicit schedule acknowledgement.

## Committee member

- **Overview** shows counts, upcoming and pending events, recent activity, notifications and a profile prompt when details are missing.
- **Events** contains search, status and category filters and the New Proposal action. Enter title, category, description, event date, venue, seat limit, expected attendance, accessibility, complexity, budget and registration mode. Select a maximum team size of 2–20 for team registration. Map one or more PO1–PO12 outcomes. Attach a PDF or DOCX if applicable.
- **Check availability** before saving. The system ranks eligible alternatives by unused seats. A saved draft creates the event folder and a versioned Word proposal. The author can inspect it, edit it and submit it. A committee peer can read the record without taking ownership of the draft.
- Follow reviewer comments. Use **Edit and Resubmit Proposal** for returned work. A rejected proposal can be revised into a draft. Check the current status after any interruption.
- **Calendar** distinguishes the committee’s events from published events elsewhere in the institute. **Documents** and **Team** are shared with the convener. **Tools** provides the four independent planning and analysis interfaces below. **Notifications** lists changes relevant to the account.

## Committee convener

The convener shares the committee’s events, files, directory and planning tools. The overview adds review queues, proposals awaiting the institute, budget utilization, expenditure, average feedback and recent approval activity.

- Review submitted proposals in Events. **Approve & Forward to Institute Admin** sends the proposal for final review. **Request Changes** requires comments for the author. **Edit Proposal** creates a new revision. More actions includes priority forwarding and cancellation where applicable.
- When the institute returns a proposal, review its comments, revise it or route it back to the author. Forward the corrected proposal again. Priority changes queue ordering and does not bypass venue checks.
- Start check-in when the approved window opens. Both the convener and current committee members can verify tickets. The convener explicitly completes the event. No individual assignment is required.
- Use **Committee Performance Indicators** to compare completed events, expected attendance, registrations, verified attendance, feedback and monthly trends. **Budget Monitoring and Analysis** shows proposed and approved budgets, event spending, remaining funds, utilization, categories and trends.
- Manage feedback, reports and certificate release with committee members. Review and resolve complaints for accessible events.

## Shared event workspace

The header summarizes the event, organizing committee, schedule, venue, status, seats, budget and approval progress. Available actions and tabs depend on role and state. A draft does not expose check-in or certificate release.

| Tab | Records and controls |
| --- | --- |
| Proposal | Description, author, type, capacity, registration mode, accessibility, complexity, outcomes, current revision, attachments and reviewer comments. |
| Registrations & Attendance | Registered individuals, team participants and team count, waitlist, status filters, participant search, verified attendance and percentage. During check-in, committee users can enter a code or scan a QR photo. Duplicates are recorded and excluded from totals. |
| Feedback | Create a private draft and publish a rating question. Track responses, average, distribution, topics and suggestions. Only checked-in students can submit, once per event with consent. |
| Documents | Access proposal revisions, supporting documents, approvals, event reports, financial documents and certificate-related uploads. Upload from the committee folder. The institute can review submitted evidence. |
| Budget & Expenses | Track proposed, approved, pending, spent and remaining amounts. Upload receipts and submit vendor, category and amount. The administrator must approve the receipt before approving an expense. A receipt cannot be reused. |
| Certificates | Review verified attendees, feedback completions and issued counts. Preview the default PDF or a landscape JPEG/PNG template with name placement. Final release creates awards for eligible students. Later feedback can unlock additional awards. |
| Reports & Analysis | Run planning assessments, inspect historical model results, analyze feedback and generate completed-event reports. Download snapshots for review. The administrator can review eligible independently generated results. |
| History | Read status changes, reviewer decisions and comments, proposal revisions and audit activity in chronological order with recent entries first. |

### Files, money and dates

- Event folders are views over shared database records. Renaming an event preserves its identity and document history. Files support PDF, DOCX, JPEG and PNG up to 4 MB. PDF and Word previews extract text with limits. Scanned PDFs may require downloading. Uploaded evidence images are normalized to JPEG. Retain source originals separately.
- Approval authorizes the event’s proposed budget in whole rupees. Actual spending includes approved expenses only. Remaining approved funds equal approved budget minus approved expenditure. Pending claims appear separately. These totals do not represent annual committee allocations. Monthly spending uses the recording month of approved expenses.
- New events reserve the whole date in IST. Registration closes at midnight entering that date. Legacy scheduled events retain exact setup, event and teardown times until deliberately rescheduled. Academic year is recorded when available. Missing historical years are labeled unspecified.
- Reports are snapshots. Generate a new report after later evidence, feedback or expenses. An older approval applies to the older snapshot.

## Four independent tools

| Tool | Inputs and interpretation |
| --- | --- |
| Event Success Predictor | Enter event format, category, attendance, capacity, duration, budget, complexity, publicity, promotion channels and days, experience, organizer count and collaboration. The classifier uses comparable historical features only. Separate rules explain planning strengths, risks and improvements. |
| Event Feedback Analyzer | Select a completed committee event or provide a UTF-8 CSV up to 500 KB with columns `rating,comment`. Ratings must be integers 1–5. Analyze counts, average, distribution, likely strengths, complaints and recommendations. Download JSON. CSV analysis does not add feedback to an event. |
| Venue Availability and Capacity Finder | Enter a date, category, attendance, optional preferred venue, facilities and accessibility requirements. Check registered venues and confirmed reservations. The institute administrator also has this finder under Venues. |
| Workforce Predictor | Enter category, attendance, registration format, complexity, duration, venues, activities and responsibilities. Estimate organizers, volunteers and distribution across activities. It never assigns people or tracks availability. |

An existing event can prefill relevant inputs. Enter estimates the event record does not contain. The nearest-neighbor model uses log-transformed expected attendance and budget per attendee plus complexity. It requires at least ten eligible completed events in the institute, at least three outcomes in each class and at least three ratings per training event. Success means at least 80% of expected attendance and average feedback of at least 4/5. Five-neighbor support is not a calibrated probability. Insufficient history produces no prediction.

Sentiment is derived from ratings. Ratings 4–5 are positive, 3 neutral and 1–2 negative. English keywords identify topics. A mention in a low-rated response is a possible issue requiring human review. Integrity is a separate rule-based assessment. No workflow requires a staffing assignment.

## Student

1. Activate an invitation and sign in. Use **Profile** to set the certificate display name. Use **Notifications** to configure interests and publication notifications. Overview highlights upcoming events, participation counts and account activity.
2. Browse published events, filter by category, inspect the calendar and venues, then register before the event starts. A full event offers a waitlist. Cancelling a confirmed place before closing promotes the earliest queued participant.
3. In **My Teams**, a confirmed student can create a team for eligible events and invite confirmed peers by email. Each participant needs a seat and must accept their invitation. Joining declines competing invitations for that event. A captain’s cancellation disbands the team while other participants retain their seats. Individual events do not allow teams.
4. Open **My Tickets** and issue or save the QR ticket. Issuing another code invalidates the previous one. Team-only tickets require at least two accepted teammates. Present the newest ticket for verification.
5. Submit feedback after verified check-in when the committee has published its form. Submit a complaint and track responses in **Complaint Box**. Open **Certificates** for eligible completed events.
6. A personal certificate requires completion, verified attendance, submitted feedback and committee release. Another student’s submission cannot unlock it. The downloaded PDF contains the recipient name and certificate identifier.

## Multi-user walkthrough

The [automated handoff test](../tests/test_workflow.py) uses eight active participants in this scenario. The names below are isolated test identities, not development credentials.

| Test identity | Responsibility |
| --- | --- |
| `admin` | One institute administrator invites two more members, reviews a forwarded event and publishes it. |
| `member`, `peer` | Two members in Arts share the same event. The author submits it. The peer cannot revise the author’s draft but can publish feedback, scan tickets and release certificates. |
| `chair` | Arts convener forwards the event, opens check-in and completes it. |
| `sportsmember`, `other` | A member and convener in Sports manage their own proposal. They see the public Arts calendar entry without access to its private records or scanner. |
| `a`, `b` | Two students register, form a team, obtain separate tickets, check in and submit feedback at different times. Each receives an independent certificate. |

Run just this scenario from the repository root.

```powershell
.venv\Scripts\python.exe -m unittest tests.test_workflow.Workflow.test_four_role_multi_user_handoff -v
```

The [full test inventory](update_v3.md#test-inventory) covers separate browser sessions, competing requests for the same venue, last-seat concurrency, unauthorized access, committee transfers, academic-year turnover, reporting, documents and migration.
