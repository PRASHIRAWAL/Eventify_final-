# Server permission matrix

| Operation | Student | Member | Convenor | Institute admin |
|---|---|---|---|---|
| Public calendar | Institute | Institute | Institute | Institute |
| Register, consent, tickets, personal feedback | Own | — | — | — |
| Draft or revise proposal | — | Own | Own or authorized review | — |
| Forward or return to author | — | — | Current committee | — |
| Return suggestion, approve or reject | — | — | — | Forwarded records |
| Readiness and saved snapshots | — | Committee | Committee | Visible institute events |
| Attendance, feedback forms and expenses | — | Committee | Committee | Review |
| Start and complete | — | — | Current committee | — |
| Generate integrity audit and report | — | Completed | Completed | — |
| Review audit | — | — | — | Independent, current evidence |
| Appointments, rooms and maintenance | — | — | — | Institute |
| Analytics | — | Committee | Committee | Institute |
| Handover | — | Draft own, read published | Review other author, read published | Published only |
| Certificate | Own award | Committee workflow | Committee workflow | Authorized review |

Every authenticated request checks the active user and session. Staff scope follows the current unsuperseded inclusive appointment, not the original user row. A reassigned or expired person cannot use their old committee role. A handover draft is visible to its author and a compatible current convenor while the author appointment remains current. Undated legacy appointments may coexist with dated ones. Published summaries survive rollover. Current staff retain existing same-committee event permissions. A template never grants new document permissions. Admin analytics use events already visible to that administrator. Legacy role constants and archived assignments confer no login or navigation rights.
