"""Copy a schema-9 SQLite database into an empty, explicitly selected PostgreSQL database.

The SQLite source is opened read-only. The destination must already be migrated
and empty. This command is never run automatically by application startup.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlmodel import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.database import create_database_engine, migrate, normalize_database_url
from backend.models import SQLModel


def source_engine(path: Path):
    absolute = path.resolve()
    if not absolute.is_file():
        raise FileNotFoundError("SQLite source file does not exist")
    return create_engine(
        URL.create(
            "sqlite+pysqlite",
            database=f"file:{absolute.as_posix()}?mode=ro",
            query={"uri": "true"},
        ),
        connect_args={"check_same_thread": False, "timeout": 15},
        pool_pre_ping=True,
    )


def verify_source(path: Path):
    uri = f"file:{path.resolve().as_posix()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version != 9:
            raise RuntimeError(f"Expected V4 schema 9 SQLite, found schema {version}; source was not modified")
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("SQLite integrity check failed; source was not modified")
        violations = connection.execute("PRAGMA foreign_key_check").fetchmany(1)
        if violations:
            raise RuntimeError("SQLite foreign-key validation failed; source was not modified")


def transfer(source: Path, destination_url: str):
    verify_source(source)
    source_db = source_engine(source)
    target_url = normalize_database_url(destination_url)
    target = create_database_engine(target_url)
    if target.dialect.name != "postgresql":
        raise ValueError("The destination must be PostgreSQL")
    try:
        migrate(target)
        source_tables = set(SQLModel.metadata.tables)
        with source_db.connect() as src:
            present = set(SQLModel.metadata.tables).intersection(
                row[0] for row in src.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")
            )
            if present != source_tables:
                missing = sorted(source_tables - present)
                raise RuntimeError(f"SQLite schema is incomplete; missing {len(missing)} required tables")
            with target.begin() as dst:
                nonempty = [table.name for table in SQLModel.metadata.sorted_tables
                            if dst.execute(select(table.c.id).limit(1)).first() is not None]
                if nonempty:
                    raise RuntimeError("PostgreSQL destination is not empty; no records were copied")
                occupancy_count = dst.execute(text("SELECT count(*) FROM venue_occupancy")).scalar()
                if occupancy_count:
                    raise RuntimeError("PostgreSQL destination has existing venue occupancy; no records were copied")
                counts = {}
                for table in SQLModel.metadata.sorted_tables:
                    count = 0
                    result = src.execute(select(table))
                    while rows := result.fetchmany(250):
                        values = [dict(row._mapping) for row in rows]
                        dst.execute(table.insert(), values)
                        count += len(values)
                    counts[table.name] = count
                for table in SQLModel.metadata.sorted_tables:
                    if "id" in table.c and table.c.id.primary_key:
                        statement = text(f"""
                            SELECT setval(pg_get_serial_sequence(:table_name, 'id'),
                                GREATEST(COALESCE((SELECT MAX(id) FROM \"{table.name}\"), 1), 1),
                                EXISTS (SELECT 1 FROM \"{table.name}\"))
                        """)
                        dst.execute(statement, {"table_name": table.name})
        return counts
    finally:
        source_db.dispose()
        target.dispose()


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/migrate_sqlite_to_postgres.py <schema-9-sqlite-file>; destination URL comes from EVENTIFY_MIGRATION_DB_URL")
    destination = os.getenv("EVENTIFY_MIGRATION_DB_URL")
    if not destination:
        raise SystemExit("Set EVENTIFY_MIGRATION_DB_URL to the new PostgreSQL destination; the SQLite source remains read-only")
    counts = transfer(Path(sys.argv[1]), destination)
    print("Transferred record counts:")
    for table, count in counts.items():
        print(f"{table}: {count}")


if __name__ == "__main__":
    main()
