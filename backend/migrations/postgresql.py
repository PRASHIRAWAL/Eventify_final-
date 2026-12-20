"""PostgreSQL migration coordinator.

Migrations run under one database transaction and a transaction-scoped advisory
lock. This is safe with both direct PostgreSQL connections and Neon PgBouncer's
transaction pooling mode.
"""

from importlib import import_module

from sqlalchemy import text

LOCK_KEY = 672184215901
SCHEMA_VERSION = 9
MIGRATION_VERSION = 3
MIGRATIONS = (
    "v0001_core_schema",
    "v0002_venue_integrity",
    "v0003_audit_and_appointment_guards",
)


def _has_unversioned_application_tables(conn):
    return bool(conn.execute(text("""
        SELECT EXISTS (
            SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname=current_schema() AND c.relkind='r'
              AND c.relname <> 'eventify_schema_version'
        )
    """)).scalar())


def migrate_postgresql(engine):
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:lock_key)"), {"lock_key": LOCK_KEY})
        if not conn.execute(text("SELECT to_regclass('eventify_schema_version')")).scalar():
            if _has_unversioned_application_tables(conn):
                raise RuntimeError("PostgreSQL has unversioned tables; back up and migrate them explicitly before startup")
            conn.exec_driver_sql("""
                CREATE TABLE eventify_schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
            """)
        rows = conn.exec_driver_sql("SELECT version FROM eventify_schema_version ORDER BY version").scalars().all()
        current = max(rows, default=0)
        if current > MIGRATION_VERSION:
            raise RuntimeError(f"Database migration version {current} is newer than this application")
        for revision, module_name in enumerate(MIGRATIONS, 1):
            if current >= revision:
                continue
            migration = import_module(f".versions.{module_name}", package=__package__)
            migration.upgrade(conn)
            conn.execute(text("INSERT INTO eventify_schema_version(version) VALUES (:version)"), {"version": revision})
        validate_postgresql(conn)


def _install_venue_exclusion(conn):
    conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS btree_gist")
    conn.exec_driver_sql("""
        CREATE TABLE venue_occupancy (
            id BIGSERIAL PRIMARY KEY,
            venue_id INTEGER NOT NULL REFERENCES venue(id),
            source_type TEXT NOT NULL CHECK (source_type IN ('reservation','maintenance')),
            source_id INTEGER NOT NULL,
            start_at BIGINT NOT NULL,
            end_at BIGINT NOT NULL,
            CHECK (start_at < end_at),
            CONSTRAINT venue_occupancy_source_unique UNIQUE (source_type, source_id),
            CONSTRAINT venue_occupancy_no_overlap EXCLUDE USING gist
                (venue_id WITH =, int8range(start_at, end_at, '[)') WITH &&)
        )
    """)
    conn.exec_driver_sql("""
        INSERT INTO venue_occupancy(venue_id,source_type,source_id,start_at,end_at)
        SELECT venue_id,'reservation',id,start_at,end_at FROM venuereservation WHERE status='confirmed'
        UNION ALL
        SELECT venue_id,'maintenance',id,start_at,end_at FROM venueblock WHERE active
    """)
    conn.exec_driver_sql("""
        CREATE FUNCTION eventify_sync_venue_occupancy() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE source_kind TEXT; row_id INTEGER; is_active BOOLEAN;
                target_venue INTEGER; interval_start BIGINT; interval_end BIGINT;
        BEGIN
            IF TG_TABLE_NAME='venuereservation' THEN source_kind := 'reservation';
            ELSE source_kind := 'maintenance'; END IF;
            IF TG_OP='DELETE' THEN
                DELETE FROM venue_occupancy WHERE source_type=source_kind AND source_id=OLD.id;
                RETURN OLD;
            END IF;
            IF TG_OP='UPDATE' AND OLD.id IS DISTINCT FROM NEW.id THEN
                DELETE FROM venue_occupancy WHERE source_type=source_kind AND source_id=OLD.id;
            END IF;
            row_id := NEW.id;
            target_venue := NEW.venue_id;
            interval_start := NEW.start_at;
            interval_end := NEW.end_at;
            IF source_kind='reservation' THEN is_active := NEW.status='confirmed';
            ELSE is_active := NEW.active; END IF;
            DELETE FROM venue_occupancy WHERE source_type=source_kind AND source_id=row_id;
            IF is_active THEN
                INSERT INTO venue_occupancy(venue_id,source_type,source_id,start_at,end_at)
                VALUES(target_venue,source_kind,row_id,interval_start,interval_end);
            END IF;
            RETURN NEW;
        END $$
    """)
    for table, name in (("venuereservation", "eventify_reservation_occupancy"), ("venueblock", "eventify_block_occupancy")):
        conn.exec_driver_sql(f"""
            CREATE TRIGGER {name} AFTER INSERT OR UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION eventify_sync_venue_occupancy()
        """)


