"""Calendar and agenda API routes (Team C)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from flask import Blueprint, jsonify, request

try:
    from .common import (
        error_response,
        invoke_adapter,
        require_adapter,
        require_json_object,
        success_response,
        unavailable,
    )
except ImportError:
    from common import (
        error_response,
        invoke_adapter,
        require_adapter,
        require_json_object,
        success_response,
        unavailable,
    )


VALID_AGENDA_TYPES = {"TUGAS", "KULIAH"}


def parse_iso_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone offset")
    return parsed


def validate_agenda_payload(payload: dict[str, Any]):
    agenda_type = payload.get("agenda_typ", payload.get("agenda_type"))
    title = payload.get("title")

    if agenda_type not in VALID_AGENDA_TYPES:
        return None, error_response("validation_error", "agenda_type harus TUGAS atau KULIAH.", 400)
    if not isinstance(title, str) or not title.strip():
        return None, error_response("validation_error", "title wajib diisi.", 400)
    if not isinstance(payload.get("creator"), str) or not payload["creator"].strip():
        return None, error_response("validation_error", "creator wajib diisi.", 400)

    course_id = payload.get("course_id")
    course_label = payload.get("course_label")
    if course_id is not None and (
        isinstance(course_id, bool) or not isinstance(course_id, (int, str))
    ):
        return None, error_response("validation_error", "course_id harus integer.", 400)
    if course_id is None and course_label is not None and (
        not isinstance(course_label, str) or not course_label.strip()
    ):
        return None, error_response("validation_error", "course_label tidak valid.", 400)

    if agenda_type == "TUGAS":
        due_at = payload.get("deadline_dttm", payload.get("due_at"))
        if not isinstance(due_at, str):
            return None, error_response("validation_error", "deadline_dttm wajib diisi.", 400)
        try:
            parse_iso_datetime(due_at)
        except (TypeError, ValueError):
            return None, error_response("bad_request", "deadline_dttm harus ISO-8601 dengan timezone offset.", 400)
    else:
        starts_at = payload.get("start_dttm", payload.get("starts_at"))
        class_loc = payload.get("class_loc")
        if not isinstance(starts_at, str):
            return None, error_response("validation_error", "start_dttm wajib diisi.", 400)
        if not isinstance(class_loc, str) or not class_loc.strip():
            return None, error_response("validation_error", "class_loc wajib diisi.", 400)
        try:
            parse_iso_datetime(starts_at)
            end_value = payload.get("end_dttm", payload.get("ends_at"))
            if end_value is not None:
                if not isinstance(end_value, str):
                    raise ValueError("end_dttm must be a string")
                parse_iso_datetime(end_value)
        except (TypeError, ValueError):
            return None, error_response(
                "bad_request",
                "start_dttm/end_dttm harus ISO-8601 dengan timezone offset.",
                400,
            )
    return payload, None


def create_blueprint(services: Any) -> Blueprint:
    blueprint = Blueprint("calendar_v1", __name__)

    @blueprint.get("/api/v1/courses")
    def courses():
        handler = require_adapter(services, "list_courses")
        if handler is None:
            return unavailable()
        data, failure = invoke_adapter(handler)
        if failure is not None:
            return failure
        return success_response(data)

    @blueprint.get("/api/v1/calendar/month")
    def calendar_month():
        try:
            year = int(request.args.get("year", ""))
            month = int(request.args.get("month", ""))
        except (TypeError, ValueError):
            return error_response("bad_request", "year dan month harus berupa integer.", 400)
        if year < 1 or year > 9999 or month < 1 or month > 12:
            return error_response("validation_error", "year harus 1-9999 dan month harus 1-12.", 400)

        handler = require_adapter(services, "list_agendas_month")
        if handler is None:
            return unavailable()
        data, failure = invoke_adapter(handler, year, month)
        if failure is not None:
            return failure
        return jsonify({"data": data, "timezone": "Asia/Jakarta"})

    @blueprint.get("/api/v1/calendar/day")
    def calendar_day():
        date_value = request.args.get("date")
        if not date_value:
            return error_response("bad_request", "date wajib diisi.", 400)
        try:
            date.fromisoformat(date_value)
        except ValueError:
            return error_response("bad_request", "date harus berformat YYYY-MM-DD.", 400)

        handler = require_adapter(services, "list_agendas_day")
        if handler is None:
            return unavailable()
        data, failure = invoke_adapter(handler, date_value)
        if failure is not None:
            return failure
        return jsonify({"data": data, "timezone": "Asia/Jakarta"})

    @blueprint.post("/api/v1/agendas")
    def create_agenda():
        payload = require_json_object()
        if payload is None:
            return error_response("invalid_json", "Request JSON tidak valid.", 400)
        payload, validation_error = validate_agenda_payload(payload)
        if validation_error is not None:
            return validation_error

        handler = require_adapter(services, "create_agenda")
        if handler is None:
            return unavailable()
        try:
            agenda, failure = invoke_adapter(handler, payload)
        except ValueError as exc:
            return error_response("validation_error", str(exc), 400)
        if failure is not None:
            return failure
        return success_response(agenda, 201)

    @blueprint.delete("/api/v1/agendas/<int:agenda_id>")
    def delete_agenda(agenda_id: int):
        handler = require_adapter(services, "delete_agenda")
        if handler is None:
            return unavailable()
        deleted, failure = invoke_adapter(handler, str(agenda_id))
        if failure is not None:
            return failure
        if deleted is False:
            return error_response("not_found", "Agenda tidak ditemukan.", 404)
        return success_response({"deleted": True})

    return blueprint
