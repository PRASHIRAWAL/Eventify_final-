"""Database selection, versioned migrations, and request transaction scope."""

import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlmodel import Session, create_engine

from .models import SQLModel

DEFAULT_DB_URL = "sqlite:///./eventify-v4.db"


def selected_database_url():
    value = os.getenv("EVENTIFY_DB_URL") or os.getenv("DATABASE_URL")
    hosted = os.getenv("EVENTIFY_ENV", "").casefold() in {"production", "hosted"} or bool(os.getenv("RENDER"))
    if not value:
        if hosted:
            raise RuntimeError("Hosted mode requires EVENTIFY_DB_URL or DATABASE_URL; refusing temporary SQLite fallback")
        value = DEFAULT_DB_URL
    normalized = normalize_database_url(value)
    if hosted:
        return require_hosted_postgresql(normalized)
    return normalized


def normalize_database_url(value):
    if value.startswith("postgres://"):
        value = "postgresql+psycopg://" + value[len("postgres://"):]
    elif value.startswith("postgresql://"):
        value = "postgresql+psycopg://" + value[len("postgresql://"):]
    if value.startswith("postgresql+psycopg://"):
        parts = urlsplit(value)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        query.setdefault("sslmode", "require")
        value = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
    elif not value.startswith("sqlite:///" ):
        raise ValueError("EVENTIFY_DB_URL must use file-backed SQLite or PostgreSQL via psycopg")
    return value


def require_hosted_postgresql(value):
    if not value.startswith("postgresql+psycopg://"):
        raise RuntimeError("Hosted Eventify requires PostgreSQL; SQLite is local-only")
    query = dict(parse_qsl(urlsplit(value).query, keep_blank_values=True))
    if query.get("sslmode", "require").casefold() not in {"require", "verify-ca", "verify-full"}:
        raise RuntimeError("Hosted PostgreSQL connections require TLS")
    return value


def create_database_engine(url, **overrides):
    parsed = make_url(url)
    options = {"pool_pre_ping": True}
    if parsed.get_backend_name() == "sqlite":
        if parsed.database in (None, "", ":memory:"):
            raise ValueError("SQLite must use a persistent file database")
        options.update(connect_args={"check_same_thread": False, "timeout": 15})
    else:
        options.update(pool_size=3, max_overflow=2, pool_timeout=30, pool_recycle=300)
        options.update(connect_args={"connect_timeout": 10})
    options.update(overrides)
    result = create_engine(url, **options)
    if parsed.get_backend_name() == "sqlite":
        event.listen(result, "connect", configure)
    return result


def configure(connection, _):
    """Enable SQLite referential integrity; retained as a reusable listener for tests."""
    connection.execute("PRAGMA foreign_keys=ON")


url = selected_database_url()
engine = create_database_engine(url)


def migrate(target_engine=None):
    owns_engine = False
    if target_engine is None and os.getenv("EVENTIFY_MIGRATION_DB_URL"):
        migration_url = normalize_database_url(os.environ["EVENTIFY_MIGRATION_DB_URL"])
        hosted = os.getenv("EVENTIFY_ENV", "").casefold() in {"production", "hosted"} or bool(os.getenv("RENDER"))
        if hosted:
            migration_url = require_hosted_postgresql(migration_url)
        target_engine = create_database_engine(migration_url)
        owns_engine = True
    target_engine = target_engine or engine
    try:
        if target_engine.dialect.name == "postgresql":
            from .migrations.postgresql import migrate_postgresql
            migrate_postgresql(target_engine)
            return
        _migrate_sqlite(target_engine)
    finally:
        if owns_engine:
            target_engine.dispose()


