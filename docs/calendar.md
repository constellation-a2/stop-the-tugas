# Calendar and agendas

The Kalender page displays monthly agenda markers and the selected day's
agenda list. The frontend is a PyScript module in
[`app/static/py/kalender.py`](../app/static/py/kalender.py), served in
[`app/templates/kalender.html`](../app/templates/kalender.html). It calls the
versioned calendar and agenda endpoints; Flask validates and handles the
request, while the adapter and PostgreSQL models perform business rules and
persistence.

For the precise file/function chain from the page client to the database, see
[Architecture: file-by-file feature paths](architecture.md#file-by-file-feature-paths).

## Reading the calendar

- The page loads the shared course list from `GET /api/v1/courses`.
- It loads dates containing agendas with
  `GET /api/v1/calendar/month?year=YYYY&month=M`.
- Selecting a date loads its records with
  `GET /api/v1/calendar/day?date=YYYY-MM-DD`.
- Responses include `timezone: "Asia/Jakarta"`; the API serializes
  timezone-aware timestamps with the WIB offset.
- An empty `data` array means no agenda exists for that day; the page displays
  an empty-date state.

`TUGAS` calendar dates are based on `deadline_dttm`; `KULIAH` dates use
`start_dttm`. The database stores both as `TIMESTAMPTZ`. Course information is
shared with the materials feature through `course_id`; the agenda schema/API
allows `course_id` to be null.

## Creating an agenda

The page supports two agenda types:

- **Assignment (`TUGAS`)**: title and deadline are required; description,
  course, and creator metadata accompany the record. The API uses
  `deadline_dttm`; class start/end/location fields are null.
- **Class (`KULIAH`)**: title, start time, room/location, and creator metadata
  are required. End time and description are optional. The API uses
  `start_dttm` and optional `end_dttm`, not a class deadline.

The frontend validates form data, constructs ISO-8601 timestamps with a WIB
offset, and sends JSON to `POST /api/v1/agendas`. The route checks the request
shape and type-specific rules. The service adapter inserts the agenda and
calculates/inserts future reminders in the same PostgreSQL transaction. On
success, the page refreshes its calendar data.

## Deleting an agenda

The page asks for confirmation before sending
`DELETE /api/v1/agendas/{agenda_id}`. On success it refreshes the selected day
and month. PostgreSQL deletes the agenda; the `reminder.agenda_id` foreign key
uses `ON DELETE CASCADE`, so its associated reminders are removed as well.
There is no agenda edit workflow in the MVP.

## Relevant implementation

- HTTP validation and endpoints: [`api/calendar.py`](../api/calendar.py)
- API-to-database orchestration and reminder creation:
  [`app/services/api_adapters.py`](../app/services/api_adapters.py)
- Calendar and schedule rules: [`app/services/calendar_service.py`](../app/services/calendar_service.py)
- PostgreSQL agenda/course queries: [`app/models/agenda.py`](../app/models/agenda.py)
  and [`app/models/course.py`](../app/models/course.py)
- API contract and examples: [`api.md`](api.md)
