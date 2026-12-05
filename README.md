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

## 🚀 Getting Started

### Run Locally (Podman + uv)

Prerequisites: Python 3.11+, [uv](https://docs.astral.sh/uv/), and Podman with `podman-compose`.

1. **Configure environment**

   ```bash
   cp .env.example .env
   ```

   Set values in `.env` (see [`docs/api.md`](docs/api.md#configuration-and-deployment)). For local Postgres started by compose:

   ```env
   DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/stop_the_tugas?sslmode=disable
   ```

   S3 (`S3_*`) is external object storage for materials (leave unconfigured to run without material file storage; related endpoints return `503`). VAPID/`CRON_SECRET` are needed for Web Push/dispatch.

2. **Start PostgreSQL**

   ```bash
   podman-compose up -d db
   ```

3. **Install dependencies and migrate**

   ```bash
   uv venv .venv
   uv pip install --python .venv/bin/python -r requirements.txt
   uv run --python .venv/bin/python -m database.migrate
   # Optional (dev only, not production):
   uv run --python .venv/bin/python -m database.seed
   ```

4. **Run the app**

   ```bash
   uv run --python .venv/bin/python run.py
   ```

   Open `http://127.0.0.1:5000` (`/` redirects to `/pengingat`).

**Run the web app in a container (optional):**

```bash
podman-compose up -d --build
```

`web` serves `http://127.0.0.1:5000` and connects to the `db` container. Stop with `podman-compose down`.

Notes: the app loads `.env` automatically; DB connects only when a DB-backed request is handled. Do not commit `.env`.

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
