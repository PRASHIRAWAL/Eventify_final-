# V4 algorithms and limits

## Common scoring

Ruleset 1 uses illustrative, unvalidated weights. Obtain owner review and change the version before changing policy. Each applicable test has a boolean or unknown value, a reason, a correction, a mandatory flag and evidence reference. Tests divide each factor’s points equally. Only true earns points. Unknown evidence lowers coverage and earns no credit. Omit inapplicable checks before dividing. Factor scores round to two decimals. Score = 100 × earned / applicable maximum. Coverage = 100 × known checks / applicable checks. Empty denominators return null. Missing mandatory evidence blocks the applicable transition independently of score.

## Readiness

| Factor | Points | Evidence |
|---|---:|---|
| Documentation | 25 | Required fields, PO codes, latest generated proposal and any linked attachment digests after preview |
| Venue | 25 | Ordered setup, start, end and teardown, feasibility, competing requests, matching reservation during execution |
| Budget | 20 | Valid planned totals, approval only during execution |
| Institution | 15 | Active committee with current staff and required stage history |
| Operations | 15 | Seats, registration mode and a description of at least 20 characters |

Description length and pending competition are advisory. An optional attachment, future registrations and historical outcome data are unnecessary for submission. Zero budgets are valid. Credentials, authority and version are independent preconditions. At least 85 is ready, 60 to below 85 needs improvement, below 60 is not ready. Mandatory blockers take precedence. Final approval rechecks the proposal and validates the resulting execution state before committing. No score alone authorizes a write.

## Completed-event integrity

Attendance and finance carry 25 points each, documentation 20, execution, feedback and traceability 10 each. The priority is reconciliation of seats and spending. Mandatory failures flag high severity for a human reviewer. Scores do not determine student certificates or establish misconduct.

* Match checked-in registrations with distinct nonduplicate entry scans. Compare mismatched registrations, repeated entries, capacity and expected attendance. Count duplicate attempts separately.
* Approved claims reduce the remaining approved budget. Pending and rejected totals are separate. Each approved claim needs a unique same-event approved receipt with a matching digest. Approval records no bank settlement.
* Check the latest proposal and linked files, PO codes, stored file bytes, matching booking, completion and traceable status changes. No category-specific annex policy is assumed. Empty optional documents incur no penalty. Actual execution duration remains unknown.
* Feedback counts valid unique respondents among verified attendees and reports a 1–5 distribution. Under 30% coverage prompts an advisory. No responses indicate insufficient evidence. Open and resolved complaints remain separate.
* Evidence is canonical compact JSON with sorted keys, stable row IDs and SHA-256 fingerprints. Stored normalized bytes are hashed. Review binds to run ID, event version and current evidence. Changes mark previous results stale without changing decisions. Review actions do not invalidate themselves. Hash consistency does not establish real-world truth.

## Institutional performance

IST date filters include the first midnight and exclude the last. Event selection uses start time and recorded academic year. Missing years stay Unspecified. Completion = completed / (completed + cancelled). Pending reviews are outside this denominator. Filter to completed for historical outcomes. Expected totals and variance use the selected cohort.

Verified visits count distinct checked-in people with nonduplicate entry scans per event. Unique people use a union across events. Conversion = verified visits / (confirmed + checked-in). Queues and cancellations remain separate. Feedback is response-weighted among verified attendees. English keywords count at most once per response and topic. PO mapping counts do not measure learning attainment.

Budget utilization = sum of approved claims / sum of authorized budgets. Pending amounts are separate and unapproved budgets excluded. Zero denominators return null. Confirmed buffered intervals clip to the selected range, including boundary crossings. Configured operating hours and both bounds are necessary for a utilization percentage. Divide occupied operating seconds by possible operating seconds less active blocks. Released maintenance and past operating hours cannot be reconstructed. Report legacy day counts separately. Upcoming conflicts count recommended future events blocked by reservations or maintenance.

Turnaround uses UTC elapsed hours in the last submitted cycle reaching approval. Mean, median and counts cover submit to recommendation, recommendation to approval and total. Return counts include earlier cycles.

## Predictions and tools

Both KNN routes share feature extraction and training selection. Eligible samples are completed events in active committees of the same institute, with positive expected attendance, nonnegative planned budget and at least three ratings. Targeted inference excludes the target and records scheduled to end after the target start. Success requires recorded attendance at least 80% of expected and mean rating at least four. Require ten records and at least three of each outcome. Otherwise refuse a trained estimate.

Inputs are log(1 + expected attendance), complexity and log(1 + budget per expected attendee). Sum squared differences scaled by training ranges, using one for zero ranges. Five nearest records vote. Leave-one-out validation recomputes ranges within each fold. Report observed accuracy only for that sample. Support is not a calibrated probability. No inferred legacy duration, target outcomes or pickle models enter prediction. Outreach, capacity and preparation recommendations are explicit planning rules. Sentiment uses ratings and English keyword rules identify possible themes. The workforce estimator never assigns people.

See [scheduling](scheduling_v4.md) for interval checks and ranking.
