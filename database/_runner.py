"""Shared configuration for database command-line runners."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from dotenv import load_dotenv

if TYPE_CHECKING:
    from psycopg import Connection

MIGRATION_TABLE = "stt_schema_migrations"
SEED_RUN_TABLE = "stt_seed_runs"
MIGRATION_LOCK_ID = 1_398_033_997
SEED_LOCK_ID = 1_398_033_998


def connect_database() -> Connection:
    """Open PostgreSQL using the configured ``DATABASE_URL``."""
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL must be set before running database commands.")
    import psycopg

    return psycopg.connect(database_url)
