# Database schema: SQLite 9 and PostgreSQL

```mermaid
erDiagram
    USER ||--o{ LOGIN : authenticates
    USER ||--o{ COMMITTEETERM : appointed
    COMMITTEE ||--o{ COMMITTEETERM : has
    COMMITTEE ||--o{ EVENT : proposes
    COMMITTEE ||--o{ HANDOVER : archives
    EVENT ||--o{ EVENTSTATUSHISTORY : transitions
    EVENT ||--o{ PROPOSALREVISION : versions
    EVENT ||--o{ EVENTDOCUMENT : stores
    PROPOSALREVISION }o--|| EVENTDOCUMENT : generated
    EVENT ||--o{ SCHEDULESUGGESTION : receives
    EVENT ||--o{ VENUERESERVATION : reserves
    VENUE ||--o{ VENUERESERVATION : hosts
    VENUE ||--o{ VENUEBLOCK : unavailable
    EVENT ||--|| BUDGET : plans
    EVENT ||--o{ EXPENSE : claims
    EXPENSE }o--|| EVENTDOCUMENT : receipt
    USER ||--o{ REGISTRATION : registers
    EVENT ||--o{ REGISTRATION : seats
    REGISTRATION ||--o{ CHECKIN : scans
    EVENT ||--o{ TEAM : groups
    TEAM ||--o{ TEAMMEMBER : consent
    EVENT ||--o| FEEDBACKFORM : surveys
    FEEDBACKFORM ||--o{ FEEDBACKRESPONSE : receives
    EVENT ||--o{ COMPLAINT : tracks
    EVENT ||--o| CERTIFICATERELEASE : releases
    CERTIFICATERELEASE ||--o{ CERTIFICATEAWARD : issues
    EVENT ||--o{ MODELRUN : evaluates
    EVENT ||--o{ AUDITLOG : traces
    USER ||--o{ ADMINISTRATIONLOG : acts
```

The full field definitions live in backend/models.py. Operational times are Unix seconds. Record timestamps are stored as naive UTC for compatibility. Year and date fields retain their historical values. One registration per student and event, one feedback per form and user, and one budget per event are database constraints. Schedule metadata and triggers arrived in SQLite schema 7, handovers in 8, and administrative logs in 9. The SQLite migration creates missing tables and explicitly adds legacy columns before checking integrity, repairing interval triggers and advancing the version. It does not backfill invented event durations, people, outcomes or reviews.

Versioned runs store a JSON source and result. Assessment triggers prevent ordinary changes to evaluation data or deletion, while a single independent review writes decision and reviewer fields. An event audit record timestamps the decision. WorkforceAssignment stays in the schema solely for historical preservation.

## PostgreSQL deployment schema

PostgreSQL uses the same SQLModel entities and relationships. Its committed migrations are separate numbered revisions under `backend/migrations/versions/`; revision 3 represents the V4 schema 9 contract. `EVENTIFY_DB_URL` selects a database, while hosted mode rejects implicit or explicit SQLite selection. The app runtime may use Neon’s transaction pooler; migrations use a direct URL when `EVENTIFY_MIGRATION_DB_URL` is configured.

PostgreSQL migrations serialize with a transaction-scoped advisory lock. The venue occupancy table combines confirmed reservations and active maintenance blocks under a GiST exclusion constraint on venue ID and overlapping half-open time ranges. Source-table triggers synchronize occupancy, so concurrent approvals cannot both confirm overlapping buffered intervals. Additional triggers protect immutable assessment snapshots, append-only audit logs and appointment overlap rules. Foreign keys, unique constraints and application row locks protect related registration, team and publication writes.

JSON-shaped assessment, audit, event and handover fields use PostgreSQL JSONB. Generated proposals, reports, receipts and certificates remain stored as database byte content, so they persist independently of Render’s ephemeral filesystem. The startup readiness check verifies migration revision, occupancy exclusion constraint and required triggers. The SQLite schema and migrations remain supported for local development and existing databases.

Do not point tests or migration rehearsal at an original or persistent demonstration database. Follow [DEPLOY.md](../DEPLOY.md) for fresh PostgreSQL initialization, explicit data transfer constraints and backups.

## committee

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| code | VARCHAR | True | — |
| name | VARCHAR | False | — |
| description | VARCHAR | False | — |
| category | VARCHAR | False | — |
| academic_year | VARCHAR | False | — |
| institute_id | VARCHAR | True | — |
| active | BOOLEAN | True | — |

