> Historical document. See [V4 release notes](update_v4.md) for the active system.

# Eventify — V2 workflow upgrade

Based on the supplied `feature/eventify-update-v1` source. The existing landing page, dashboard layout, CSS, fonts, logo, session architecture and FastAPI/SQLModel stack are retained. Existing dashboard JavaScript has new controls connected to live APIs.

## Dashboard navigation

The sidebar opens independent views. The URL records the selected view, event or tool so browser refresh, Back and Forward restore the destination. Overview shows summaries and recent activity. Calendar lists institute-wide public events while event management and document access follow backend permissions.

| Portal | Where to start |
| --- | --- |
| Institute administrator | Use Committees > Add a venue before the first proposal. Review forwarded proposals in Events & Approvals. Budget and Analytics compare stored committee records. |
| Committee member | Open Events > New proposal. Choose at least one PO and optionally PSO1 through PSO3. Save the draft, review the Word file and submit to the convener. Use Team to record availability. |
| Committee convener | Open Events to request changes, edit a returned proposal or approve and forward it. Tools includes performance and budget analysis. |
| Student | Discover published events in Events, then use My Tickets, My Teams and Certificates. Set interests in Notifications and the certificate name in Profile. |

Committee Tools includes success prediction, feedback analysis, venue search and workforce recommendations. Only conveners assign staff. Documents groups files by event and, for administrators, by committee. PDF and Word previews show up to 20,000 characters of text, limited to the first five pages for PDFs. Download the original for full formatting.

### Known limitations

- PSO1 to PSO3 are generic labels pending programme-specific definitions.
- An accessible venue request requires a venue marked accessible. If none qualifies, the save error can display raw validation JSON. Administrators can add venues, but cannot edit existing venue records in this interface.
- Local development accounts, database files and backups are excluded. Follow the README to provision accounts.

## What's changed

- **Student:** institute calendar and category filter, persistent notification preferences, certificate display name, published-event notifications, team membership and per-event registration mode (individual, team, or either), downloadable QR image, verified attendance and feedback status, and PDF certificate download.
- **Committee member:** existing proposal workflow retained; upload supplementary PDF/DOCX in event folders, view real team roster and assignments, quick venue search, attendance roster, success prediction, feedback analysis, and certificate release.
- **Convener:** all member tools plus administration revision queue, edit and resubmit an institute-returned proposal or return it to a member. Existing staffing and report tools are retained.
- **Institute administrator:** forwarded proposals only, explicit return-to-convener action, overlap warning, hard block on room conflict, explicit acknowledgement for simultaneous events at different venues, committee/event document folders, registration, attendance, budget and feedback metrics.
- **Calendar:** safe, institution-wide event summaries for all roles; does not grant access to another committee's private proposals, documents, attendance, or tools.

## Rules and decisions

- Publication atomically reserves the room and authorizes the proposed budget. Same room and buffered time conflicts are blocked. Different rooms can host overlapping events when the administrator explicitly acknowledges the overlap.
- New dashboard proposals default to individual registration. Legacy events retain the existing flexible `open` mode. Team-only events require at least two confirmed and accepted teammates to issue or scan tickets. Team limits are between 2 and 20. Each team member reserves a seat individually.
- Registration and team modification close at event start. Feedback is restricted to checked-in students and only one response per event/account. It may be submitted after check-in, including during the event.
- The student may enter their certificate display name in Profile. Certificates are available only after a completed event, verified check-in, one submitted feedback response and certificate release. Release requires a published feedback form. Use Eventify's default PDF or upload a landscape JPEG/PNG background (up to 4 MB), specifying the vertical name position. Release is one-time; recipient name and certificate ID are fixed when unlocked. No public certificate verification service or QR verification link is implemented yet.
- Notification preferences affect future publication notices only. Registration, review, feedback and certificate notices are transactional and still delivered in-app. No email, SMS, or push service is configured.
- Committee analytics use actual stored registrations, verified check-ins, approved and pending expenses, and consented ratings. Expenses for cancelled, previously published events remain in totals. Budget figures are event-level authorized amounts rather than annual institutional allocations.
- Feedback analysis uses rating categories and keyword counts for mentioned topics. It is not trained text sentiment analysis, and mentions are not automatically complaints.
- Event success prediction is a five-nearest-neighbor classifier fitted to completed events from the same institute. It uses planned attendance/capacity, complexity, log budget per expected attendee and log event duration, and defines success as at least 80% of attendance target plus mean rating at least 4/5. Events require at least 3 responses to supply a training label. Predictions require 10 eligible records with at least three labels per class; otherwise no estimate is returned. Neighbor support is not a calibrated probability. Internal leave-one-out accuracy is not independent validation. Existing unverified pickle assets are retained but not loaded. Use the original separate integrity score to identify planning gaps when training history is insufficient.
- Existing read-only zonal/main roles are retained for compatibility. Staff authentication, institution and committee boundaries, transaction and version controls remain in place.

## Install/update

The source archive intentionally excludes local databases, virtual environments, Git internals, cache files and logs. Keep your original database and back it up before migrating. The supplied branch uses `eventify-v2.db` by default; the filename is unchanged and SQL schema version becomes **3**. Existing schema v1/v2 databases are upgraded in place; older unversioned database files are still not imported.

From the project root and your existing Python 3.10 environment on Windows:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m backend.migrate
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

For a fresh setup, follow README's virtual-environment and admin seed instructions. No default password is added. Use the same EVENTIFY_DB_URL when migrating, creating accounts, and running the server. Do not overwrite the original database with a test database.

## Verification

Run `python -m unittest discover -s tests -v` and `python -m tests.browser` after installing the requirements. See README for browser setup. API tests include the original proposal, authorization, capacity-race, cancellation, check-in, expense and reporting workflow plus institute returns, settings, publication notices, cross-committee calendar permissions, certificate PDF, attendance gating, document permissions, team-only restrictions, overlap warning, trained and insufficient-data prediction, and schema v2 migration. Tests use isolated synthetic databases.

The Windows development run passed all 17 API tests, the JavaScript syntax check and the headless Chrome workflow. Browser checks covered every sidebar destination at 375 and 1280 pixels, history navigation, proposal editing and publication, document previews, all four tools, registration, ticket check-in, feedback and certificate download. The API suite also exercised QR photo decoding. Physical camera scanning and production load testing remain unverified.

## Before pilot

Install the pinned requirements in a clean virtual environment; verify real-camera scans, the full dashboard flows and a printed certificate using a second device. Provision actual venue data, committee rosters, accounts and historical observations. Agree on a certificate background and outcome definition before treating prediction quality as validated. Set HTTPS, rate limits, backup and retention policies; no real participant data was imported or modified in this upgrade.
