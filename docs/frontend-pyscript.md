# PyScript frontend: how it works, benefits, and trade-offs

The files under `app/static/py/` are Python frontend code. They run in the
visitor's browser through PyScript and Pyodide; they do **not** run as Flask
routes or on the Flask server. Their HTTP requests go to Flask's `/api/v1`
endpoints, which perform server-side validation and database/storage work.

## What happens when a page loads

1. Flask serves a page route such as `GET /kalender`. The route in
   [`app/routes/pages.py`](../app/routes/pages.py) renders
   [`app/templates/kalender.html`](../app/templates/kalender.html).
2. The template loads the PyScript runtime from the PyScript CDN using a
   `<script type="module">` element, then loads its frontend module with
   `<script type="py" src="...">`.
3. PyScript uses Pyodide, a Python runtime compiled to WebAssembly, to execute
   that Python module inside the browser.
4. The Python module accesses browser features such as the DOM, `fetch`,
   `localStorage`, and Push API through PyScript/Pyodide's JavaScript
   interoperability.
5. To read or change application data, it sends an HTTP request to a Flask API
   endpoint. The browser does not connect directly to PostgreSQL or S3.

```text
GET /kalender
→ Flask page route → HTML template
→ browser loads PyScript runtime and kalender.py
→ Python frontend makes HTTP request
→ Flask /api/v1 blueprint → services/adapters → database or object storage
→ HTTP response → Python frontend updates the page
```

## Frontend files in this project

| File | Browser responsibility | How it connects |
| --- | --- | --- |
| [`app/static/py/kalender.py`](../app/static/py/kalender.py) | Renders monthly/day calendar state, validates the form, and handles agenda create/delete interactions | Uses PyScript's `document`/`window` and `pyfetch` to call `/api/v1/courses`, `/api/v1/calendar/...`, and `/api/v1/agendas`; stores the creator name in browser `localStorage` |
| [`app/static/py/reminder.py`](../app/static/py/reminder.py) | Renders reminder summaries and manages the notification opt-in UI | Uses browser Notification, Service Worker, and Push APIs; calls `/api/v1/calendar/day`, `/api/v1/reminders/vapid-public-key`, and `/api/v1/reminders/subscriptions` |
| [`app/static/py/materials_client.py`](../app/static/py/materials_client.py) | Renders course folders and material cards; handles upload, preview, download, and delete interactions | Uses `window.fetch` and `FormData` to call `/api/v1/courses` and `/api/v1/materials` |
| [`app/static/py/materials_logic.py`](../app/static/py/materials_logic.py) | Browser-independent helpers for parsing API responses, validating metadata/PDF details, and constructing file URLs | Imported by `materials_client.py`; these checks improve feedback but the server validates again |
| [`app/static/js/sw.js`](../app/static/js/sw.js) | Handles push events and displays browser notifications | JavaScript Service Worker; it runs in its own browser worker context, not inside the PyScript module |

The matching templates load the modules: `kalender.html` loads `kalender.py`,
`reminder.html` loads `reminder.py`, and `materials.html` loads
`materials_client.py` plus its `materials_logic.py` dependency. The templates
currently reference different PyScript release versions. The calendar template
also uses a small amount of ordinary JavaScript to register the Service
Worker.

## PyScript Python compared with JavaScript

Both approaches can run frontend logic in the browser, update the DOM, and
make HTTP requests. The key difference is the execution environment: browser
JavaScript runs in the browser's built-in JavaScript engine, while PyScript
loads a Python runtime (Pyodide/WebAssembly) and bridges Python code to
JavaScript browser APIs.

| Topic | PyScript/Python in this project | JavaScript in the browser |
| --- | --- | --- |
| Language/runtime | Python syntax executed by Pyodide after the PyScript runtime loads | JavaScript executed directly by the browser |
| Browser API access | Uses interoperability objects such as `document`, `window`, `FormData`, and `create_proxy` | Uses browser APIs directly |
| Network calls | `pyfetch` or `window.fetch`; requests still go over HTTP to Flask | `fetch`; requests still go over HTTP to Flask |
| Server access | No direct access to Flask's Python objects, database, or server filesystem | Also no direct access to the server's internals |
| Existing project use | Calendar, reminder, and materials UI logic is mostly Python | Service Worker and some template code remain JavaScript |

## Benefits of PyScript here

- **Python frontend code:** Contributors comfortable with Python can implement
  much of the UI logic without writing all of it in JavaScript.
- **Language continuity:** Request-building, validation, and UI state can use
  Python syntax alongside the Flask backend. For example,
  `materials_logic.py` contains browser-side response and upload helper logic.
- **Separation from the backend remains clear:** The browser sends ordinary
  HTTP requests; the Flask API remains responsible for authoritative input
  validation and backend operations.
- **JavaScript remains available:** PyScript does not prevent using browser
  JavaScript directly where appropriate, such as the Service Worker or its
  registration.

## Trade-offs and limitations

- **Runtime startup cost:** The browser must load and initialize PyScript and
  the Python runtime, which adds download and startup work compared with
  JavaScript that the browser already supports natively.
- **Interop is an extra layer:** Browser APIs are JavaScript APIs. Python code
  may need conversions, proxies, or bridge-specific calls; this can be less
  direct than using JavaScript.
- **Runtime/version dependency:** The templates load PyScript from a CDN, and
  the current pages reference different release versions. Runtime availability
  and version consistency therefore affect whether the Python UI starts.
- **Not all Python packages fit the browser:** Code running in Pyodide has
  browser/WebAssembly constraints and cannot assume normal server OS access,
  filesystem access, or native Python extensions.
- **Client checks are not a security boundary:** Users can modify browser code
  or requests. The Flask API must repeat important validation and must never
  trust client-only checks or secrets. This project validates uploaded PDFs on
  the server as well as in the browser.

## When to use each

For the current application, use the existing PyScript modules for the UI
interactions already implemented there, and keep persistence and business
rules on the Flask side. Use JavaScript where browser APIs require it or where
direct browser integration is simpler, as with `sw.js`. Regardless of
frontend language, never put database credentials, VAPID private keys, or
other server secrets in browser code.

For the complete Flask routing and client-to-backend file paths, see
[Architecture and code flow](architecture.md#flask-routes-and-api-blueprints).