## venue

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| name | VARCHAR | True | — |
| capacity | INTEGER | True | — |
| location | VARCHAR | True | — |
| facilities | VARCHAR | True | — |
| accessible | BOOLEAN | True | — |
| allowed_types | VARCHAR | True | — |
| institute_id | VARCHAR | True | — |
| active | BOOLEAN | True | — |

## user

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| email | VARCHAR | True | — |
| password_hash | VARCHAR | True | — |
| role | VARCHAR | True | — |
| institute_id | VARCHAR | True | — |
| committee_id | INTEGER | False | committee.id |
| active | BOOLEAN | True | — |
| full_name | VARCHAR | False | — |
| designation | VARCHAR | False | — |
| contact | VARCHAR | False | — |
| department | VARCHAR | False | — |
| skills | VARCHAR | True | — |
| preference | VARCHAR | True | — |
| available_from | INTEGER | True | — |
| available_to | INTEGER | True | — |
| updated_at | DATETIME | True | — |
| verified_at | DATETIME | False | — |
| reset_hash | VARCHAR | False | — |

## administrationlog

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| institute_id | VARCHAR | True | — |
| actor_id | INTEGER | True | user.id |
| action | VARCHAR | True | — |
| target_id | INTEGER | True | — |

## committeeterm

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| user_id | INTEGER | True | user.id |
| committee_id | INTEGER | True | committee.id |
| role | VARCHAR | True | — |
| academic_year | VARCHAR | False | — |
| starts | VARCHAR | False | — |
| ends | VARCHAR | False | — |
| designation | VARCHAR | False | — |
| appointed_by | INTEGER | False | user.id |
| superseded | BOOLEAN | True | — |
| changed_by | INTEGER | False | user.id |
| changed_at | DATETIME | False | — |

## event

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| public_id | VARCHAR | True | — |
| title | VARCHAR | True | — |
| description | VARCHAR | True | — |
| event_type | VARCHAR | True | — |
| committee_id | INTEGER | True | committee.id |
| created_by | INTEGER | True | user.id |
| event_date | VARCHAR | False | — |
| schedule_mode | VARCHAR | True | — |
| required_facilities | JSON | True | — |
| academic_year | VARCHAR | False | — |
| start_at | INTEGER | True | — |
| end_at | INTEGER | True | — |
| setup_start_at | INTEGER | True | — |
| teardown_end_at | INTEGER | True | — |
| venue_id | INTEGER | True | venue.id |
| capacity | INTEGER | True | — |
| expected_attendance | INTEGER | True | — |
| budget_limit | INTEGER | True | — |
| accessible | BOOLEAN | True | — |
| complexity | INTEGER | True | — |
| visibility | VARCHAR | True | — |
| registration_mode | VARCHAR | True | — |
| team_max_size | INTEGER | True | — |
| status | VARCHAR | True | — |
| version | INTEGER | True | — |
| updated_at | DATETIME | True | — |
| published_at | DATETIME | False | — |
| completed_at | DATETIME | False | — |

## login

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| user_id | INTEGER | True | user.id |
| digest | VARCHAR | True | — |
| expires | INTEGER | True | — |

## studentsettings

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| user_id | INTEGER | True | user.id |
| display_name | VARCHAR | True | — |
| interests | VARCHAR | True | — |
| event_notifications | BOOLEAN | True | — |

## venueblock

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| venue_id | INTEGER | True | venue.id |
| reason | VARCHAR | True | — |
| start_at | INTEGER | True | — |
| end_at | INTEGER | True | — |
| created_by | INTEGER | True | user.id |
| active | BOOLEAN | True | — |
| updated_at | DATETIME | True | — |

## auditlog

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| actor_id | INTEGER | True | user.id |
| request_id | VARCHAR | True | — |
| action | VARCHAR | True | — |
| result | VARCHAR | True | — |
| details | JSON | True | — |

## budget

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| planned | INTEGER | True | — |
| approved | INTEGER | False | — |
| approver | INTEGER | False | user.id |

## certificaterelease

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| released_by | INTEGER | True | user.id |
| template | BLOB | False | — |
| name_y | INTEGER | True | — |

## complaint

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| user_id | INTEGER | True | user.id |
| message | VARCHAR | True | — |
| status | VARCHAR | True | — |
| reviewer | INTEGER | False | user.id |
| response | VARCHAR | False | — |
| resolved_at | DATETIME | False | — |

