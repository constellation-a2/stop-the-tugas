# 📚 Stop The Tugas

**Stop The Tugas** ([`constellation-a2/stop-the-tugas`](https://github.com/constellation-a2/stop-the-tugas)) is a collaborative academic management web application built with Python to help students track assignment deadlines, receive timely class and deadline reminders, view calendar agendas per date, and organize lecture materials and notes in one place.  
---

## 🎯 MVP Scope

### In Scope (v1)
- **Reminders & Notifications (Team B):**
  - Browser **Web Push Notifications** (via Service Worker, Push API, and VAPID keys) delivered even when the browser tab/window is closed, after the user enables notifications.
  - Automated assignment reminders at **H-7**, **H-3**, and **H-1** before deadlines in **`WIB (Asia/Jakarta)`**; assignments added with fewer days remaining (e.g., H-2) only schedule remaining intervals (e.g., H-1), and past-deadline items trigger no new reminders.
  - Class schedule reminders at **H-1** (e.g., `19:00 WIB` the day before) with course name, time, and room, plus **H-30 minutes** before class start time.
  - Automatic cancellation or recalculation of pending reminders when Team C deletes or modifies an agenda, plus clear empty-date states (e.g., *"Tidak ada tugas atau jadwal kuliah pada tanggal ini"*).
  - Duplicate-delivery prevention during scheduled cron runs via `claimed_at` and PostgreSQL row locking (`FOR UPDATE SKIP LOCKED`) without a separate login system.
- **Calendar & Schedules (Team C):**
  - Open **Create** and **Delete** workflows for assignments (`TUGAS`) and class schedules (`KULIAH`), including title, date & time (start, optional end/deadline), optional description/notes, type, and classroom location (`class_loc`) for classes.
  - Confirmation prompt before deleting an agenda item so accidental deletions are avoided and pending reminders are cancelled cleanly.
  - Monthly calendar view highlighting dates with agendas and daily agenda listings in **`WIB`**.
- **Materials & Notes Repository (Team D):**
  - **CRD** operations (**Create, Read, Delete** without **Update**) for study materials and notes—no editing/updating of files or metadata.
  - Strict validation accepting **`.pdf`** files only (`application/pdf` & PDF header check) up to **10 MB** per file, returning clear errors otherwise.
  - Required metadata: **Course Label** (dropdown shared across Teams B, C, and D), **Title**, and **Creator** (populated via input / browser `localStorage` without login), with preview/download and delete confirmation.

### Out of Scope (No Login & Post-MVP)
- **Authentication / Login System:** Explicitly out of scope for MVP (no user accounts or login flow).
- Editing/updating existing schedules or uploaded materials/metadata (CRD without Update).
- Complex role-based access control (RBAC), multi-level approval workflows, or advanced analytics dashboards.

---

## 🏗️ Tech Stack & Architecture

- **Backend & Web Framework:** Python (Flask)
- **Frontend & Client Logic:** HTML5, CSS3, JavaScript (including Service Worker `sw.js` for Web Push), & PyScript
- **Database:** PostgreSQL hosted on [Neon](https://neon.tech) (modeled with Oracle Data Modeler)
- **Scheduling & Push:** Scheduled cron jobs (`WIB / Asia/Jakarta`), Web Push API, VAPID, & Service Worker
- **File Storage:** PDF files are stored in private S3-compatible Object Storage. Neon PostgreSQL stores material metadata and the API retrieval path in `file_pth`; the API streams files from the bucket. No ephemeral local-disk storage is used in deployment.
- **Deployment:** [Vercel](https://vercel.com/docs/deployments)

The Flask app factory registers the legacy `/api/...` routes and the documented
`/api/v1` API. PostgreSQL, private S3-compatible object storage, and Web Push
adapters are initialized from environment configuration. Database-dependent
endpoints return `503 Service Unavailable` when a required service is missing
or unreachable.

## 🚀 Getting Started (Windows)

### Run Locally

1. **Install dependencies** (requires Python 3.11+; [uv](https://docs.astral.sh/uv/) recommended):

   ```bash
   uv venv .venv
   uv pip install --python .venv/bin/python -r requirements.txt
   ```

   Or with pip:

   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Configure environment**:

   ```bash
   cp .env.example .env
   ```

   Fill required values in `.env`. At minimum, set `DATABASE_URL` for
   database-backed features (Neon: use `sslmode=require`). S3, VAPID, and
   `CRON_SECRET` are needed for materials, Web Push, and reminder dispatch.
   See [`docs/api.md`](docs/api.md#configuration-and-deployment) for details.

3. **Apply database migrations** (when using a PostgreSQL database):

   ```bash
   uv run --python .venv/bin/python -m database.migrate
   # Optional demo data (dev only, do not seed production):
   uv run --python .venv/bin/python -m database.seed
   ```

4. **Start the app**:

   ```bash
   uv run --python .venv/bin/python run.py
   ```

   The app runs at `http://127.0.0.1:5000` by default (`API_HOST`, `API_PORT`,
   `API_DEBUG` in `.env`). Open `/` to be redirected to `/pengingat`.

The app loads `.env` locally but does not connect to PostgreSQL until a
database-backed request. Endpoints that need an unconfigured service return
`503 Service Unavailable`.

### 1. Open the project folder

Open PowerShell and change to the project root. Replace the example path with
the actual location of the project folder on your computer:

```powershell
cd "C:\path\to\stop-the-tugas-main"
Get-ChildItem
```

The project root contains `run.py`, `requirements.txt`, and the `database/`
folder.

### 2. Create a virtual environment and install dependencies

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The main requirements include Flask, the PostgreSQL driver, and pytest. To
install the development linter as well, run:

```powershell
python -m pip install -r requirements-dev.txt
```

If PowerShell blocks activation scripts, allow script execution for the
current PowerShell process only, then activate the environment:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

When activation succeeds, the prompt normally shows `(.venv)`. If you open a
new PowerShell window later, return to the project root and activate `.venv`
again.

#### Common installation issues

- **`py` is not recognized or Python 3.11 is not found:** Install Python 3.11
  and reopen PowerShell. If `python --version` reports Python 3.11, use
  `python -m venv .venv` instead of `py -3.11 -m venv .venv`.
- **Activation is still blocked:** Skip activation and call the virtual
  environment's interpreter directly:

  ```powershell
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  .\.venv\Scripts\python.exe run.py
  ```

- **`pip` is missing or outdated:** Run
  `python -m ensurepip --upgrade`, then
  `python -m pip install --upgrade pip`.
- **Download timeout or package build error:** Check the internet/proxy
  connection and verify Python 3.11 (64-bit), then retry:

  ```powershell
  python -m pip install --upgrade pip setuptools wheel
  python -m pip install --retries 5 --timeout 60 -r requirements.txt
  ```

### 3. Configure local environment variables

Create a local `.env` file from the template and open it:

```powershell
Copy-Item .env.example .env
notepad .env
```

The checked-in `.env.example` contains dummy values for local PostgreSQL and
MinIO-compatible storage. Replace them with the values for services you
actually run. These examples are not production credentials. For Neon, set
`DATABASE_URL` to your PostgreSQL connection string and include
`sslmode=require`:

```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DATABASE?sslmode=require
```

Keep `.env` private. Do not commit it, share it, or put credentials in
screenshots or source code.

Other environment variables:

| Variables | Purpose |
| --- | --- |
| `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_REGION` | S3-compatible PDF storage; required for uploading, viewing, and deleting materials |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_CLAIM_EMAIL` | Web Push notifications |
| `CRON_SECRET` | Authorizes reminder dispatch requests |
| `API_HOST`, `API_PORT`, `API_DEBUG` | Local Flask server settings; defaults are `127.0.0.1`, `5000`, and `false` |

The Flask app loads `.env` automatically. Database migration and seed
commands, however, read `DATABASE_URL` from the PowerShell process environment
and do not load `.env` themselves. In the same PowerShell window, load the
value from `.env` without printing the connection string:

```powershell
$databaseLine = Get-Content .env | Where-Object { $_ -match '^DATABASE_URL=' } | Select-Object -First 1
$env:DATABASE_URL = ($databaseLine -replace '^DATABASE_URL=', '').Trim().Trim('"')
if (-not $env:DATABASE_URL) { throw "DATABASE_URL is empty. Set it in .env first." }
```

Keep this PowerShell window open for the migration and seed commands below.
If `DATABASE_URL` is not configured, pages may load, but database-backed
features will be unavailable. Without S3 settings, PDF material storage and
retrieval will be unavailable. VAPID settings are only needed to test Web Push.
See [API configuration](docs/api.md#configuration-and-deployment) for details.

### 4. Apply the database migration

Use a new or empty development PostgreSQL database for the initial migration.
From the project root, with `.venv` active and `DATABASE_URL` set as above, run:

```powershell
python -m database.migrate
```

The first successful run reports `Applied migrations: 001_initial_schema`.
Later runs report `No pending migrations.` The runner applies
[`database/physical/schema.sql`](database/physical/schema.sql)
transactionally and records the applied version in `stt_schema_migrations`.
It also uses a PostgreSQL advisory lock to prevent concurrent migration runs.

Important:

- Do not use a production database for local development.
- The runner does not adopt a schema that was applied manually without
  migration history. Use a new or empty database in that situation.
- The numbered SQL files in [`migrations/`](migrations/) are the manual,
  table-by-table equivalent. Choose either the Python runner or those SQL
  files; do not apply both to the same database.

### 5. Load optional demo data

After the migration succeeds, load development/demo records:

```powershell
python -m database.seed
```

Seed execution is recorded in `stt_seed_runs`; later runs skip the demo seed
that has already been applied. Do not run this command in production. You can
skip it for an empty database, though some screens will then have no sample
courses or agenda items.

### 6. Start the application

From the project root, run:

```powershell
python run.py
```

Open the app in a browser:

- [http://127.0.0.1:5000](http://127.0.0.1:5000) — redirects to the reminder page
- [http://127.0.0.1:5000/pengingat](http://127.0.0.1:5000/pengingat)
- [http://127.0.0.1:5000/kalender](http://127.0.0.1:5000/kalender)
- [http://127.0.0.1:5000/materi](http://127.0.0.1:5000/materi)

Keep the PowerShell window running while using the app. Press `Ctrl+C` in that
window to stop it. If port 5000 is already in use, change `API_PORT` in `.env`,
restart the app, and use that port in the browser address.

### 7. Run tests (optional)

Open another PowerShell window, change to the project root, activate the
virtual environment, and run:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
```

PostgreSQL integration tests require `TEST_DATABASE_URL` to point to a
separate, isolated test database. Tests requiring it are skipped when it is
not configured. To run only unit tests:

```powershell
python -m pytest tests/unit -v
```

### Troubleshooting

- **`DATABASE_URL must be set before running database commands`:** Set
  `DATABASE_URL` in the same PowerShell window using the commands in step 3.
- **Database connection errors:** Check the host, database name, username,
  password, network access, and (for Neon) `sslmode=require`.
- **Pages load but database data is unavailable:** Check `DATABASE_URL`, apply
  the migration, and run the demo seed if sample data is needed.
- **PDF upload/retrieval fails:** Check the S3-compatible storage variables,
  bucket, and access permissions.
- **`Address already in use`:** Change `API_PORT` in `.env`, restart the
  server, and browse to `127.0.0.1` using the new port.

## ☁️ Deploy to Vercel (Optional)

The project includes [`api/index.py`](api/index.py) as a Python function
entry point. Deployment also requires external PostgreSQL and, if PDF
materials are used, S3-compatible object storage. Do not use a local `.env`
file as the Vercel deployment configuration.

> **Routing requirement:** This project folder currently has no `vercel.json`.
> Before relying on a deployment, configure and verify that requests to `/`,
> `/pengingat`, `/kalender`, `/materi`, and the API paths are routed to the
> Flask application entry point. Without correct routing, the function may
> deploy while pages or API requests return 404. Test a Vercel Preview
> deployment before sharing it or switching production traffic.

1. Push the finalized project to a Git repository that Vercel can access. The
   project root selected in Vercel must contain `api/`, `app/`, `database/`,
   `requirements.txt`, and `run.py`.
2. In the Vercel dashboard, choose **Add New Project** and import the
   repository. Select the branch containing the finalized version. Confirm
   the project root and Python function detection.
3. In **Project Settings > Environment Variables**, add the variables needed
   for Preview and Production:
   - `DATABASE_URL`: production PostgreSQL connection string; use
     `sslmode=require` for Neon.
   - `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`,
     `S3_SECRET_ACCESS_KEY`, and `S3_REGION`: required for PDF materials.
   - `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, and `VAPID_CLAIM_EMAIL`: required
     for Web Push.
   - `CRON_SECRET`: required to authorize reminder dispatch.
   - Set `API_DEBUG=false` in production. `API_HOST` and `API_PORT` are local
     Flask server settings and are normally unnecessary for a Vercel function.

   Never commit credentials or add them to source files.
4. Apply the production database migration as a separate, deliberate
   operation. From a trusted local PowerShell window, temporarily set
   `DATABASE_URL` in your untracked `.env` to the production connection
   string, activate `.venv`, and use the step 3 commands to load it into the
   process environment. Carefully verify the database target, then run:

   ```powershell
   python -m database.migrate
   Remove-Item Env:DATABASE_URL
   ```

   Restore the development `DATABASE_URL` in your local `.env` afterward.
   Do not run `python -m database.seed` against production. Vercel does not
   automatically apply database migrations.
5. Deploy to Preview first. Verify the root page, Flask pages, API routes, and
   any configured database or object-storage features. Check Vercel function
   logs if a request fails.
6. After Preview and routing are verified, deploy the reviewed commit to
   Production. Redeploy after changing environment variables.

Web Push and scheduled reminder dispatch require additional setup. Configure
VAPID variables and `CRON_SECRET`, then configure a scheduler to call
`POST /api/v1/reminders/dispatch` with an
`Authorization: Bearer <CRON_SECRET>` header. Do not expose the secret in
client-side code. A cron secret alone does not schedule jobs; configure and
verify scheduled-job support separately.

## 🗄️ Database Design (ERD & Physical Model)

Database artifacts created in **Oracle Data Modeler** and adapted for
**PostgreSQL (Neon)** are stored in the `database/` directory:

- **ERD & Oracle Data Modeler Project:** [`database/ERD.dmd`](database/ERD.dmd),
  its project files under [`database/ERD/`](database/ERD/), and the exported
  diagrams [`database/Logical.png`](database/Logical.png) and
  [`database/Physical.png`](database/Physical.png).
- **Physical Schema (DDL):** [`database/physical/schema.sql`](database/physical/schema.sql)
  is the consolidated reference; per-table SQL files are under
  [`migrations/`](migrations/).
- **Database Notes:** See [`database/README.md`](database/README.md) for
  transactionality, `TIMESTAMPTZ` / WIB handling, reminder cascade cleanup,
  and cron locking.

---

## 🎨 UI/UX & Flowchart/Algorithm Documentation

### UI/UX Team
- **Design Source:** The current design files are organized under
  [`design/calender/`](design/calender/), [`design/homepage/`](design/homepage/),
  and [`design/upload/`](design/upload/), with the overview in
  [`design/stop-the-tugas.html`](design/stop-the-tugas.html).
- **Core MVP States to Document:** Monthly calendar markers, daily schedule view & empty-date message, agenda/material delete confirmation prompts, PDF `.pdf` / `<= 10 MB` validation feedback, and Web Push opt-in prompt.

### Flowchart & Algorithm Team
- **Detailed Specs & Diagrams:** The algorithm notes are in
  [`docs/algoritms/README.md`](docs/algoritms/README.md), and the diagrams are
  under [`docs/flowcharts/`](docs/flowcharts/). The folder name `algoritms`
  reflects the spelling currently used in this branch.
- **Core Flows Covered:** `WIB` reminder calculation (`H-7`, `H-3`, `H-1`, `H-1 19:00 WIB`, `H-30M`), agenda update/delete reminder sync, `FOR UPDATE SKIP LOCKED` + `claimed_at` cron dispatch, calendar queries, and CRD PDF validation.

---

## 📌 Project Management (GitHub Project & Milestones)

We coordinate work across **Team B**, **Team C**, **Team D**, **UI/UX**, and **Flowchart/Algorithm** using **GitHub Projects** and **GitHub Milestones**:

- **GitHub Project Board:** Track tasks across columns (`Backlog`, `Ready`, `In Progress`, `In Review / Testing`, `Done`) with fields/labels for team ownership (`team-b`, `team-c`, `team-d`, `ui-ux`, `algo-flowchart`, `db`) and priority (`P0`, `P1`, `P2`).
- **Milestones:** Group issues by delivery checkpoint (e.g., *M1: ERD, Schema & Specs*, *M2: Core CRUD/CRD & UI*, *M3: Web Push, Cron & Integration*, *M4: MVP QA & Demo*) and mark `blocked` issues early during check-ins.

---

## 📁 Project Structure

- [`.github/`](.github/)
  - [`ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/) — Bug report, task, and issue configuration templates
  - [`workflows/`](.github/workflows/)
    - [`ci.yml`](.github/workflows/ci.yml) — Ruff and pytest checks on pushes and pull requests to `main` and `dev`
- [`api/`](api/) — Flask API blueprints and serverless entry point
  - [`index.py`](api/index.py) — Vercel Python function entry point
  - [`calendar.py`](api/calendar.py), [`courses.py`](api/courses.py), [`materials.py`](api/materials.py), [`reminders.py`](api/reminders.py) — `/api/v1` API routes
- [`app/`](app/)
  - [`__init__.py`](app/__init__.py) — Flask factory and registration of legacy and `/api/v1` routes
  - [`models/`](app/models/) — PostgreSQL data access, models, and repositories
  - [`services/api_adapters.py`](app/services/api_adapters.py) — PostgreSQL adapters for `/api/v1`
  - [`routes/`](app/routes/)
    - [`pages.py`](app/routes/pages.py) — HTML page routes
    - [`reminder.py`](app/routes/reminder.py) — Push subscription and reminder endpoints (Team B)
    - [`calendar.py`](app/routes/calendar.py) — Calendar and agenda endpoints (Team C)
    - [`materials.py`](app/routes/materials.py) — Materials and PDF endpoints (Team D)
  - [`services/`](app/services/) — Business logic, adapters, storage, and push dispatch
  - [`static/`](app/static/)
    - [`css/`](app/static/css/) — Stylesheets
    - [`js/`](app/static/js/) — Service Worker (`sw.js`)
    - [`py/`](app/static/py/) — PyScript client modules for calendar, reminders, and materials
  - [`templates/`](app/templates/) — HTML templates for the app pages
- [`database/`](database/)
  - [`ERD/`](database/ERD/) — Oracle Data Modeler project files (directory name is uppercase)
  - [`physical/`](database/physical/) — Consolidated schema reference and demo seed (`schema.sql`, `seed.sql`)
  - [`migrate.py`](database/migrate.py), [`seed.py`](database/seed.py), and [`_runner.py`](database/_runner.py) — PostgreSQL migration and seed runners
  - [`README.md`](database/README.md) — Database setup and command instructions
- [`design/`](design/) — UI/UX overview and screen references in `calender/`, `homepage/`, and `upload/`
- [`docs/`](docs/) — API reference, algorithm notes (`algoritms/`), and flowcharts (`flowcharts/`)
- [`migrations/`](migrations/) — Ordered per-table PostgreSQL migrations
- [`requirements-dev.txt`](requirements-dev.txt) — Test and lint dependencies, including pinned Ruff
- [`tests/`](tests/)
  - [`conftest.py`](tests/conftest.py) — Shared pytest fixtures
  - [`unit/`](tests/unit/) — Unit tests for WIB reminders, calendar rules, and PDF validation
  - [`integration/`](tests/integration/) — Integration tests for app and PostgreSQL-backed routes
- [`AGENTS.md`](AGENTS.md) — AI coding agent guidelines and Python best practices
- [`.env.example`](.env.example) — Example environment variables (PostgreSQL, S3-compatible storage, API/server, VAPID, cron secret)
- [`requirements.txt`](requirements.txt) — Python dependencies
- [`run.py`](run.py) — Local Flask development server entry point
- [`pytest.ini`](pytest.ini) — pytest configuration
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — Contribution, branching, & team workflow guidelines
- [`LICENSE`](LICENSE) — Usage & non-commercial license terms
- [`README.md`](README.md) — Project documentation

---

## 🤝 Contributing

We welcome contributions from all team members and collaborators. Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening an issue or pull request for details on:
* Branch naming conventions, Git workflow, and GitHub Project / Milestone updates
* Module ownership and boundaries across **UI/UX**, **Database Engineering**, **Flowchart/Algorithm**,  **Team B**, **Team C**, and **Team D**
* Testing checklists, WIB (Asia/Jakarta) time handling, and security/privacy rules (never commit .env, VAPID private keys, credentials, or copyrighted files)
---

## 📄 License

This project is maintained by **`constellation-a2`** for academic and educational purposes.
See [`LICENSE`](LICENSE) for full details.
