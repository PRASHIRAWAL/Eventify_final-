# HTTP API

[Generated OpenAPI](openapi.json) contains input models, fields and constraints. Some output objects are dynamically assembled. Browser sessions use POST /session and the HttpOnly cookie associated with X-Eventify-Session. API clients may use the bearer token from POST /login. Send JSON and keep credentials out of URLs. See [permissions](permissions.md).

* GET /dashboard accepts optional event_limit (1–100) and event_offset. Default behavior preserves full portal data. event_total counts visible events.
* POST /readiness/preview accepts a Proposal. GET /events/{eid}/readiness returns current checks, coverage, blockers, recommendation, version, fingerprint and history. POST with `{"version":3}` to save the matching event version.
* POST /events/{eid}/integrity-audit accepts the completed event version. GET lists snapshots. GET /events/{eid}/integrity-audit/{rid} returns source, result and stale status. POST its /review child with version, fingerprint and decision approved or rejected. POST /events/{eid}/integrity retains the old planning score.
* GET /analytics/institute and GET /analytics/committee/{cid} accept academic_year, category, status, venue, start, end, offset and limit. The institute route also accepts committee. Totals cover the filtered cohort. Only the event list is paged. Missing rates are null.
* POST /committees/{cid}/handover accepts summary, risks, lessons, optional template_event_id and report_ids. GET lists visible records. POST /handover/{hid}/review accepts version and decision published or returned.
* [Scheduling](scheduling_v4.md) covers proposal, maintenance, timed suggestion and transition payloads.

Failures include 401 for authentication, 403 for denied access, 404 for unavailable records, 409 for conflicts, 413 for body size, 415 for media type, 422 for invalid data, 429 for throttling and 503 for unhealthy schema checks.

| Method | Path | Handler |
|---|---|---|
| GET | `/` | Home |
| GET | `/activate` | Activation Page |
| POST | `/activate` | Activate |
| GET | `/analytics/committee/{cid}` | Committee |
| GET | `/analytics/institute` | Institute |
| POST | `/appointments` | Appoint |
| POST | `/appointments/{tid}/end` | End Term |
| POST | `/availability` | Availability |
| POST | `/committees` | Create |
| POST | `/committees/{cid}` | Update |
| GET | `/committees/{cid}/handover` | Archive |
| POST | `/committees/{cid}/handover` | Draft |
| GET | `/committees/{cid}/members` | Members |
| POST | `/committees/{cid}/members/{tid}` | Change Post |
| GET | `/dashboard` | Dashboard |
| GET | `/dashboard/{session_key}` | Dashboard Page |
| POST | `/events` | Create |
| POST | `/events/{eid}/cancel` | Cancel |
| GET | `/events/{eid}/certificate` | Download Certificate |
| POST | `/events/{eid}/certificate-preview` | Certificate Preview |
| POST | `/events/{eid}/certificates` | Release Certificates |
| POST | `/events/{eid}/complaints` | Complain |
| POST | `/events/{eid}/complaints/{cid}` | Resolve |
| POST | `/events/{eid}/documents` | Upload |
| GET | `/events/{eid}/documents/{did}` | Download |
| GET | `/events/{eid}/documents/{did}/preview` | Preview |
| POST | `/events/{eid}/expenses` | Expense |
| POST | `/events/{eid}/feedback` | Respond |
| POST | `/events/{eid}/feedback-analysis` | Feedback Analysis |
| POST | `/events/{eid}/files` | Upload File |
| POST | `/events/{eid}/form` | Publish |
| POST | `/events/{eid}/integrity` | Integrity |
| GET | `/events/{eid}/integrity-audit` | Audits |
| POST | `/events/{eid}/integrity-audit` | Generate |
| GET | `/events/{eid}/integrity-audit/{rid}` | Detail |
| POST | `/events/{eid}/integrity-audit/{rid}/review` | Review |
| GET | `/events/{eid}/readiness` | Current |
| POST | `/events/{eid}/readiness` | Record Readiness |
| POST | `/events/{eid}/register` | Register |
| POST | `/events/{eid}/report` | Report |
| POST | `/events/{eid}/review/{kind}/{rid}` | Review |
| POST | `/events/{eid}/revise` | Revise |
| POST | `/events/{eid}/scan` | Scan |
| POST | `/events/{eid}/scan-photo` | Scan Photo |
| POST | `/events/{eid}/state` | Change |
| POST | `/events/{eid}/success-prediction` | Predict |
| POST | `/events/{eid}/teams` | Create Team |
| POST | `/events/{eid}/teams/{tid}/invite` | Invite |
| POST | `/events/{eid}/teams/{tid}/join` | Join |
| POST | `/events/{eid}/ticket` | Ticket |
| POST | `/handover/{hid}/review` | Review |
| GET | `/health` | Health |
| POST | `/invite` | Invite |
| GET | `/login` | Login Page |
| POST | `/login` | Login |
| GET | `/logo.png` | Logo |
| POST | `/logout` | Logout |
| POST | `/member/feedback` | Feedback |
| POST | `/member/profile` | Update Profile |
| POST | `/member/success` | Success |
| POST | `/member/venues` | Venues |
| POST | `/member/workforce` | Workforce |
| POST | `/readiness/preview` | Preview |
| GET | `/ready` | Ready |
| POST | `/session` | Browser Login |
| POST | `/student/preferences` | Set Preferences |
| GET | `/style.css` | Style |
| POST | `/venues` | Create Venue |
| POST | `/venues/check` | Quick Check |
| POST | `/venues/{vid}` | Update Venue |
| POST | `/venues/{vid}/blocks` | Block Venue |
| POST | `/venues/{vid}/blocks/{bid}/release` | Release Block |
| GET | `/{name}.js` | Script |
