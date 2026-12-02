"""Apply the project's versioned PostgreSQL schema migrations."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from psycopg import Connection

from database._runner import MIGRATION_LOCK_ID, MIGRATION_TABLE, connect_database

DATABASE_DIR = Path(__file__).resolve().parent
MIGRATIONS = (("001_initial_schema", DATABASE_DIR / "physical" / "schema.sql"),)


def apply_migrations(connection: Connection) -> tuple[str, ...]:
    """Apply pending migrations atomically and return their identifiers."""
    applied_now: list[str] = []
    with connection.transaction():
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_ID,))
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {MIGRATION_TABLE} (
                migration_id TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        applied = {
            row[0]
            for row in connection.execute(
                f"SELECT migration_id FROM {MIGRATION_TABLE}"
            ).fetchall()
        }

        for migration_id, path in MIGRATIONS:
            if migration_id in applied:
                continue
            connection.execute(path.read_text(encoding="utf-8"))
            connection.execute(
                f"INSERT INTO {MIGRATION_TABLE} (migration_id) VALUES (%s)",
                (migration_id,),
            )
            applied_now.append(migration_id)

    return tuple(applied_now)


def main() -> None:
    """Apply pending migrations using ``DATABASE_URL``."""
    with connect_database() as connection:
        applied = apply_migrations(connection)

    if applied:
        print(f"Applied migrations: {', '.join(applied)}")
    else:
        print("No pending migrations.")


if __name__ == "__main__":
    main()
