# Database migration and seed commands

The PostgreSQL DDL and demo data remain in
[`physical/schema.sql`](./physical/schema.sql) and
[`physical/seed.sql`](./physical/seed.sql). Python runners apply those files
without duplicating their contents.

## Setup

Install the project dependencies, including the PostgreSQL driver:

```powershell
python -m pip install -r requirements.txt
$env:DATABASE_URL = "postgresql://<user>:<password>@<host>/<database>?sslmode=require"
```

Use a new/empty PostgreSQL database for the initial migration. The runner does
not adopt or overwrite a schema that was applied manually without migration
history. Keep the connection string in an environment variable; do not commit
it to the repository.

## Apply the schema

From the repository root, run:

```powershell
python -m database.migrate
```

This applies `physical/schema.sql` transactionally and records
`001_initial_schema` in the private `stt_schema_migrations` table. Successful
migrations are skipped on subsequent runs. An advisory transaction lock
prevents concurrent migration commands from applying the same version twice.
Add future SQL files under `database/migrations/` and append their paths to
`MIGRATIONS` in `migrate.py` with new, increasing identifiers; do not edit an
already-applied migration.

## Apply demo seed data

Seed data is separate from schema migration and is intended for development
or demos only:

```powershell
python -m database.seed
```

Run migrations first. Seed execution is transactional and recorded in the
private `stt_seed_runs` table; later invocations skip the already-applied
`001_demo_seed`. Do not run demo seed data in production.

The runners can be tested without a PostgreSQL instance:

```powershell
pytest tests/unit/test_database_runners.py -v
```

PostgreSQL integration tests still use `TEST_DATABASE_URL` and an isolated
temporary schema.
