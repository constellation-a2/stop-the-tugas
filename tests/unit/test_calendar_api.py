from __future__ import annotations

import pytest


def test_list_courses(client, services):
    services.list_courses = lambda: [
        {"course_id": 5, "course_code": "SVRI261105", "course_name": "Basis Data"}
    ]

    response = client.get("/api/v1/courses")

    assert response.status_code == 200
    assert response.get_json()["data"][0]["course_code"] == "SVRI261105"


def test_month_calendar(client, services):
    services.list_agendas_month = lambda year, month: ["2026-12-10"]

    response = client.get("/api/v1/calendar/month?year=2026&month=12")

    assert response.status_code == 200
    assert response.get_json() == {
        "data": ["2026-12-10"],
        "timezone": "Asia/Jakarta",
    }


def test_month_calendar_rejects_invalid_range(client):
    response = client.get("/api/v1/calendar/month?year=10000&month=12")

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_day_calendar_empty(client, services):
    services.list_agendas_day = lambda date: []

    response = client.get("/api/v1/calendar/day?date=2026-12-11")

    assert response.status_code == 200
    assert response.get_json() == {"data": [], "timezone": "Asia/Jakarta"}


def test_create_assignment(client, services):
    def create(payload):
        assert payload["agenda_typ"] == "TUGAS"
        return {
            "agenda_id": 11,
            "agenda_typ": "TUGAS",
            "title": payload["title"],
            "deadline_dttm": payload["deadline_dttm"],
            "course_id": payload.get("course_id"),
            "creator": payload["creator"],
        }

    services.create_agenda = create
    response = client.post(
        "/api/v1/agendas",
        json={
            "agenda_typ": "TUGAS",
            "title": "Laporan praktikum",
            "deadline_dttm": "2026-12-15T23:59:00+07:00",
            "course_id": 5,
            "creator": "Ari",
        },
    )

    assert response.status_code == 201
    assert response.get_json()["data"]["agenda_typ"] == "TUGAS"


def test_create_assignment_rejects_missing_deadline(client):
    response = client.post(
        "/api/v1/agendas",
        json={"agenda_typ": "TUGAS", "title": "Tugas", "creator": "Ari"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_create_class_rejects_end_before_start(client):
    response = client.post(
        "/api/v1/agendas",
        json={
            "agenda_typ": "KULIAH",
            "title": "Kuliah Basis Data",
            "start_dttm": "2026-12-11T10:55:00+07:00",
            "end_dttm": "2026-12-11T09:15:00+07:00",
            "class_loc": "HU 208",
            "creator": "Ari",
        },
    )

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_delete_agenda_not_found(client, services):
    services.delete_agenda = lambda agenda_id: False

    response = client.delete("/api/v1/agendas/999")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"


def test_calendar_adapter_unavailable(client):
    response = client.get("/api/v1/calendar/month?year=2026&month=12")

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "service_unavailable"


@pytest.mark.parametrize("field, limit", [("title", 200), ("class_loc", 100)])
@pytest.mark.parametrize("extra", [0, 1])
def test_agenda_field_length(client, services, field, limit, extra):
    calls = []
    services.create_agenda = lambda payload: calls.append(payload) or {"agenda_id": 1}
    value = "\U0001f4da" * (limit + extra)
    payload = {
        "agenda_typ": "KULIAH",
        "title": "Kuliah",
        "start_dttm": "2026-12-11T10:55:00+07:00",
        "class_loc": "Ruang 1",
        "creator": "Ari",
        field: f" {value} ",
    }

    response = client.post("/api/v1/agendas", json=payload)

    if extra:
        assert response.status_code == 400
        assert response.get_json()["error"] == {
            "code": "validation_error",
            "message": f"{field} maksimal {limit} karakter.",
        }
        assert not calls
    else:
        assert response.status_code == 201
        assert calls[0][field] == value
