# Architecture

```mermaid
flowchart TD
    Browser[Four role portals] --> HTTP[FastAPI middleware and CSP]
    HTTP --> Auth[Session and current appointment]
    Auth --> Routes[Event and account routes]
    Routes --> Services[Assessment, analytics and continuity services]
    Services --> Rules[Pure scoring and allocation rules]
    Services --> DB[(SQLModel / SQLAlchemy database URL)]
    Routes --> DB
    DB --> Constraints[Foreign keys, overlap constraints and retention triggers]
    DB --> SQLite[(SQLite schema 9 for local use)]
    DB --> PostgreSQL[(PostgreSQL migrations for hosted use)]
```

Frontend scripts use shared DOM helpers and the current tab's session selector. The server filters the dashboard before rendering. Assessment and comparison queries are on demand. The application never loads the archived machine-learning binaries. The three advisory computations use the active database or the current form.

```mermaid
sequenceDiagram
    participant Member
    participant Convenor
    participant Institute
    participant API
    participant SQLite
    Member->>API: Preview and save proposal
    API->>SQLite: Save revision, documents, budget and snapshot
    Member->>API: Submit current version
    Convenor->>API: Review, edit or forward
    Institute->>API: Approve expected version
    API->>SQLite: BEGIN IMMEDIATE before authentication and reads
    API->>API: Check role, version, stage, readiness and room
    alt feasible
        API->>SQLite: Insert reservation and approve budget
        API->>SQLite: Approval, publication, execution snapshot, notices and audit
        API->>SQLite: Commit once
    else conflict
        API->>SQLite: Roll back uncommitted changes
        API-->>Institute: 409 or validation error
    end
    Convenor->>API: Complete and generate integrity audit
    Institute->>API: Review fingerprint and snapshot ID
```

A rejected write never publishes a partial event. SQLite serializes writers with `BEGIN IMMEDIATE` and a 15-second lock timeout. PostgreSQL request writes lock relevant event or venue rows, and a database exclusion constraint independently rejects overlapping venue occupancy. Migration runs use a transaction-scoped PostgreSQL advisory lock. Long-running reports and password hashing can slow concurrent requests. Reassess the transaction model under actual load before increasing deployment scale.
