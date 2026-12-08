# ERD and database implementation

This guide explains the data model shown in the database design diagrams and
how the application implements it in PostgreSQL (Neon). The diagrams are
existing project artifacts; the SQL schema and migrations define the database
that the running application uses.

## Logical model

The logical diagram shows the main entities and how the academic data relates.

![Stop The Tugas logical ERD](../database/Logical.png)

The relationships are:

- A **COURSE** may be associated with zero or more **AGENDA** records. An
  agenda's course is optional in the PostgreSQL schema.
- A **COURSE** may have zero or more **MATERIAL** records. Each material must
  belong to a course.
- An **AGENDA** may have zero or more **REMINDER** rows. Each reminder belongs
  to one agenda.
- **PUSH_SUBSCRIPTION** is independent of the other entities. There is no user
  or account entity in the MVP, and subscriptions are not linked to an agenda
  or course.

## Physical design reference

The physical diagram shows the Oracle Data Modeler representation, including
column types and generated foreign-key names:

![Stop The Tugas physical database design](../database/Physical.png)

The deployed application uses PostgreSQL. The diagram is a design reference;
the PostgreSQL implementation uses the table and column names in
[`database/physical/schema.sql`](../database/physical/schema.sql) and the SQL
migrations. For example, the diagram may show generated foreign-key columns
such as `COURSE_course_id` or `AGENDA_agenda_id`; PostgreSQL uses `course_id`
and `agenda_id` in the corresponding tables. Constraint names are also adapted
in the PostgreSQL DDL. The relationship itself is unchanged.

## Entities in PostgreSQL

| Table | Responsibility | Important columns and rules |
| --- | --- | --- |
| `course` | Shared course list for calendar and materials | `course_id` identity primary key; unique `course_code`; required `course_name` |
| `agenda` | Assignments (`TUGAS`) and class schedules (`KULIAH`) | `agenda_id`; required `title`, `agenda_typ`, and `creator`; optional `course_id`; `start_dttm`, `end_dttm`, and `deadline_dttm` are `TIMESTAMPTZ`; `agenda_typ` is restricted to `TUGAS` or `KULIAH` |
| `reminder` | Scheduled push work for agendas | Required `agenda_id`, `reminder_typ`, and `scheduled_at`; nullable `claimed_at`; deleting the agenda cascades to its reminders |
| `push_subscription` | Browser Web Push endpoint and encryption keys | Identity `subscription_id`; required `endpoint`, `p256dh`, and `auth`; no user foreign key |
| `material` | Material metadata and API retrieval path | Required `course_id`, `title`, original `file_nm`, `file_pth`, `file_sz`, `mime_type`, `uploaded_at`, and `creator`; PDF only, 1–10,485,760 bytes |

Material metadata is relational database data. The PDF bytes themselves are
stored in private S3-compatible object storage, not in PostgreSQL. `file_pth`
stores the application's file API endpoint (for example,
`/api/v1/materials/12/file`); the object-store key is separate.

## PostgreSQL constraints and indexes

The DDL enforces important invariants in addition to request-level validation:

- Primary keys use `GENERATED ALWAYS AS IDENTITY`.
- `course.course_code` is unique.
- `agenda.agenda_typ` accepts only `TUGAS` or `KULIAH`; an optional end time
  cannot precede a start time.
- `material.course_id` is required. Database checks enforce a positive file
  size no greater than `10485760` bytes and `mime_type = 'application/pdf'`.
- `reminder.agenda_id` references `agenda.agenda_id` with `ON DELETE CASCADE`.
- Schedule, upload, and creation timestamps use `TIMESTAMPTZ`. Application
  date calculations and display use `Asia/Jakarta` (WIB).

Indexes support course foreign-key lookups, calendar filtering by agenda start
or deadline, and selecting due reminders that have not yet been claimed. The
partial reminder index covers rows where `claimed_at IS NULL`.

The database deliberately has no `user` table, account identifiers, or user
foreign keys. `creator` is descriptive input metadata, not an authenticated
identity. Materials have no update operation; the supported lifecycle is
Create, Read, and Delete.

## How application code reaches PostgreSQL

For an API request, the path is:

```text
api/<feature>.py
→ PostgresApiServices (app/services/api_adapters.py)
→ repository or model functions
→ app/models/db.py (psycopg connection and query helpers)
→ Neon PostgreSQL via DATABASE_URL
```

During app creation, `app/__init__.py` loads configuration and calls
`configure_services()` in `app/services/wiring.py`. The wiring uses
`DATABASE_URL` to create a connection factory and injects it into repositories
and `PostgresApiServices`. Model functions receive a connection and run
parameterized SQL using bound `%s` parameters. They do not commit themselves.
The caller uses `db.transaction()` to commit a successful operation or roll
back when an exception occurs. When the database is missing or unavailable,
database-backed API operations report service unavailability.

Feature-specific model files include:

- [`app/models/course.py`](../app/models/course.py) for the shared course
  dropdown.
- [`app/models/agenda.py`](../app/models/agenda.py) for calendar reads and
  agenda create/delete.
- [`app/models/reminder.py`](../app/models/reminder.py) for reminder rows and
  safe dispatch claims.
- [`app/models/push_subscription.py`](../app/models/push_subscription.py) for
  browser subscription records.
- [`app/models/material.py`](../app/models/material.py) for material metadata;
  PDF bytes go through the repository's object-storage adapter.

See the [file-by-file application paths](architecture.md#file-by-file-feature-paths)
for how browser clients reach these layers.

## Schema and seed implementation

The consolidated PostgreSQL schema is
[`database/physical/schema.sql`](../database/physical/schema.sql). The numbered
files in [`migrations/`](../migrations/) are the equivalent table-by-table SQL
for manual migration.

Choose **one** schema application method for a database:

1. **Python migration runner (recommended):** configure `DATABASE_URL`, then
   run `python -m database.migrate` from the repository root. The runner in
   [`database/migrate.py`](../database/migrate.py) applies
   `physical/schema.sql` transactionally, records `001_initial_schema` in
   `stt_schema_migrations`, and uses a PostgreSQL advisory transaction lock to
   prevent concurrent migration runs. Applied migrations are skipped on later
   runs.
2. **Manual SQL:** apply the numbered `migrations/*.sql` files in order with a
   PostgreSQL SQL client. Do not also run the Python migration on a database
   created this way: manual DDL does not create the runner's migration-history
   record, and the runner does not adopt a pre-existing schema without that
   history.

Use an empty PostgreSQL database for the initial schema. Keep the connection
string in an environment variable or an uncommitted local `.env`; for Neon,
include `sslmode=require`. Never commit credentials.

Demo data is separate from the schema. After migrating, run
`python -m database.seed` only for local development or demos. The seed runner
records its own application state and is not intended for production.

To add a future schema change, create a new versioned migration and update the
consolidated schema reference and database documentation. Do not edit a
migration that has already been applied. Schema/DDL changes require approval
under the project's database rules.

For setup and database-runner tests, see
[`database/README.md`](../database/README.md).
