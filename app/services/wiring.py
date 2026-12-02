"""Configure concrete persistence and external-service adapters for Flask."""

from __future__ import annotations

from flask import Flask, jsonify

from app.models import db
from app.models.repositories import (
    PostgresCalendarRepository,
    PostgresMaterialsRepository,
    PostgresReminderOperations,
    PostgresReminderRepository,
)
from app.services.api_adapters import PostgresApiServices
from app.services.errors import ServiceUnavailableError
from app.services.object_storage import S3ObjectStorage
from app.services.push_dispatch import create_push_sender


def configure_services(app: Flask) -> PostgresApiServices | None:
    """Register database, storage, and push adapters when configured."""
    database_url = app.config.get("DATABASE_URL")
    if not database_url:
        return None

    def connection_factory():
        return db.get_connection(database_url)

    if "OBJECT_STORAGE" in app.config:
        storage = app.config["OBJECT_STORAGE"]
    else:
        storage = S3ObjectStorage.from_config(app.config)
    push_sender = create_push_sender(app.config)
    calendar_repository = PostgresCalendarRepository(connection_factory)
    reminder_repository = PostgresReminderRepository(connection_factory)
    materials_repository = PostgresMaterialsRepository(connection_factory, storage)
    reminder_operations = PostgresReminderOperations(connection_factory, push_sender)

    app.extensions["calendar_repository"] = calendar_repository
    app.extensions["reminder_repository"] = reminder_repository
    app.extensions["materials_repository"] = materials_repository
    app.extensions["reminder_operations"] = reminder_operations

    return PostgresApiServices(
        connection_factory,
        materials_repository,
        reminder_operations,
    )


def register_service_error_handler(app: Flask) -> None:
    """Map known dependency outages to a non-sensitive 503 response."""

    @app.errorhandler(ServiceUnavailableError)
    def service_unavailable(error: ServiceUnavailableError):
        return (
            jsonify(
                {
                    "error": {
                        "code": "service_unavailable",
                        "message": str(error),
                    }
                }
            ),
            503,
        )
