# Architecture and code flow

Stop The Tugas is a Flask application with server-rendered HTML pages and
browser-side Python modules executed by PyScript. The browser calls the
versioned JSON API; Flask validates requests, invokes business services and
adapters, and persists records in PostgreSQL. PDF bytes are stored separately
in private S3-compatible object storage.

## Request path

```text
Browser
  ├─ Flask page route → HTML template
  ├─ PyScript client → /api/v1 HTTP request
  │    └─ API blueprint → validation → PostgresApiServices
  │         ├─ business rules / service helpers
  │         ├─ PostgreSQL models and repositories → Neon PostgreSQL
  │         └─ external adapters → S3-compatible storage / Web Push
  └─ Service Worker ← browser push notification
```

### Application and frontend

- [`run.py`](../run.py) starts the local Flask app. [`api/index.py`](../api/index.py)
  is the Vercel serverless entry point.
- [`app/__init__.py`](../app/__init__.py) creates the Flask app, configures
  services, and registers the page routes, legacy routes, and `/api/v1`
  blueprints.
- [`app/routes/pages.py`](../app/routes/pages.py) serves the Pengingat,
  Kalender, and Materi HTML pages.
- Templates in [`app/templates/`](../app/templates/) provide the page
  structure. PyScript client modules in [`app/static/py/`](../app/static/py/)
  handle browser interactions and use `fetch`/`pyfetch` to call `/api/v1`.
- The clients read the API's JSON `data` envelope and display the result or
  its error. The materials page sends uploads as `multipart/form-data`; PDF
  responses are streamed rather than embedded in JSON.
- [`app/static/js/sw.js`](../app/static/js/sw.js) receives and displays Web
  Push notifications. The browser registers it when needed.

### Flask routes and API blueprints

Flask matches each incoming URL and HTTP method to a handler registered on a
blueprint. A blueprint groups related handlers; it does not run as a separate
server. [`app/__init__.py`](../app/__init__.py) creates one Flask application
and registers the page, legacy feature, and versioned API blueprints on it.
[`api/index.py`](../api/index.py) uses the same app factory for Vercel.

There are two route groups in this repository:

| Route group | Location | Purpose | Examples |
| --- | --- | --- | --- |
| Pages and legacy feature routes | [`app/routes/`](../app/routes/) | Render HTML pages and retain earlier, non-versioned JSON endpoints | `GET /kalender`; `GET /api/calendar/day`; `POST /api/materials`; `GET /api/reminders/cron/dispatch` |
| Versioned API | [`api/`](../api/) | Current `/api/v1` contract called by the PyScript page clients | `GET /api/v1/calendar/day`; `POST /api/v1/agendas`; `POST /api/v1/materials` |

The page routes in [`app/routes/pages.py`](../app/routes/pages.py) respond to
`GET /pengingat`, `GET /kalender`, and `GET /materi` by rendering templates.
Those are document requests: the response is HTML, not feature data. The
browser then loads the PyScript client and makes separate HTTP requests to the
versioned API.

The legacy feature handlers live in
[`app/routes/calendar.py`](../app/routes/calendar.py),
[`app/routes/materials.py`](../app/routes/materials.py), and
[`app/routes/reminder.py`](../app/routes/reminder.py). They access configured
services through Flask's `current_app.extensions` and call service functions
or repositories directly. They remain registered for compatibility, but the
page clients and [`docs/api.md`](api.md) use the versioned `/api/v1` contract.

The versioned API uses blueprints in [`api/calendar.py`](../api/calendar.py),
[`api/courses.py`](../api/courses.py),
[`api/materials.py`](../api/materials.py), and
[`api/reminders.py`](../api/reminders.py). These handlers parse request data,
validate HTTP-level fields, call a configured adapter, and translate its
result into an HTTP response. Shared helpers in [`api/common.py`](../api/common.py)
provide adapter invocation, availability handling, and response envelopes:

- Success JSON uses `{"data": ...}`.
- Error JSON uses `{"error": {"code": "...", "message": "..."}}`.
- A PDF read returns a streamed `application/pdf` response instead of JSON.

