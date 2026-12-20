# Eventify++ V4 scheduling

## Portal walkthrough

1. In **Venues**, an institute administrator creates a room with its seat limit, accessibility, accepted categories and comma-separated facilities. Open **View Venue** to block a time range for maintenance. The reason is admin-only. Release the block after maintenance. Deactivation prevents new bookings and preserves existing agreements.
2. In **Events**, a committee member or convenor opens **New proposal**. Enter the IST start date, both times, a different end date for overnight events, setup and cleanup minutes and any required facilities. Review the occupied interval and registration cutoff. Choose PO mappings and optionally attach a document.
3. **Check availability** reports reasons and competing requests. Choosing an alternative updates the form. Saving creates a draft or revision with a Word document. Only authorized staff can revise. A legacy whole-day proposal keeps its recorded interval unless staff explicitly change the schedule in a revision. Existing published events require cancellation and a new proposal to move.
4. A convenor reviews the proposal and schedule history, can edit before forwarding and can return it with comments. The institute administrator compares forwarded requests in **Events & Approvals**. Pending proposals have no reservation. Approve one, leave others pending or use **Request Changes** with a reason and an optional venue and four IST timestamps. The older date and venue suggestions remain supported. The convenor can apply a suggestion in the editor. Saving rechecks availability and forwarding requires a new review.
5. The admin calendar shows occupancy from setup through cleanup. Choose day or week and include pending proposals to compare them with confirmed bookings and blocks. Public calendars display the actual event interval. Students see event times, venue and registration cutoff. Existing QR, consent and waitlist flows remain in their portals.

## Scheduling rules

All API times are Unix seconds. Browser scheduling inputs use IST (UTC+05:30) regardless of the device time zone. The ordered interval is setup ≤ start < end ≤ teardown. Proposals must start in the future with at most 14 days of occupancy and teardown within 730 days. Bookings and maintenance use half-open intervals. Touching endpoints are allowed. Campus warnings use actual event times and require acknowledgement during approval. An acknowledgement cannot override room conflicts.

The venue must be active in the same institute, meet capacity and accessibility needs, permit the event category and explicitly list each required facility. Comma-separated tags ignore case and surrounding whitespace. An empty category list allows all categories. Unknown facilities fail the check.

Only feasible rooms are ranked. Same-time alternatives exclude the chosen room and use spare seats then venue ID. Later slots prefer the requested room, then smaller spare capacity, less displacement and venue ID. Up to three slots per room and six total are returned at 30-minute offsets over the next seven days, keeping buffers and duration intact. Default search hours are continuous. Set EVENTIFY_SLOT_HOURS before startup to restrict suggested occupancy per institute, for example `{"north":[8,18]}` uses 08:00 through 18:00 IST for north. Manual booking rules remain unchanged.

## API and storage

- POST /availability and /venues/check report issues, typed conflicts, pending warnings, the requested interval, alternatives, slots and next steps. The short check defaults missing buffers to the event boundaries. POST /member/venues accepts date-only or timed searches and retains the room report format.
- POST /events and /events/{id}/revise accept required_facilities as an array of strings and setup_start_at, start_at, end_at and teardown_end_at. Legacy event_date is mutually exclusive with precise timestamps. New revision schedules are stored with audit entries. Historical files and hashes stay intact.
- POST /events/{id}/state accepts a suggestion containing venue_id and the four timestamps for admin_changes_requested. The proposal version is checked in the write transaction. Approval rechecks conflicts and commits the reservation, budget, status transitions, notifications and audit together.
- POST /venues/{id}/blocks accepts start_at, end_at and reason. POST /venues/{id}/blocks/{block_id}/release deactivates it. Only institute admins can manage their own institute's blocks.

## Upgrade and recovery

Schema 9 includes the version 7 scheduling upgrade for fresh and supported earlier databases. It repairs overlap triggers, adds schedule metadata, block and suggestion tables and query indexes. It refuses overlapping rows or broken foreign keys. Resolve reported records with their owner before retrying. Never edit the version flag to bypass checks.

Stop writes and capture matching code and a fresh SQLite backup before deployment. Verify a restore with integrity_check and foreign_key_check. Point EVENTIFY_DB_URL at the intended file before running `python -m backend.migrate`. The server also migrates on startup. For rollback, stop the service, preserve the failed file and sidecars and restore the matching earlier code and database in a separate location. Reconcile any intervening writes before reopening.

Use a dedicated test URL and Python 3.13 with requirements-lock.txt installed. Run `python -m unittest discover`, `python -m tests.browser` and `python -m tests.admin_browser`. The latter two use Playwright and Chrome with synthetic accounts. The four-role browser workflow runs with a Los Angeles browser timezone to check IST conversion.