def _install_audit_guards(conn):
    conn.exec_driver_sql("""
        CREATE FUNCTION eventify_guard_modelrun() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.model_name NOT IN ('readiness','integrity_audit') THEN
                IF TG_OP='DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
            END IF;
            IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Immutable assessment' USING ERRCODE='23000'; END IF;
            IF OLD.id IS DISTINCT FROM NEW.id
               OR OLD.event_id IS DISTINCT FROM NEW.event_id
               OR OLD.created_at IS DISTINCT FROM NEW.created_at
               OR OLD.created_by IS DISTINCT FROM NEW.created_by
               OR OLD.model_name IS DISTINCT FROM NEW.model_name
               OR OLD.model_version IS DISTINCT FROM NEW.model_version
               OR OLD.inputs IS DISTINCT FROM NEW.inputs
               OR OLD.result IS DISTINCT FROM NEW.result
               OR OLD.result_source IS DISTINCT FROM NEW.result_source
               OR OLD.decision IS NOT NULL
               OR OLD.model_name='readiness'
               OR NEW.reviewer IS NULL OR NEW.reviewer=OLD.created_by OR NEW.decision IS NULL
            THEN RAISE EXCEPTION 'Immutable assessment' USING ERRCODE='23000'; END IF;
            RETURN NEW;
        END $$
    """)
    conn.exec_driver_sql("CREATE TRIGGER eventify_modelrun_guard BEFORE UPDATE OR DELETE ON modelrun FOR EACH ROW EXECUTE FUNCTION eventify_guard_modelrun()")
    conn.exec_driver_sql("""
        CREATE FUNCTION eventify_retain_audit_log() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Append-only audit log' USING ERRCODE='23000'; END $$
    """)
    for table, name in (("auditlog", "eventify_auditlog_retain"), ("administrationlog", "eventify_administrationlog_retain")):
        conn.exec_driver_sql(f"CREATE TRIGGER {name} BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION eventify_retain_audit_log()")
    conn.exec_driver_sql("""
        CREATE FUNCTION eventify_guard_handover() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.status <> 'draft' THEN RAISE EXCEPTION 'Archived handover' USING ERRCODE='23000'; END IF;
            RETURN NEW;
        END $$
    """)
    conn.exec_driver_sql("CREATE TRIGGER eventify_handover_guard BEFORE UPDATE ON handover FOR EACH ROW EXECUTE FUNCTION eventify_guard_handover()")


def _install_appointment_guard(conn):
    conn.exec_driver_sql("""
        CREATE FUNCTION eventify_guard_committee_term() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM 1 FROM "user" WHERE id=NEW.user_id FOR UPDATE;
            PERFORM 1 FROM committee WHERE id=NEW.committee_id FOR UPDATE;
            IF EXISTS (
                SELECT 1 FROM committeeterm t
                WHERE t.id IS DISTINCT FROM NEW.id AND NOT t.superseded
                  AND (t.user_id=NEW.user_id OR
                       (NEW.role='committee_convenor' AND t.role='committee_convenor' AND t.committee_id=NEW.committee_id))
                  AND COALESCE(t.starts,'0001-01-01')::date <= COALESCE(NEW.ends,'9999-12-31')::date
                  AND COALESCE(NEW.starts,'0001-01-01')::date <= COALESCE(t.ends,'9999-12-31')::date
            ) THEN RAISE EXCEPTION 'Overlapping appointment' USING ERRCODE='23P01'; END IF;
            RETURN NEW;
        END $$
    """)
    conn.exec_driver_sql("CREATE TRIGGER eventify_committee_term_guard BEFORE INSERT OR UPDATE ON committeeterm FOR EACH ROW EXECUTE FUNCTION eventify_guard_committee_term()")


def _create_indexes(conn):
    statements = (
        "CREATE INDEX IF NOT EXISTS ix_registration_event_status_id ON registration(event_id,status,id)",
        "CREATE INDEX IF NOT EXISTS ix_team_member_team_status ON teammember(team_id,status)",
        "CREATE INDEX IF NOT EXISTS ix_committee_term_scope ON committeeterm(committee_id,role,superseded,starts,ends)",
    )
    for statement in statements:
        conn.exec_driver_sql(statement)


def validate_postgresql(conn):
    latest = conn.exec_driver_sql("SELECT max(version) FROM eventify_schema_version").scalar()
    exclusion = conn.exec_driver_sql("SELECT count(*) FROM pg_constraint WHERE conname='venue_occupancy_no_overlap' AND contype='x'").scalar()
    triggers = conn.exec_driver_sql("""
        SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal AND tgname IN
        ('eventify_reservation_occupancy','eventify_block_occupancy','eventify_modelrun_guard',
         'eventify_auditlog_retain','eventify_administrationlog_retain','eventify_handover_guard',
         'eventify_committee_term_guard')
    """).scalar()
    if latest != MIGRATION_VERSION or exclusion != 1 or triggers != 7:
        raise RuntimeError("PostgreSQL schema is incomplete; rerun migrations and inspect database metadata")
    return True