The legacy routes may use different response shapes because they predate the
versioned contract. Do not treat legacy examples as the `/api/v1` response
format.

For a versioned API request, the flow is:

1. A page client sends an HTTP method and URL such as
   `GET /api/v1/calendar/day?date=2026-12-10`.
2. Flask dispatches it to the matching registered blueprint handler, for
   example `calendar_day()` in `api/calendar.py`.
3. The handler validates request data and calls the matching
   `PostgresApiServices` method.
4. The adapter applies business rules and calls a service helper or
   repository/model for persistence.
5. The handler serializes the result into the versioned success/error shape
   and returns an HTTP status code.

[`app/services/wiring.py`](../app/services/wiring.py) constructs PostgreSQL
repositories and the storage and push adapters from configuration.
[`app/services/api_adapters.py`](../app/services/api_adapters.py) connects the
versioned API to those implementations. [`app/models/`](../app/models/) holds
PostgreSQL query functions and transaction helpers; SQL values are passed as
bound parameters through the PostgreSQL driver. The numbered files in
[`migrations/`](../migrations/) define the application schema; see
[`database/README.md`](../database/README.md) for migration setup.

## File-by-file feature paths

The shared setup connects the pieces: `run.py` or `api/index.py` calls the
Flask application factory in `app/__init__.py`; the factory calls
`configure_services()` in `app/services/wiring.py` and registers the API
blueprints. The wiring creates `PostgresApiServices` from
`app/services/api_adapters.py`, PostgreSQL repositories from
`app/models/repositories.py`, and the S3 and Web Push adapters. A page route
renders a template; that template loads its PyScript client, which sends the
request to the registered API blueprint.

The paths below name the main file and function/class at each step. Arrows mean
“calls” or “passes data to”:

### Shared course dropdown

```text
kalender.py (api_courses) / materials_client.py (refresh)
→ GET /api/v1/courses
→ api/courses.py (list_courses)
→ PostgresApiServices.list_courses (app/services/api_adapters.py)
→ app/models/course.py (list_courses)
→ Neon PostgreSQL
```

### Calendar and agenda

**Read month/day**

```text
app/routes/pages.py → app/templates/kalender.html
→ app/static/py/kalender.py (api_bulan / api_hari)
→ api/calendar.py (calendar_month / calendar_day)
→ app/services/api_adapters.py (list_agendas_month / list_agendas_day)
→ app/models/agenda.py (list_dates_with_agenda / list_agendas_on_date)
→ Neon PostgreSQL
```

**Create**

```text
kalender.py (bangun_payload / api_buat)
→ api/calendar.py (create_agenda, validate_agenda_payload)
→ PostgresApiServices.create_agenda (app/services/api_adapters.py)
→ app/models/agenda.py (create_agenda)
→ app/services/reminder_service.py (build_reminders)
→ app/models/reminder.py (create_reminders)
→ Neon PostgreSQL transaction
```

**Delete**

```text
kalender.py (api_hapus)
→ api/calendar.py (delete_agenda)
→ PostgresApiServices.delete_agenda
→ app/models/agenda.py (delete_agenda)
→ Neon PostgreSQL (reminder rows cascade-delete with the agenda)
```

### Materials

**Upload**

```text
app/templates/materials.html
→ app/static/py/materials_client.py (upload)
→ app/static/py/materials_logic.py (validate_metadata / validate_pdf_metadata / validate_pdf_header)
→ api/materials.py (upload_material, validate_pdf_upload)
→ PostgresApiServices.upload_material (app/services/api_adapters.py)
→ app/services/materials_service.py (create_material, validate_pdf)
→ PostgresMaterialsRepository.create_material (app/models/repositories.py)
   ├─ app/models/material.py (create_material / metadata row)
   └─ app/services/object_storage.py (put_pdf / PDF bytes)
```

**Preview/download**

```text
materials_client.py (access)
→ materials_logic.py (material_urls)
→ api/materials.py (get_material_file)
→ PostgresApiServices.get_material_file
→ PostgresMaterialsRepository.get_material_file
   ├─ app/models/material.py (metadata lookup)
   └─ app/services/object_storage.py (get_pdf)
→ Flask streams PDF response to browser
```