def _migrate_sqlite(target_engine):
    with target_engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        version = conn.exec_driver_sql("PRAGMA user_version").scalar()
        if version in range(1, 10):
            SQLModel.metadata.create_all(conn)
            columns = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(event)")}
            if "registration_mode" not in columns:
                conn.exec_driver_sql("ALTER TABLE event ADD COLUMN registration_mode TEXT NOT NULL DEFAULT 'open'")
            if "team_max_size" not in columns:
                conn.exec_driver_sql("ALTER TABLE event ADD COLUMN team_max_size INTEGER NOT NULL DEFAULT 4")
            for table, names in {
                "user": ("full_name", "designation", "contact", "department"),
                "event": ("event_date", "academic_year"),
                "committee": ("name", "description", "category", "academic_year"),
                "eventdocument": ("category",),
            }.items():
                existing = {r[1] for r in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
                for name in names:
                    if name not in existing:
                        conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} TEXT")
            if version < 5:
                conn.exec_driver_sql("""
                    INSERT INTO committeeterm(created_at, user_id, committee_id, role, designation, superseded)
                    SELECT CURRENT_TIMESTAMP, u.id, u.committee_id, u.role, u.designation, 0 FROM user u
                    WHERE u.committee_id IS NOT NULL AND u.role IN ('committee_member','committee_convenor')
                    AND NOT EXISTS (SELECT 1 FROM committeeterm t WHERE t.user_id=u.id)
                """)
        elif version or conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").first():
            raise RuntimeError("Existing unversioned or incompatible database. Set EVENTIFY_DB_URL to a fresh file.")
        else:
            SQLModel.metadata.create_all(conn)
        upgrade_schedule(conn)
        conn.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS immutable_assessment BEFORE UPDATE ON modelrun
            WHEN OLD.model_name IN ('readiness','integrity_audit') AND (
                OLD.id!=NEW.id OR OLD.event_id!=NEW.event_id OR OLD.created_at!=NEW.created_at
                OR OLD.created_by!=NEW.created_by OR OLD.model_name!=NEW.model_name
                OR OLD.model_version!=NEW.model_version OR OLD.inputs!=NEW.inputs
                OR OLD.result!=NEW.result OR OLD.result_source!=NEW.result_source
                OR OLD.decision IS NOT NULL OR OLD.model_name='readiness'
                OR NEW.reviewer IS NULL OR NEW.reviewer=OLD.created_by OR NEW.decision IS NULL)
            BEGIN SELECT RAISE(ABORT,'Immutable assessment'); END
        """)
        conn.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS retain_assessment BEFORE DELETE ON modelrun
            WHEN OLD.model_name IN ('readiness','integrity_audit')
            BEGIN SELECT RAISE(ABORT,'Immutable assessment'); END
        """)
        conn.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS published_handover BEFORE UPDATE ON handover
            WHEN OLD.status != 'draft'
            BEGIN SELECT RAISE(ABORT, 'Archived handover'); END
        """)
        for table in ("administrationlog", "auditlog"):
            for op in ("UPDATE", "DELETE"):
                conn.exec_driver_sql(f"""
                    CREATE TRIGGER IF NOT EXISTS retain_{table}_{op} BEFORE {op} ON {table}
                    BEGIN SELECT RAISE(ABORT, 'Append-only audit log'); END
                """)
        conn.exec_driver_sql("PRAGMA user_version=9")


def upgrade_schedule(conn):
    sql = conn.exec_driver_sql
    columns = {row[1] for row in sql("PRAGMA table_info(event)")}
    if "schedule_mode" not in columns:
        sql("ALTER TABLE event ADD COLUMN schedule_mode TEXT NOT NULL DEFAULT 'timed'")
        sql("UPDATE event SET schedule_mode='whole_day_legacy' WHERE event_date IS NOT NULL")
    if "required_facilities" not in columns:
        sql("ALTER TABLE event ADD COLUMN required_facilities JSON NOT NULL DEFAULT '[]'")

    orphan = sql("PRAGMA foreign_key_check").first()
    if orphan:
        raise RuntimeError(f"Repair foreign key in {orphan[0]} row {orphan[1]} referencing {orphan[2]}")
    if sql("PRAGMA integrity_check").scalar() != "ok":
        raise RuntimeError("SQLite integrity check failed. Restore a verified backup.")

    for table, columns in (
        ("event", "venue_id, status, setup_start_at, teardown_end_at"),
        ("event", "committee_id, status, start_at"),
        ("registration", "event_id, status, id"),
        ("auditlog", "event_id, id"),
        ("modelrun", "event_id, id"),
        ("schedulesuggestion", "event_id, status"),
    ):
        name = "ix_" + table + "_" + columns.replace(", ", "_")
        sql(f"CREATE INDEX IF NOT EXISTS {name} ON {table}({columns})")

    tables = {"venuereservation": "status='confirmed'", "venueblock": "active=1"}
    for table, active in tables.items():
        sql(f"CREATE INDEX IF NOT EXISTS ix_{table}_interval ON {table}(venue_id, start_at, end_at) WHERE {active}")
        invalid = sql(f"SELECT id FROM {table} WHERE {active} AND start_at >= end_at LIMIT 1").first()
        if invalid:
            raise RuntimeError(f"Repair invalid interval in {table} row {invalid[0]}")

    for table, active in tables.items():
        for other, occupied in tables.items():
            if table > other:
                continue
            distinct = "AND a.id < b.id" if table == other else ""
            pair = sql(f"""
                SELECT a.id, b.id FROM {table} a JOIN {other} b ON a.venue_id=b.venue_id
                WHERE a.{active} AND b.{occupied} {distinct}
                AND a.start_at < b.end_at AND b.start_at < a.end_at LIMIT 1
            """).first()
            if pair:
                raise RuntimeError(f"Resolve overlap between {table} {pair[0]} and {other} {pair[1]}")

        for op in ("INSERT", "UPDATE"):
            name = "prevent_overlap_" + op if table == "venuereservation" else "prevent_block_" + op
            sql(f"DROP TRIGGER IF EXISTS {name}")
            checks = []
            for other, occupied in tables.items():
                exclude = "AND id != OLD.id" if op == "UPDATE" and table == other else ""
                checks.append(f"""
                    SELECT RAISE(ABORT, 'Venue already reserved') WHERE EXISTS (
                        SELECT 1 FROM {other} WHERE venue_id=NEW.venue_id AND {occupied}
                        {exclude} AND start_at < NEW.end_at AND end_at > NEW.start_at);
                """)
            sql(f"""
                CREATE TRIGGER {name} BEFORE {op} ON {table} WHEN NEW.{active}
                BEGIN
                    SELECT RAISE(ABORT, 'Invalid interval') WHERE NEW.start_at >= NEW.end_at;
                    {''.join(checks)}
                END
            """)


def transaction():
    with Session(engine, expire_on_commit=False) as session:
        if engine.dialect.name == "sqlite":
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        try:
            yield session
        finally:
            if session.in_transaction():
                session.rollback()
