# Reminders and Web Push

Reminder behavior is split between agenda-time scheduling, optional browser
subscription, and a protected scheduled dispatch. All schedule calculations
use timezone-aware `Asia/Jakarta` (WIB) values.

For exact module and function call paths, see
[Architecture: file-by-file feature paths](architecture.md#file-by-file-feature-paths).

## Reminder schedule

| Agenda type | Reminder times |
| --- | --- |
| `TUGAS` | H-7, H-3, and H-1 before `deadline_dttm` |
| `KULIAH` | 19:00 WIB on the day before `start_dttm`, and 30 minutes before `start_dttm` |

When a reminder time is already past, it is not added as a pending reminder. A
past-deadline task therefore receives no new pending reminders. The schedule
builder is in [`app/services/reminder_service.py`](../app/services/reminder_service.py);
timestamps are parsed and normalized through
[`app/services/time_service.py`](../app/services/time_service.py).

## Scheduling and persistence flow

When a client creates an agenda:

1. The calendar API validates the agenda type, required task deadline or class
   start/location, and timezone-aware timestamps.
2. The adapter writes the agenda and its future reminders in one PostgreSQL
   transaction.
3. Each reminder row references its agenda. Deleting the agenda removes
   associated reminder rows through the database foreign key's `ON DELETE
   CASCADE` behavior.

Relevant code: [`api/calendar.py`](../api/calendar.py),
[`app/services/api_adapters.py`](../app/services/api_adapters.py),
[`app/services/reminder_service.py`](../app/services/reminder_service.py), and
[`app/models/reminder.py`](../app/models/reminder.py).

## Browser subscription flow

Enabling notifications is optional and does not block calendar or materials
use. On the Pengingat page, the browser:

1. Requests notification permission.
2. Fetches the VAPID public key from
   `GET /api/v1/reminders/vapid-public-key`.
3. Registers the Service Worker and creates a Push API subscription.
4. Sends the subscription endpoint and keys to
   `PUT /api/v1/reminders/subscriptions`.

The backend stores the browser endpoint, `p256dh`, and `auth` values in
`push_subscription`. Disabling notifications removes the endpoint through
`DELETE /api/v1/reminders/subscriptions` and unsubscribes the browser. The
VAPID private key stays on the server and is never sent to the client.

The page's PyScript logic is in
[`app/static/py/reminder.py`](../app/static/py/reminder.py); the notification
handler is [`app/static/js/sw.js`](../app/static/js/sw.js). Subscription
operations are exposed by [`api/reminders.py`](../api/reminders.py).

## Scheduled dispatch flow

The repository's GitHub Actions workflow,
[`reminder-dispatch.yml`](../.github/workflows/reminder-dispatch.yml), runs
every five minutes and sends a GET request to the configured
`REMINDER_DISPATCH_URL` with `Authorization: Bearer <CRON_SECRET>`. The
repository README documents the legacy URL
`/api/reminders/cron/dispatch`, handled by
[`app/routes/reminder.py`](../app/routes/reminder.py). That route checks the
token and calls `app.services.reminder_service.dispatch_due_reminders()`.

The versioned API also exposes
`POST /api/v1/reminders/dispatch` in [`api/reminders.py`](../api/reminders.py).
It checks the same bearer token and invokes
`PostgresApiServices.dispatch_reminders()`. Both route paths delegate delivery
to the configured `PostgresReminderOperations` implementation. Use the
workflow's configured method and URL together; the workflow itself sends GET,
while the versioned endpoint accepts POST.

The PostgreSQL reminder operation then:

1. Opens a transaction and selects due, unclaimed reminders using
   `FOR UPDATE SKIP LOCKED`.
2. Sets `claimed_at` and reads the related agenda/course details and saved
   subscriptions.
3. Commits the claim before attempting delivery.
4. Sends a push payload through the configured VAPID sender. The Service
   Worker displays the payload.

If a push endpoint is expired (`404` or `410`), its subscription is removed. If
no subscription receives a given claimed reminder, the code releases its claim
so a later dispatch can retry it. Delivery failures are counted in the dispatch
summary; a valid dispatch returns `claimed`, `sent`, and `failed` counts.

The row lock and `claimed_at` prevent overlapping scheduled runs from claiming
the same due reminder at once. The database and Web Push/VAPID integration must
be configured for dispatch; otherwise the API reports an unavailable service.
