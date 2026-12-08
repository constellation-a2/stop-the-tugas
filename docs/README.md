# Project documentation

This folder contains the system overview and feature-flow guides for Stop The
Tugas. The project is a shared academic planner: it has no login or user
accounts in the MVP.

## Guides

- [Architecture and code flow](architecture.md) — how the browser, Flask API,
  business logic, PostgreSQL, object storage, and Web Push fit together.
- [PyScript frontend](frontend-pyscript.md) — how browser-side Python runs,
  connects to Flask, and compares with JavaScript.
- [ERD and database implementation](database.md) — logical/physical diagrams,
  entity relationships, PostgreSQL schema, migrations, and database access.
- [Reminders and Web Push](reminders.md) — reminder rules, opt-in subscriptions,
  and scheduled delivery.
- [Calendar and agendas](calendar.md) — monthly and daily views, agenda
  creation, and deletion.
- [Materials and PDF uploads](materials-upload.md) — validation, metadata,
  private PDF storage, reading, and deletion.
- [Versioned API reference](api.md) — endpoint contracts, payloads, and errors.
- [Algorithm notes](algoritms/README.md) — existing reminder, calendar, and
  materials algorithm specifications.
- [Flowchart diagrams](flowcharts/) — reminder, calendar, and materials
  diagrams.

## Source of truth

These guides describe the current implementation and the MVP rules documented
in the [project README](../README.md) and [agent/project rules](../AGENTS.md).
The API reference and database migrations define the current API and schema
contracts. If an older algorithm note or design mockup conflicts with those
contracts, follow the canonical MVP rules and implementation.