## eventdocument

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| category | VARCHAR | False | — |
| event_id | INTEGER | True | event.id |
| kind | VARCHAR | True | — |
| filename | VARCHAR | True | — |
| version | INTEGER | True | — |
| digest | VARCHAR | True | — |
| uploaded_by | INTEGER | True | user.id |
| status | VARCHAR | True | — |
| content | BLOB | True | — |

## eventstatushistory

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| old_status | VARCHAR | True | — |
| new_status | VARCHAR | True | — |
| changed_by | INTEGER | True | user.id |
| note | VARCHAR | True | — |

## feedbackform

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| question | VARCHAR | True | — |
| published | BOOLEAN | True | — |

## handover

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| committee_id | INTEGER | True | committee.id |
| academic_year | VARCHAR | True | — |
| author_id | INTEGER | True | user.id |
| term_id | INTEGER | True | committeeterm.id |
| version | INTEGER | True | — |
| summary | VARCHAR | True | — |
| risks | VARCHAR | True | — |
| lessons | VARCHAR | True | — |
| finance | JSON | True | — |
| report_ids | JSON | True | — |
| template_event_id | INTEGER | False | event.id |
| template | JSON | True | — |
| status | VARCHAR | True | — |
| reviewer | INTEGER | False | user.id |
| reviewed_at | DATETIME | False | — |

## modelrun

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| created_by | INTEGER | True | user.id |
| model_name | VARCHAR | True | — |
| model_version | VARCHAR | True | — |
| result_source | VARCHAR | True | — |
| inputs | JSON | True | — |
| result | JSON | True | — |
| decision | VARCHAR | False | — |
| reviewer | INTEGER | False | user.id |

## notification

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| user_id | INTEGER | True | user.id |
| event_id | INTEGER | True | event.id |
| message | VARCHAR | True | — |

## schedulesuggestion

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| event_version | INTEGER | True | — |
| venue_id | INTEGER | True | venue.id |
| setup_start_at | INTEGER | True | — |
| start_at | INTEGER | True | — |
| end_at | INTEGER | True | — |
| teardown_end_at | INTEGER | True | — |
| note | VARCHAR | True | — |
| proposed_by | INTEGER | True | user.id |
| status | VARCHAR | True | — |

## team

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| name | VARCHAR | True | — |
| captain_id | INTEGER | True | user.id |

## venuereservation

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| venue_id | INTEGER | True | venue.id |
| start_at | INTEGER | True | — |
| end_at | INTEGER | True | — |
| status | VARCHAR | True | — |
| created_by | INTEGER | True | user.id |

## workforceassignment

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| user_id | INTEGER | True | user.id |
| task | VARCHAR | True | — |
| start_at | INTEGER | True | — |
| end_at | INTEGER | True | — |
| status | VARCHAR | True | — |
| approved_by | INTEGER | True | user.id |

## expense

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| vendor | VARCHAR | True | — |
| category | VARCHAR | True | — |
| amount | INTEGER | True | — |
| receipt_id | INTEGER | True | eventdocument.id |
| status | VARCHAR | True | — |
| approver | INTEGER | False | user.id |

## feedbackresponse

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| form_id | INTEGER | True | feedbackform.id |
| user_id | INTEGER | True | user.id |
| rating | INTEGER | True | — |
| comment | VARCHAR | True | — |

## proposalrevision

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| event_id | INTEGER | True | event.id |
| document_id | INTEGER | True | eventdocument.id |
| attachment_id | INTEGER | False | eventdocument.id |
| outcomes | VARCHAR | True | — |
| urgent | BOOLEAN | True | — |

## registration

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| public_id | VARCHAR | True | — |
| event_id | INTEGER | True | event.id |
| user_id | INTEGER | True | user.id |
| team_id | INTEGER | False | team.id |
| status | VARCHAR | True | — |
| qr_hash | VARCHAR | False | — |
| cancelled_at | DATETIME | False | — |

## teammember

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| team_id | INTEGER | True | team.id |
| user_id | INTEGER | True | user.id |
| status | VARCHAR | True | — |

## certificateaward

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| registration_id | INTEGER | True | registration.id |
| release_id | INTEGER | True | certificaterelease.id |
| code | VARCHAR | True | — |
| recipient_name | VARCHAR | True | — |

## checkin

| Field | Storage | Required | Reference |
|---|---|---|---|
| id | INTEGER | True | — |
| created_at | DATETIME | True | — |
| registration_id | INTEGER | True | registration.id |
| scanned_by | INTEGER | True | user.id |
| duplicate | BOOLEAN | True | — |
| device | VARCHAR | True | — |
| kind | VARCHAR | True | — |
