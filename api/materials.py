"""Material CRD API routes (Team D)."""

from __future__ import annotations

import io
import os
from typing import Any

from flask import Blueprint, request, send_file

try:
    from .common import (
        error_response,
        invoke_adapter,
        require_adapter,
        success_response,
        unavailable,
    )
except ImportError:
    from common import (
        error_response,
        invoke_adapter,
        require_adapter,
        success_response,
        unavailable,
    )


MAX_PDF_SIZE = 10485760


def validate_pdf_upload():
    if "file" not in request.files:
        return None, error_response("validation_error", "File PDF wajib dipilih.", 400)
    uploaded = request.files["file"]
    if not uploaded.filename:
        return None, error_response("validation_error", "File PDF wajib dipilih.", 400)
    if not uploaded.filename.lower().endswith(".pdf"):
        return None, error_response("invalid_pdf", "Ekstensi file harus .pdf.", 415)
    if uploaded.mimetype != "application/pdf":
        return None, error_response(
            "unsupported_media_type", "Content-Type file harus application/pdf.", 415
        )

    uploaded.stream.seek(0, os.SEEK_END)
    size = uploaded.stream.tell()
    uploaded.stream.seek(0)
    if size == 0:
        return None, error_response("invalid_pdf", "File PDF tidak boleh kosong.", 415)
    if size > MAX_PDF_SIZE:
        return None, error_response(
            "file_too_large", "Ukuran file melebihi 10 MiB.", 413
        )

    header = uploaded.stream.read(5)
    uploaded.stream.seek(0)
    if header != b"%PDF-":
        return None, error_response(
            "invalid_pdf", "Header file bukan PDF yang valid.", 415
        )
    return uploaded, None


def create_blueprint(services: Any) -> Blueprint:
    blueprint = Blueprint("materials_v1", __name__)

    @blueprint.get("/api/v1/materials")
    def list_materials():
        course_id = request.args.get("course_id")
        if course_id is not None and not course_id.isdecimal():
            return error_response(
                "validation_error", "course_id harus berupa integer.", 400
            )
        handler = require_adapter(services, "list_materials")
        if handler is None:
            return unavailable()
        data, failure = invoke_adapter(
            handler, course_id or request.args.get("course_label")
        )
        if failure is not None:
            return failure
        return success_response(data)

    @blueprint.post("/api/v1/materials")
    def upload_material():
        course_id = request.form.get("course_id")
        course_label = request.form.get("course_label")
        title = request.form.get("title")
        creator = request.form.get("creator")
        if not (isinstance(course_id, str) and course_id.strip()) and not (
            isinstance(course_label, str) and course_label.strip()
        ):
            return error_response("validation_error", "course_id wajib diisi.", 400)
        if not isinstance(title, str) or not title.strip():
            return error_response("validation_error", "title wajib diisi.", 400)
        if not isinstance(creator, str) or not creator.strip():
            return error_response("validation_error", "creator wajib diisi.", 400)

        uploaded, upload_error = validate_pdf_upload()
        if upload_error is not None:
            return upload_error

        handler = require_adapter(services, "upload_material")
        if handler is None:
            return unavailable()
        try:
            data, failure = invoke_adapter(
                handler,
                course_id=course_id,
                course_label=course_label,
                title=title,
                creator=creator,
                file=uploaded,
            )
        except ValueError as exc:
            return error_response("validation_error", str(exc), 400)
        if failure is not None:
            return failure
        return success_response(data, 201)

    @blueprint.get("/api/v1/materials/<int:material_id>")
    def get_material(material_id: int):
        handler = require_adapter(services, "get_material")
        if handler is None:
            return unavailable()
        data, failure = invoke_adapter(handler, str(material_id))
        if failure is not None:
            return failure
        if data is None:
            return error_response("not_found", "Materi tidak ditemukan.", 404)
        return success_response(data)

    @blueprint.get("/api/v1/materials/<int:material_id>/file")
    def get_material_file(material_id: int):
        handler = require_adapter(services, "get_material_file")
        if handler is None:
            return unavailable()
        result, failure = invoke_adapter(handler, str(material_id))
        if failure is not None:
            return failure
        if result is None:
            return error_response("not_found", "Materi tidak ditemukan.", 404)
        content, filename = result
        return send_file(
            io.BytesIO(content),
            mimetype="application/pdf",
            as_attachment=request.args.get("download") == "1",
            download_name=filename,
        )

    @blueprint.delete("/api/v1/materials/<int:material_id>")
    def delete_material(material_id: int):
        handler = require_adapter(services, "delete_material")
        if handler is None:
            return unavailable()
        deleted, failure = invoke_adapter(handler, str(material_id))
        if failure is not None:
            return failure
        if deleted is False:
            return error_response("not_found", "Materi tidak ditemukan.", 404)
        return success_response({"deleted": True})

    return blueprint
