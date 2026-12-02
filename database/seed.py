"""Apply the development/demo seed data once."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from psycopg import Connection

from database._runner import (
    MIGRATION_LOCK_ID,
    MIGRATION_TABLE,
    SEED_LOCK_ID,
    SEED_RUN_TABLE,
    connect_database,
)

DATABASE_DIR = Path(__file__).resolve().parent
SEED_ID = "001_demo_seed"
SEED_SQL = DATABASE_DIR / "physical" / "seed.sql"
INITIAL_MIGRATION_ID = "001_initial_schema"


def apply_seed(connection: Connection) -> bool:
    """Apply demo data once; return ``False`` when it was already applied."""
    with connection.transaction():
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_ID,))
        history_table = connection.execute(
            "SELECT to_regclass(%s)", (MIGRATION_TABLE,)
        ).fetchone()[0]
        if history_table is None:
            raise RuntimeError("Run database migrations before applying the seed.")

        migration_applied = connection.execute(
            f"SELECT EXISTS (SELECT 1 FROM {MIGRATION_TABLE} WHERE migration_id = %s)",
            (INITIAL_MIGRATION_ID,),
        ).fetchone()[0]
        if not migration_applied:
            raise RuntimeError("Run database migrations before applying the seed.")

        connection.execute("SELECT pg_advisory_xact_lock(%s)", (SEED_LOCK_ID,))
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {SEED_RUN_TABLE} (
                seed_id TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        already_applied = connection.execute(
            f"SELECT EXISTS (SELECT 1 FROM {SEED_RUN_TABLE} WHERE seed_id = %s)",
            (SEED_ID,),
        ).fetchone()[0]
        if already_applied:
            return False

        connection.execute(SEED_SQL.read_text(encoding="utf-8"))
        connection.execute(
            f"INSERT INTO {SEED_RUN_TABLE} (seed_id) VALUES (%s)", (SEED_ID,)
        )

    return True


def main() -> None:
    """Apply development/demo seed data using ``DATABASE_URL``."""
    with connect_database() as connection:
        applied = apply_seed(connection)

    if applied:
        print("Applied demo seed data.")
    else:
        print("Demo seed data was already applied; skipped.")


if __name__ == "__main__":
    main()
