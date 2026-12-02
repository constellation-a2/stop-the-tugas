from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import psycopg
import pytest
from botocore.exceptions import ClientError
from pywebpush import WebPushException

import app as app_module
from app import create_app
from app.models import db, repositories
from app.services import object_storage, push_dispatch
from app.services.errors import ServiceUnavailableError
from app.services.push_dispatch import PushDeliveryError


def test_database_connection_failure_is_reported_as_unavailable(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://invalid")

    def fail_connect(_url):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr(db.psycopg, "connect", fail_connect)

    with pytest.raises(ServiceUnavailableError, match="Database connection"):
        db.get_connection()


def test_query_connection_failure_is_reported_as_unavailable():
    class FailedCursor:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, *_args):
            raise psycopg.OperationalError("connection dropped")

    class FailedConnection:
        def cursor(self):
            return FailedCursor()

    with pytest.raises(ServiceUnavailableError, match="Database connection"):
        db.fetch_all(FailedConnection(), "SELECT 1")


def test_commit_connection_failure_is_reported_as_unavailable():
    class FailedConnection:
        def commit(self):
            raise psycopg.OperationalError("connection dropped")

    with (
        pytest.raises(ServiceUnavailableError, match="Database connection"),
        db.transaction(FailedConnection()),
    ):
        pass


