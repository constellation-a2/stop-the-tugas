"""Adapters exposing PostgreSQL services through the versioned API contract."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

from app.models import agenda as agenda_model
from app.models import course as course_model
from app.models import db
from app.models import reminder as reminder_model
from app.models.repositories import (
    ConnectionFactory,
    PostgresMaterialsRepository,
    PostgresReminderOperations,
)
from app.services import materials_service
from app.services.reminder_service import build_reminders
from app.services.time_service import parse_datetime, to_wib


def _serialize(value: Any) -> Any:
    if isinstance(value, datetime):
        return to_wib(value).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    return value


def _material_payload(material: materials_service.Material) -> dict[str, Any]:
    return {
        "material_id": int(material.id),
        "title": material.title,
        "file_nm": material.file_name,
        "file_pth": material.storage_key,
        "file_sz": material.size_bytes,
        "mime_type": material.content_type,
        "uploaded_at": (
            to_wib(material.uploaded_at).isoformat()
            if material.uploaded_at is not None
            else None
        ),
        "course_id": material.course_id,
        "course_code": material.course_code,
        "course_name": material.course_label,
        "creator": material.creator,
    }


class PostgresApiServices:
    """Provide concrete handlers used by the `/api/v1` Flask blueprints."""

    def __init__(
        self,
        connection_factory: ConnectionFactory,
        materials_repository: PostgresMaterialsRepository,
        reminder_operations: PostgresReminderOperations,
    ) -> None:
        self._connection_factory = connection_factory
        self._materials_repository = materials_repository
        self._reminder_operations = reminder_operations

    def list_courses(self) -> list[dict[str, Any]]:
        with self._connection_factory() as connection:
            return _serialize(course_model.list_courses(connection))

    def list_agendas_month(self, year: int, month: int) -> list[str]:
        with self._connection_factory() as connection:
            days = agenda_model.list_dates_with_agenda(connection, year, month)
        return [day.isoformat() for day in days]

    def list_agendas_day(self, date_value: str) -> list[dict[str, Any]]:
        selected_date = date.fromisoformat(date_value)
        with self._connection_factory() as connection:
            rows = agenda_model.list_agendas_on_date(connection, selected_date)
        return _serialize(rows)

    def create_agenda(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        agenda_type = payload.get("agenda_typ", payload.get("agenda_type"))
        title = payload.get("title")
        creator = payload.get("creator")
        description = payload.get("description")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title wajib diisi.")
        if not isinstance(creator, str) or not creator.strip():
            raise ValueError("creator wajib diisi.")
        if description is not None and not isinstance(description, str):
            raise ValueError("description harus berupa teks.")

        course_id = self._course_id(payload)
        class_loc = payload.get("class_loc")
        if agenda_type == "TUGAS":
            due_value = payload.get("deadline_dttm", payload.get("due_at"))
            if not isinstance(due_value, str):
                raise ValueError("deadline_dttm wajib diisi untuk TUGAS.")
            deadline = parse_datetime(due_value)
            starts = ends = None
            event_at = deadline
        elif agenda_type == "KULIAH":
            start_value = payload.get("start_dttm", payload.get("starts_at"))
            end_value = payload.get("end_dttm", payload.get("ends_at"))
            if not isinstance(start_value, str):
                raise ValueError("start_dttm wajib diisi untuk KULIAH.")
            if not isinstance(class_loc, str) or not class_loc.strip():
                raise ValueError("class_loc wajib diisi untuk KULIAH.")
            if end_value is not None and not isinstance(end_value, str):
                raise ValueError("end_dttm harus berupa timestamp.")
            starts = parse_datetime(start_value)
            ends = parse_datetime(end_value) if isinstance(end_value, str) else None
            if ends is not None and ends < starts:
                raise ValueError("end_dttm tidak boleh lebih awal dari start_dttm.")
            event_at = starts
            deadline = None
        else:
            raise ValueError("agenda_typ harus TUGAS atau KULIAH.")

        with self._connection_factory() as connection, db.transaction(connection):
            row = agenda_model.create_agenda(
                connection,
                title=title.strip(),
                agenda_typ=agenda_type,
                creator=creator.strip(),
                course_id=course_id,
                description=description,
                start_dttm=starts,
                end_dttm=ends,
                deadline_dttm=deadline,
                class_loc=class_loc.strip() if isinstance(class_loc, str) else None,
            )
            reminders = build_reminders(str(row["agenda_id"]), agenda_type, event_at)
            reminder_model.create_reminders(
                connection,
                row["agenda_id"],
                [(item.kind, item.scheduled_at) for item in reminders],
            )
            result = agenda_model.get_agenda(connection, row["agenda_id"])

        if result is None:
            raise RuntimeError("Agenda dibuat tetapi tidak dapat dibaca kembali.")
        return _serialize(result)

    def delete_agenda(self, agenda_id: str) -> bool:
        with self._connection_factory() as connection, db.transaction(connection):
            return agenda_model.delete_agenda(connection, int(agenda_id))

    def list_materials(
        self,
        course_filter: str | None = None,
    ) -> list[dict[str, Any]]:
        if course_filter is not None and course_filter.isdecimal():
            try:
                identifier = int(course_filter)
            except ValueError as exc:
                raise ValueError("course_id harus berupa integer.") from exc
            materials = self._materials_repository.list_materials_by_course_id(
                identifier
            )
        else:
            materials = self._materials_repository.list_materials(course_filter)
        return [_material_payload(item) for item in materials]

    def upload_material(self, **payload: Any) -> dict[str, Any]:
        uploaded = payload.get("file")
        if uploaded is None:
            raise ValueError("File PDF wajib diunggah.")
        course_label = payload.get("course_label")
        course_id = payload.get("course_id")
        selected_course_id = None
        if course_id is not None:
            try:
                selected_course_id = int(course_id)
                with self._connection_factory() as connection:
                    course = course_model.get_course(connection, selected_course_id)
            except (TypeError, ValueError) as exc:
                raise ValueError("course_id harus berupa integer.") from exc
            if course is None:
                raise ValueError("Mata kuliah tidak ditemukan.")
            course_label = course["course_name"]
        if not isinstance(course_label, str) or not course_label.strip():
            raise ValueError("course_id wajib diisi.")

        content = uploaded.read()
        material = materials_service.create_material(
            self._materials_repository,
            course_label=course_label,
            course_id=selected_course_id,
            title=payload.get("title", ""),
            creator=payload.get("creator", ""),
            file_name=uploaded.filename or "",
            content_type=uploaded.mimetype or "",
            content=content,
        )
        return _material_payload(material)

    def get_material(self, material_id: str) -> dict[str, Any] | None:
        material = self._materials_repository.get_material(material_id)
        return _material_payload(material) if material is not None else None

    def get_material_file(self, material_id: str) -> tuple[bytes, str] | None:
        stored = self._materials_repository.get_material_file(material_id)
        if stored is None:
            return None
        return stored.content, stored.file_name

    def delete_material(self, material_id: str) -> bool:
        return self._materials_repository.delete_material(material_id)

    def save_subscription(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        keys = payload.get("keys")
        if isinstance(keys, dict):
            p256dh = keys.get("p256dh")
            auth = keys.get("auth")
        else:
            p256dh = payload.get("p256dh")
            auth = payload.get("auth")
        endpoint = payload.get("endpoint")
        if not all(isinstance(item, str) and item for item in (endpoint, p256dh, auth)):
            raise ValueError("endpoint, p256dh, dan auth wajib diisi.")
        return _serialize(
            dict(self._reminder_operations.save_subscription(endpoint, p256dh, auth))
        )

    def delete_subscription(self, endpoint: str) -> bool:
        return self._reminder_operations.remove_subscription(endpoint)

    def dispatch_reminders(self) -> dict[str, object]:
        return dict(self._reminder_operations.dispatch_due_reminders())

    def _course_id(self, payload: Mapping[str, Any]) -> int | None:
        course_id = payload.get("course_id")
        if course_id is not None:
            if isinstance(course_id, bool):
                raise ValueError("course_id harus berupa integer.")
            if isinstance(course_id, int):
                identifier = course_id
            elif isinstance(course_id, str) and course_id.isdecimal():
                identifier = int(course_id)
            else:
                raise ValueError("course_id harus berupa integer.")
            with self._connection_factory() as connection:
                course = course_model.get_course(connection, identifier)
            if course is None:
                raise ValueError("Mata kuliah tidak ditemukan.")
            return identifier

        course_label = payload.get("course_label")
        if isinstance(course_label, str) and course_label.strip():
            with self._connection_factory() as connection:
                course = course_model.get_course_by_label(
                    connection, course_label.strip()
                )
            if course is None:
                raise ValueError("Mata kuliah tidak ditemukan.")
            return int(course["course_id"])
        return None
