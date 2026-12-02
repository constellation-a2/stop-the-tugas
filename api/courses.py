"""Shared course dropdown API routes."""

from __future__ import annotations

from typing import Any

from flask import Blueprint
from flask.typing import ResponseReturnValue

try:
    from .common import invoke_adapter, require_adapter, success_response, unavailable
except ImportError:
    from common import invoke_adapter, require_adapter, success_response, unavailable


def create_blueprint(services: Any) -> Blueprint:
    blueprint = Blueprint("api_courses", __name__)

    @blueprint.get("/api/v1/courses")
    def list_courses() -> ResponseReturnValue:
        handler = require_adapter(services, "list_courses")
        if handler is None:
            return unavailable()
        data, failure = invoke_adapter(handler)
        if failure is not None:
            return failure
        return success_response(data)

    return blueprint
