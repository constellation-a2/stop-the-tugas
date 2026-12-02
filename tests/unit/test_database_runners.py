"""Unit tests for migration and seed runner behavior."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from database import migrate, seed


class FakeResult:
    def __init__(self, rows: list[tuple[Any, ...]]) -> None:
        self.rows = rows

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self.rows

    def fetchone(self) -> tuple[Any, ...] | None:
        return self.rows[0] if self.rows else None


class FakeConnection:
    def __init__(self) -> None:
        self.migration_table_exists = False
        self.seed_table_exists = False
        self.migration_ids: set[str] = set()
        self.seed_ids: set[str] = set()
        self.migration_sql_runs = 0
        self.seed_sql_runs = 0
        self.rollbacks = 0

    @contextmanager
    def transaction(self) -> Any:
        snapshot = (
            self.migration_table_exists,
            self.seed_table_exists,
            self.migration_ids.copy(),
            self.seed_ids.copy(),
            self.migration_sql_runs,
            self.seed_sql_runs,
        )
        try:
            yield
        except Exception:
            (
                self.migration_table_exists,
                self.seed_table_exists,
                self.migration_ids,
                self.seed_ids,
                self.migration_sql_runs,
                self.seed_sql_runs,
            ) = snapshot
            self.rollbacks += 1
            raise

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> FakeResult:
        normalized = " ".join(query.split())
        if normalized.startswith("CREATE TABLE IF NOT EXISTS stt_schema_migrations"):
            self.migration_table_exists = True
        elif normalized.startswith("CREATE TABLE IF NOT EXISTS stt_seed_runs"):
            self.seed_table_exists = True
        elif normalized.startswith("SELECT migration_id FROM stt_schema_migrations"):
            return FakeResult([(migration_id,) for migration_id in self.migration_ids])
        elif normalized.startswith("SELECT to_regclass"):
            return FakeResult(
                [("stt_schema_migrations",)]
                if self.migration_table_exists
                else [(None,)]
            )
        elif (
            normalized.startswith("SELECT EXISTS")
            and "stt_schema_migrations" in normalized
        ):
            return FakeResult([(params[0] in self.migration_ids,)])
        elif normalized.startswith("SELECT EXISTS") and "stt_seed_runs" in normalized:
            return FakeResult([(params[0] in self.seed_ids,)])
        elif normalized.startswith("INSERT INTO stt_schema_migrations"):
            self.migration_ids.add(params[0])
        elif normalized.startswith("INSERT INTO stt_seed_runs"):
            self.seed_ids.add(params[0])
        elif "TEST_SCHEMA_DDL" in query:
            self.migration_sql_runs += 1
        elif "FAIL_SCHEMA_DDL" in query:
            raise RuntimeError("schema execution failed")
        elif "TEST_SEED_DML" in query:
            self.seed_sql_runs += 1
        elif "FAIL_SEED_DML" in query:
            raise RuntimeError("seed execution failed")
        return FakeResult([])


def test_migration_applies_once_and_skips_on_rerun(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    migration_file = tmp_path / "001_schema.sql"
    migration_file.write_text("SELECT 'TEST_SCHEMA_DDL';", encoding="utf-8")
    monkeypatch.setattr(
        migrate, "MIGRATIONS", (("001_initial_schema", migration_file),)
    )
    connection = FakeConnection()

    assert migrate.apply_migrations(connection) == ("001_initial_schema",)
    assert migrate.apply_migrations(connection) == ()

    assert connection.migration_sql_runs == 1
    assert connection.migration_ids == {"001_initial_schema"}


def test_migration_failure_rolls_back_history_and_schema_execution(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    migration_file = tmp_path / "001_schema.sql"
    migration_file.write_text("SELECT 'FAIL_SCHEMA_DDL';", encoding="utf-8")
    monkeypatch.setattr(
        migrate, "MIGRATIONS", (("001_initial_schema", migration_file),)
    )
    connection = FakeConnection()

    with pytest.raises(RuntimeError, match="schema execution failed"):
        migrate.apply_migrations(connection)

    assert connection.migration_table_exists is False
    assert connection.migration_ids == set()
    assert connection.rollbacks == 1


def test_seed_requires_migration_first() -> None:
    connection = FakeConnection()

    with pytest.raises(RuntimeError, match="Run database migrations"):
        seed.apply_seed(connection)

    assert connection.seed_table_exists is False
    assert connection.rollbacks == 1


def test_seed_applies_once_and_skips_on_rerun(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seed_file = tmp_path / "seed.sql"
    seed_file.write_text("SELECT 'TEST_SEED_DML';", encoding="utf-8")
    monkeypatch.setattr(seed, "SEED_SQL", seed_file)
    connection = FakeConnection()
    connection.migration_table_exists = True
    connection.migration_ids.add(seed.INITIAL_MIGRATION_ID)

    assert seed.apply_seed(connection) is True
    assert seed.apply_seed(connection) is False

    assert connection.seed_sql_runs == 1
    assert connection.seed_ids == {seed.SEED_ID}


def test_seed_failure_rolls_back_seed_history(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seed_file = tmp_path / "seed.sql"
    seed_file.write_text("SELECT 'FAIL_SEED_DML';", encoding="utf-8")
    monkeypatch.setattr(seed, "SEED_SQL", seed_file)
    connection = FakeConnection()
    connection.migration_table_exists = True
    connection.migration_ids.add(seed.INITIAL_MIGRATION_ID)

    with pytest.raises(RuntimeError, match="seed execution failed"):
        seed.apply_seed(connection)

    assert connection.seed_table_exists is False
    assert connection.seed_ids == set()
    assert connection.rollbacks == 1


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(SystemExit, match="DATABASE_URL must be set"):
        from database._runner import connect_database

        connect_database()
