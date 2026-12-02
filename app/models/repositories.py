"""PostgreSQL repository implementations for the application services."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.models import agenda as agenda_model
from app.models import course as course_model
from app.models import db
from app.models import material as material_model
from app.models import push_subscription as subscription_model
from app.models import reminder as reminder_model
from app.services.calendar_service import Agenda
from app.services.errors import ServiceUnavailableError
from app.services.materials_service import Material, MaterialFile
from app.services.push_dispatch import PushDeliveryError, PushSender
from app.services.reminder_service import Reminder

ConnectionFactory = Callable[[], db.Connection]
WIB = ZoneInfo("Asia/Jakarta")


@contextmanager
def _connection(connection_factory: ConnectionFactory) -> Iterator[db.Connection]:
    connection = connection_factory()
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def _transaction(connection_factory: ConnectionFactory) -> Iterator[db.Connection]:
    with _connection(connection_factory) as connection, db.transaction(connection):
        yield connection


def _agenda_from_row(row: Mapping[str, Any]) -> Agenda | None:
    event_at = row["start_dttm"] or row["deadline_dttm"]
    if event_at is None:
        return None
    return Agenda(
        id=str(row["agenda_id"]),
        title=row["title"],
        kind=row["agenda_typ"],
        start_at=event_at,
        end_at=row["end_dttm"],
        description=row["description"],
        class_loc=row["class_loc"],
        deadline_at=row["deadline_dttm"],
        course_id=row["course_id"],
        creator=row["creator"],
    )


def _material_from_row(row: Mapping[str, Any]) -> Material:
    return Material(
        id=str(row["material_id"]),
        course_label=row["course_name"],
        title=row["title"],
        creator=row["creator"],
        file_name=row["file_nm"],
        content_type=row["mime_type"],
        size_bytes=row["file_sz"],
        storage_key=row["file_pth"],
        course_id=row["course_id"],
        course_code=row["course_code"],
        uploaded_at=row["uploaded_at"],
    )


class PostgresCalendarRepository:
    """Persist calendar agenda operations in PostgreSQL."""

    def __init__(self, connection_factory: ConnectionFactory) -> None:
        self._connection_factory = connection_factory

    def list_agendas(self) -> Sequence[Agenda]:
        with _connection(self._connection_factory) as connection:
            rows = agenda_model.list_agendas(connection)
        return [agenda for row in rows if (agenda := _agenda_from_row(row)) is not None]

    def create_agenda(self, agenda: Agenda) -> Agenda:
        if not agenda.creator.strip():
            raise ValueError("Agenda creator is required.")

        with _transaction(self._connection_factory) as connection:
            row = agenda_model.create_agenda(
                connection,
                title=agenda.title,
                agenda_typ=agenda.kind,
                creator=agenda.creator,
                course_id=agenda.course_id,
                description=agenda.description,
                start_dttm=agenda.start_at if agenda.kind == "KULIAH" else None,
                end_dttm=agenda.end_at,
                deadline_dttm=(
                    agenda.deadline_at or agenda.start_at
                    if agenda.kind == "TUGAS"
                    else None
                ),
                class_loc=agenda.class_loc,
            )
            result = agenda_model.get_agenda(connection, row["agenda_id"])

        if result is None:
            raise RuntimeError("Created agenda could not be loaded.")
        created = _agenda_from_row(result)
        if created is None:
            raise RuntimeError("Created agenda has no calendar event time.")
        return created

    def delete_agenda(self, agenda_id: str) -> bool:
        with _transaction(self._connection_factory) as connection:
            return agenda_model.delete_agenda(connection, int(agenda_id))


class PostgresReminderRepository:
    """Persist and claim agenda reminders in PostgreSQL."""

    def __init__(self, connection_factory: ConnectionFactory) -> None:
        self._connection_factory = connection_factory

    def replace_pending_reminders(
        self, agenda_id: str, reminders: Sequence[Reminder]
    ) -> None:
        with _transaction(self._connection_factory) as connection:
            reminder_model.delete_pending_reminders(connection, int(agenda_id))
            reminder_model.create_reminders(
                connection,
                int(agenda_id),
                [(item.kind, item.scheduled_at) for item in reminders],
            )

    def cancel_pending_reminders(self, agenda_id: str) -> None:
        with _transaction(self._connection_factory) as connection:
            reminder_model.delete_pending_reminders(connection, int(agenda_id))

    def claim_due_reminders(self, *, now: datetime, limit: int) -> Sequence[Reminder]:
        del now
        with _transaction(self._connection_factory) as connection:
            rows = reminder_model.claim_due_reminders(connection, limit)
        return [
            Reminder(
                agenda_id=str(row["agenda_id"]),
                kind=row["reminder_typ"],
                scheduled_at=row["scheduled_at"],
            )
            for row in rows
        ]


class PostgresMaterialsRepository:
    """Persist material metadata in PostgreSQL and bytes in object storage."""

    def __init__(
        self,
        connection_factory: ConnectionFactory,
        storage: Any | None,
    ) -> None:
        self._connection_factory = connection_factory
        self._storage = storage

    def list_materials(self, course_label: str | None = None) -> Sequence[Material]:
        with _connection(self._connection_factory) as connection:
            course_id = None
            if course_label:
                course = course_model.get_course_by_label(connection, course_label)
                if course is None:
                    return []
                course_id = course["course_id"]
            rows = material_model.list_materials(connection, course_id)
        return [_material_from_row(row) for row in rows]

    def list_materials_by_course_id(self, course_id: int) -> Sequence[Material]:
        with _connection(self._connection_factory) as connection:
            rows = material_model.list_materials(connection, course_id)
        return [_material_from_row(row) for row in rows]

    def create_material(
        self,
        *,
        course_label: str,
        course_id: int | None = None,
        title: str,
        creator: str,
        file_name: str,
        content_type: str,
        size_bytes: int,
        content: bytes,
    ) -> Material:
        storage = self._require_storage()
        storage_key = f"materials/{uuid.uuid4().hex}.pdf"
        with _transaction(self._connection_factory) as connection:
            course = (
                course_model.get_course(connection, course_id)
                if course_id is not None
                else course_model.get_course_by_label(connection, course_label)
            )
            if course is None:
                raise ValueError("Selected course does not exist.")
            row = material_model.create_material(
                connection,
                title=title,
                file_nm=file_name,
                file_pth=storage_key,
                file_sz=size_bytes,
                mime_type=content_type,
                course_id=course["course_id"],
                creator=creator,
            )
            storage.upload(storage_key, content)
            full_row = material_model.get_material(connection, row["material_id"])

        if full_row is None:
            raise RuntimeError("Created material could not be loaded.")
        return _material_from_row(full_row)

    def get_material(self, material_id: str) -> Material | None:
        with _connection(self._connection_factory) as connection:
            row = material_model.get_material(connection, int(material_id))
        return _material_from_row(row) if row is not None else None

    def get_material_file(self, material_id: str) -> MaterialFile | None:
        storage = self._require_storage()
        with _connection(self._connection_factory) as connection:
            row = material_model.get_material(connection, int(material_id))
        if row is None:
            return None
        return MaterialFile(
            file_name=row["file_nm"],
            content=storage.download(row["file_pth"]),
        )

    def delete_material(self, material_id: str) -> bool:
        storage = self._require_storage()
        with _transaction(self._connection_factory) as connection:
            row = material_model.get_material(connection, int(material_id))
            if row is None:
                return False
            storage.delete(row["file_pth"])
            deleted = material_model.delete_material(connection, int(material_id))
            return deleted is not None

    def _require_storage(self) -> Any:
        if self._storage is None:
            raise ServiceUnavailableError("S3-compatible storage is not configured.")
        return self._storage


class PostgresReminderOperations:
    """Persist subscriptions and dispatch due reminders through Web Push."""

    def __init__(
        self,
        connection_factory: ConnectionFactory,
        push_sender: PushSender | None,
        *,
        claim_limit: int = 100,
    ) -> None:
        self._connection_factory = connection_factory
        self._push_sender = push_sender
        self._claim_limit = claim_limit

    def save_subscription(
        self, endpoint: str, p256dh: str, auth: str
    ) -> Mapping[str, Any]:
        with _transaction(self._connection_factory) as connection:
            return subscription_model.save_subscription(
                connection, endpoint=endpoint, p256dh=p256dh, auth=auth
            )

    def remove_subscription(self, endpoint: str) -> bool:
        with _transaction(self._connection_factory) as connection:
            return subscription_model.delete_subscription_by_endpoint(
                connection, endpoint
            )

    def dispatch_due_reminders(self) -> Mapping[str, object]:
        if self._push_sender is None:
            raise ServiceUnavailableError("VAPID Web Push is not configured.")

        with _transaction(self._connection_factory) as connection:
            reminders = reminder_model.claim_due_reminders(
                connection, self._claim_limit
            )
            subscriptions = subscription_model.list_subscriptions(connection)

        sent = 0
        failed = 0
        expired_endpoints: set[str] = set()
        for reminder in reminders:
            delivered = False
            for subscription in subscriptions:
                endpoint = subscription["endpoint"]
                if endpoint in expired_endpoints:
                    continue
                try:
                    self._push_sender(
                        subscription, json.dumps(self._push_payload(reminder))
                    )
                except PushDeliveryError as exc:
                    if exc.status_code in (404, 410):
                        self.remove_subscription(endpoint)
                        expired_endpoints.add(endpoint)
                else:
                    delivered = True

            if delivered:
                sent += 1
            else:
                failed += 1
                self._release_claim(reminder["reminder_id"])

        return {"claimed": len(reminders), "sent": sent, "failed": failed}

    def _release_claim(self, reminder_id: int) -> None:
        with _transaction(self._connection_factory) as connection:
            reminder_model.release_claim(connection, reminder_id)

    @staticmethod
    def _push_payload(reminder: Mapping[str, Any]) -> dict[str, str]:
        course = reminder.get("course_name") or "Stop The Tugas"
        location = reminder.get("class_loc")
        start_at = reminder.get("start_dttm")
        start_time = (
            start_at.astimezone(WIB).strftime("%H:%M WIB")
            if isinstance(start_at, datetime)
            else None
        )
        return {
            "title": reminder["title"],
            "body": " - ".join(
                part
                for part in (
                    reminder["reminder_typ"],
                    course,
                    location,
                    start_time,
                )
                if part
            ),
            "url": "/",
        }