def test_app_registers_api_and_reports_missing_database(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    app = create_app({"TESTING": True, "DATABASE_URL": ""})

    response = app.test_client().get("/api/v1/courses")

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "service_unavailable"


def test_app_loads_database_url_from_root_env_file(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    (tmp_path / ".env").write_text(
        "DATABASE_URL=postgresql://from-dotenv\n", encoding="utf-8"
    )
    monkeypatch.setattr(app_module, "BASE_DIR", tmp_path / "app")

    app = create_app({"TESTING": True})

    assert app.config["DATABASE_URL"] == "postgresql://from-dotenv"


def test_configured_but_unreachable_database_returns_503(monkeypatch):
    monkeypatch.setattr(
        db,
        "get_connection",
        lambda _url: (_ for _ in ()).throw(
            ServiceUnavailableError("Database connection is unavailable.")
        ),
    )
    app = create_app({"TESTING": True, "DATABASE_URL": "postgresql://configured"})

    response = app.test_client().get("/api/v1/courses")

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "service_unavailable"


class FakeS3Client:
    def __init__(self):
        self.calls = []
        self.body = BytesIO(b"%PDF-content")

    def put_object(self, **kwargs):
        self.calls.append(("put", kwargs))

    def get_object(self, **kwargs):
        self.calls.append(("get", kwargs))
        return {"Body": self.body}

    def delete_object(self, **kwargs):
        self.calls.append(("delete", kwargs))


def test_s3_storage_upload_download_delete_and_config():
    client = FakeS3Client()
    storage = object_storage.S3ObjectStorage(client, "materials")

    storage.upload("materials/test.pdf", b"%PDF-content")
    assert storage.download("materials/test.pdf") == b"%PDF-content"
    storage.delete("materials/test.pdf")

    assert [call[0] for call in client.calls] == ["put", "get", "delete"]
    assert client.body.closed
    assert object_storage.S3ObjectStorage.from_config({}) is None


def test_s3_provider_failure_becomes_service_unavailable():
    class FailedClient:
        def get_object(self, **_kwargs):
            raise ClientError(
                {"Error": {"Code": "ServiceUnavailable", "Message": "offline"}},
                "GetObject",
            )

    storage = object_storage.S3ObjectStorage(FailedClient(), "materials")

    with pytest.raises(ServiceUnavailableError, match="Object storage"):
        storage.download("materials/test.pdf")


def test_push_sender_uses_vapid_and_maps_delivery_errors(monkeypatch):
    captured = {}

    def webpush_stub(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(push_dispatch, "webpush", webpush_stub)
    sender = push_dispatch.create_push_sender(
        {
            "VAPID_PUBLIC_KEY": "public",
            "VAPID_PRIVATE_KEY": "private",
            "VAPID_CLAIM_EMAIL": "mailto:test@example.com",
        }
    )
    assert sender is not None
    sender(
        {"endpoint": "https://push.example", "p256dh": "p256", "auth": "auth"},
        '{"title":"Test"}',
    )

    assert captured["vapid_private_key"] == "private"
    assert captured["data"] == '{"title":"Test"}'
    assert captured["subscription_info"]["keys"] == {
        "p256dh": "p256",
        "auth": "auth",
    }

    def failed_webpush(**_kwargs):
        raise WebPushException("delivery failed")

    monkeypatch.setattr(push_dispatch, "webpush", failed_webpush)
    with pytest.raises(PushDeliveryError) as error:
        sender(
            {"endpoint": "https://push.example", "p256dh": "p256", "auth": "auth"},
            "{}",
        )
    assert error.value.status_code is None


def test_dispatch_skips_expired_subscriptions_and_includes_class_start_time(
    monkeypatch,
):
    reminders = [
        {
            "reminder_id": index,
            "reminder_typ": "H-30M",
            "title": "Kuliah Basis Data",
            "start_dttm": datetime(2026, 12, 10, 2, 0, tzinfo=UTC),
            "course_name": "Basis Data",
            "class_loc": "HU 208",
        }
        for index in (1, 2)
    ]
    subscriptions = [
        {"endpoint": "https://push.example/expired"},
        {"endpoint": "https://push.example/active"},
    ]
    expired_removals = []
    sent = []

    monkeypatch.setattr(
        repositories,
        "_transaction",
        lambda _factory: nullcontext(object()),
    )
    monkeypatch.setattr(
        repositories.reminder_model,
        "claim_due_reminders",
        lambda _connection, _limit: reminders,
    )
    monkeypatch.setattr(
        repositories.subscription_model,
        "list_subscriptions",
        lambda _connection: subscriptions,
    )
    monkeypatch.setattr(
        repositories.subscription_model,
        "delete_subscription_by_endpoint",
        lambda _connection, endpoint: expired_removals.append(endpoint) or True,
    )

    def sender(subscription, payload):
        if subscription["endpoint"].endswith("expired"):
            raise PushDeliveryError(410)
        sent.append(json.loads(payload))

    operations = repositories.PostgresReminderOperations(lambda: None, sender)

    result = operations.dispatch_due_reminders()

    assert result == {"claimed": 2, "sent": 2, "failed": 0}
    assert expired_removals == ["https://push.example/expired"]
    assert len(sent) == 2
    assert "09:00 WIB" in sent[0]["body"]
    assert sent[0]["title"] == "Kuliah Basis Data"


def test_dispatch_releases_claim_when_all_deliveries_fail(monkeypatch):
    reminder = {
        "reminder_id": 9,
        "reminder_typ": "H-1",
        "title": "Tugas",
        "start_dttm": None,
        "deadline_dttm": None,
        "course_name": None,
        "class_loc": None,
    }
    released = []
    monkeypatch.setattr(
        repositories,
        "_transaction",
        lambda _factory: nullcontext(object()),
    )
    monkeypatch.setattr(
        repositories.reminder_model,
        "claim_due_reminders",
        lambda _connection, _limit: [reminder],
    )
    monkeypatch.setattr(
        repositories.subscription_model,
        "list_subscriptions",
        lambda _connection: [{"endpoint": "https://push.example/one"}],
    )

    def failing_sender(_subscription, _payload):
        raise PushDeliveryError(500)

    operations = repositories.PostgresReminderOperations(
        lambda: None,
        failing_sender,
    )
    operations._release_claim = released.append

    result = operations.dispatch_due_reminders()

    assert result == {"claimed": 1, "sent": 0, "failed": 1}
    assert released == [9]


def test_material_repository_uses_course_id_and_keeps_metadata_on_storage_failure(
    monkeypatch,
):
    course = {
        "course_id": 4,
        "course_code": "DB101",
        "course_name": "Basis Data",
    }
    full_row = {
        "material_id": 3,
        "course_id": 4,
        "course_code": "DB101",
        "course_name": "Basis Data",
        "title": "Notes",
        "creator": "Ari",
        "file_nm": "notes.pdf",
        "mime_type": "application/pdf",
        "file_sz": 9,
        "file_pth": "materials/notes.pdf",
        "uploaded_at": datetime(2026, 1, 1, tzinfo=UTC),
    }
    lookups = []
    inserts = []

    monkeypatch.setattr(
        repositories,
        "_transaction",
        lambda _factory: nullcontext(object()),
    )
    monkeypatch.setattr(
        repositories.course_model,
        "get_course",
        lambda _connection, course_id: lookups.append(course_id) or course,
    )
    monkeypatch.setattr(
        repositories.material_model,
        "create_material",
        lambda _connection, **kwargs: inserts.append(kwargs) or {"material_id": 3},
    )
    monkeypatch.setattr(
        repositories.material_model, "get_material", lambda _connection, _id: full_row
    )

    class Storage:
        def __init__(self):
            self.uploaded = []

        def put_pdf(self, material_id, content):
            self.uploaded.append((material_id, content))

        def delete_pdf(self, _material_id):
            raise ServiceUnavailableError("Object storage is unavailable.")

    storage = Storage()
    repository = repositories.PostgresMaterialsRepository(lambda: None, storage)
    created = repository.create_material(
        course_label="Basis Data",
        course_id=4,
        title="Notes",
        creator="Ari",
        file_name="notes.pdf",
        content_type="application/pdf",
        size_bytes=9,
        content=b"%PDF-test",
    )

    assert created.course_id == 4
    assert lookups == [4]
    assert inserts[0]["course_id"] == 4

    deleted_rows = []
    monkeypatch.setattr(
        repositories.material_model,
        "get_material_file",
        lambda _connection, _id: {
            "file_nm": full_row["file_nm"],
            "file_pth": full_row["file_pth"],
        },
    )
    monkeypatch.setattr(
        repositories.material_model,
        "delete_material",
        lambda _connection, material_id: deleted_rows.append(material_id),
    )

    with pytest.raises(ServiceUnavailableError, match="Object storage"):
        repository.delete_material("3")
    assert deleted_rows == []
