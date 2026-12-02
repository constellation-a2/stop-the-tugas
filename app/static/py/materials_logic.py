"""Browser-independent logic for the Team D materials frontend."""

import json

MATERIALS_API = "/api/v1/materials"
COURSES_API = "/api/v1/courses"
MAX_PDF_SIZE = 10 * 1024 * 1024


def record_id(value):
    """Convert a positive database integer ID to a DOM/form string."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("ID tidak valid.")
    text = str(value)
    if not text.isascii() or not text.isdecimal() or int(text) <= 0:
        raise ValueError("ID tidak valid.")
    return str(int(text))


def parse_response(raw, ok, status):
    """Read the documented JSON envelope and preserve server error messages."""
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        raise ValueError(f"Respons server tidak valid (HTTP {status}).") from None
    if not isinstance(payload, dict):
        raise ValueError(f"Respons server tidak valid (HTTP {status}).")
    if not ok:
        error = payload.get("error")
        message = error.get("message") if isinstance(error, dict) else error
        raise ValueError(message or f"Permintaan gagal (HTTP {status}).")
    if "data" not in payload:
        raise ValueError("Respons server tidak memiliki data.")
    return payload["data"]


def normalize_courses(data):
    """Use only IDs and names supplied by the shared course API."""
    if not isinstance(data, list):
        raise ValueError("Daftar mata kuliah tidak valid.")
    courses = {}
    for row in data:
        if not isinstance(row, dict):
            raise ValueError("Data mata kuliah tidak valid.")
        ident = record_id(row.get("course_id"))
        name = row.get("course_name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Nama mata kuliah tidak valid.")
        courses[ident] = name.strip()
    return courses


def normalize_materials(data):
    if not isinstance(data, list):
        raise ValueError("Daftar materi tidak valid.")
    result = []
    for row in data:
        if not isinstance(row, dict):
            raise ValueError("Data materi tidak valid.")
        item = dict(row)
        item["material_id"] = record_id(row.get("material_id"))
        item["course_id"] = record_id(row.get("course_id"))
        for key in ("title", "creator", "course_name"):
            if not isinstance(item.get(key), str):
                raise ValueError("Metadata materi tidak valid.")
        result.append(item)
    return result


def filter_materials(items, course_id="", query=""):
    query = query.strip().casefold()
    return [
        item
        for item in items
        if (not course_id or str(item["course_id"]) == str(course_id))
        and query
        in " ".join(
            str(item.get(key, ""))
            for key in ("title", "course_name", "creator", "course_code")
        ).casefold()
    ]


def validate_metadata(title, creator, course_id, courses):
    title, creator = title.strip(), creator.strip()
    if not title or not creator:
        raise ValueError("Judul dan creator wajib diisi.")
    if len(title) > 200:
        raise ValueError("Judul maksimal 200 karakter.")
    if len(creator) > 100:
        raise ValueError("Creator maksimal 100 karakter.")
    if str(course_id) not in courses or not course_id:
        raise ValueError("Pilih mata kuliah dari daftar yang tersedia.")
    return {"title": title, "creator": creator, "course_id": str(course_id)}


def validate_pdf_metadata(name, mime_type, size):
    if not name:
        raise ValueError("Pilih file PDF.")
    if len(name) > 255:
        raise ValueError("Nama file maksimal 255 karakter.")
    if not name.lower().endswith(".pdf") or mime_type != "application/pdf":
        raise ValueError("Hanya file PDF (application/pdf).")
    if size <= 0:
        raise ValueError("File PDF tidak boleh kosong.")
    if size > MAX_PDF_SIZE:
        raise ValueError("Ukuran maksimal 10 MB.")


def validate_pdf_header(header):
    if header != "%PDF-":
        raise ValueError("Header PDF tidak valid.")


def material_urls(material_id):
    """Use the server's inline/attachment endpoints, not raw storage paths."""
    base = f"{MATERIALS_API}/{record_id(material_id)}/file"
    return base, base + "?download=1"