**Delete**

```text
materials_client.py (remove)
→ api/materials.py (delete_material)
→ PostgresApiServices.delete_material
→ PostgresMaterialsRepository.delete_material
   ├─ app/services/object_storage.py (delete_pdf)
   └─ app/models/material.py (delete_material)
```

### Reminders and Web Push

**Create an agenda’s reminder rows** follows the calendar create path above:
`PostgresApiServices.create_agenda` calls `build_reminders()` and persists the
result with the agenda.

**Enable/disable a browser subscription**

```text
reminder.py (enable_notifications)
→ api/reminders.py (vapid_public_key; reads VAPID_PUBLIC_KEY from app config)
```

Saving or removing the resulting browser subscription follows a separate
database path:

```text
reminder.py (enable_notifications / disable_notifications)
→ api/reminders.py (save_subscription / delete_subscription)
→ PostgresApiServices (app/services/api_adapters.py)
→ PostgresReminderOperations (app/models/repositories.py)
→ app/models/push_subscription.py
→ Neon PostgreSQL
```

**Scheduled dispatch used by the repository workflow**

```text
GitHub Actions (.github/workflows/reminder-dispatch.yml; GET configured URL)
→ app/routes/reminder.py (cron_dispatch; checks CRON_SECRET)
→ app/services/reminder_service.py (dispatch_due_reminders)
→ PostgresReminderOperations.dispatch_due_reminders
   ├─ app/models/reminder.py (claim_due_reminders / release_claim)
   ├─ app/models/push_subscription.py (list_subscriptions)
   └─ app/services/push_dispatch.py (VAPID sender)
→ Push service → browser subscription → app/static/js/sw.js (push / showNotification)
```

The versioned API also exposes a `POST /api/v1/reminders/dispatch` path:

```text
POST /api/v1/reminders/dispatch
→ api/reminders.py (dispatch_reminders; checks CRON_SECRET)
→ PostgresApiServices.dispatch_reminders
→ PostgresReminderOperations.dispatch_due_reminders
```

The application has no login, user table, authentication flow, or user ID.
`creator` is name metadata supplied by the page; some browser pages remember it
in `localStorage`. Push subscriptions are browser subscription records, not
accounts.

## PostgreSQL and S3-compatible storage

These services have distinct responsibilities:

| Service | Stores | Example |
| --- | --- | --- |
| Neon PostgreSQL | Relational application data and material metadata | `course`, `agenda`, `reminder`, `push_subscription`, and `material` rows |
| Private S3-compatible object storage | PDF file bytes | Object key `materials/{material_id}.pdf` |

PostgreSQL also connects the features: calendar agendas can reference a shared
course, reminders reference agendas, and materials require a course. Push
subscriptions store browser endpoints and keys without a user/account
relationship. Schedule and upload timestamps use timezone-aware database
columns; application responses format agenda timestamps for WIB.

For materials, PostgreSQL stores the original filename, title, size, MIME type,
upload time, course relation, creator, and `file_pth`. `file_pth` is the
application API endpoint used to retrieve the file; it is not the bucket's
object key. The bucket remains private, and the API reads the object and streams
the PDF to the client. The application does not store PDF bytes in PostgreSQL
or on local disk.

An upload or delete touches both PostgreSQL and object storage. A PostgreSQL
transaction can commit or roll back its database work, but it cannot make an
S3 operation part of the same distributed transaction. Both dependencies must
be configured and available for the corresponding material operations.

## Feature flow references

- Reminder scheduling and dispatch: [reminders.md](reminders.md)
- Calendar and agenda create/delete: [calendar.md](calendar.md)
- Material upload, storage, and read/delete: [materials-upload.md](materials-upload.md)
- Browser-side Python and PyScript: [frontend-pyscript.md](frontend-pyscript.md)
- ERD, PostgreSQL implementation, and migration process: [database.md](database.md)
- API request/response details: [api.md](api.md)

When a required database, storage, or push integration is unavailable, the
versioned API returns a service-unavailable error rather than a successful
response with missing data.
