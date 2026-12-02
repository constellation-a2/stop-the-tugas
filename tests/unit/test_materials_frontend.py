from pathlib import Path
from html.parser import HTMLParser
import importlib.util
import json

import pytest


ROOT = Path(__file__).resolve().parents[2]

HTML = ROOT / "app/templates/materials.html"
CSS = ROOT / "app/static/css/materials.css"
PYTHON = ROOT / "app/static/py/materials_client.py"


LOGIC = PYTHON.with_name("materials_logic.py")
spec = importlib.util.spec_from_file_location("materials_logic", LOGIC)
logic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(logic)


class FormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("input", "select", "textarea"):
            name = attrs.get("name") or attrs.get("id")
            if name:
                self.fields[name] = attrs


def get_fields():
    parser = FormParser()
    parser.feed(HTML.read_text(encoding="utf-8"))
    return parser.fields


def test_html_exists():
    assert HTML.is_file()


def test_css_exists():
    assert CSS.is_file()


def test_python_client_exists():
    assert PYTHON.is_file()


def test_html_links_css():
    content = HTML.read_text(encoding="utf-8")
    assert "materials.css" in content


def test_html_uses_pyscript():
    content = HTML.read_text(encoding="utf-8")

    assert "pyscript" in content.lower()
    assert 'type="py"' in content
    assert 'src="/static/py/materials_client.py"' in content
    assert PYTHON.is_file()


def test_title_input_exists():
    fields = get_fields()
    assert "title" in fields


def test_creator_input_exists():
    fields = get_fields()
    assert "creator" in fields


def test_creator_default_empty():
    fields = get_fields()
    assert fields["creator"].get("value", "") == ""


def test_pdf_file_input():
    fields = get_fields()

    file_inputs = [field for field in fields.values() if field.get("type") == "file"]

    assert file_inputs
    assert any("pdf" in field.get("accept", "").lower() for field in file_inputs)


def test_materials_api_endpoint():
    content = PYTHON.read_text(encoding="utf-8")
    assert logic.MATERIALS_API == "/api/v1/materials"
    assert "MATERIALS_API as API" in content


def test_python_client_syntax():
    content = PYTHON.read_text(encoding="utf-8")
    compile(content, str(PYTHON), "exec")


def test_course_select_uses_id():
    assert get_fields()["course_id"]["required"] is None


def test_logic_module_loaded_by_pyscript():
    assert '"/static/py/materials_logic.py":"./materials_logic.py"' in HTML.read_text(
        encoding="utf-8"
    )


@pytest.fixture
def courses():
    return logic.normalize_courses(
        [
            {"course_id": 42, "course_code": "DB", "course_name": "Basis Data"},
            {"course_id": 93, "course_code": "PY", "course_name": "Python"},
        ]
    )


@pytest.fixture
def materials():
    return logic.normalize_materials(
        [
            {
                "material_id": 18,
                "course_id": 42,
                "course_name": "Basis Data",
                "title": "Normalisasi",
                "creator": "Ari",
                "course_code": "DB",
            },
            {
                "material_id": 19,
                "course_id": 93,
                "course_name": "Python",
                "title": "Loop",
                "creator": "Budi",
                "course_code": "PY",
            },
        ]
    )


def test_courses_api_uses_server_ids(courses):
    assert logic.COURSES_API == "/api/v1/courses"
    assert courses == {"42": "Basis Data", "93": "Python"}
    assert "1" not in courses


def test_empty_courses():
    assert logic.normalize_courses([]) == {}


@pytest.mark.parametrize(
    "data", [None, {}, [{"course_id": 1}], [{"course_id": -1, "course_name": "Test"}]]
)
def test_invalid_courses(data):
    with pytest.raises(ValueError):
        logic.normalize_courses(data)


def test_material_ids_are_normalized(materials):
    assert materials[0]["material_id"] == "18"
    assert materials[0]["course_id"] == "42"


def test_filter_by_course_id(materials):
    assert logic.filter_materials(materials, "93") == [materials[1]]


@pytest.mark.parametrize(
    "query,index", [(" NORMALISASI ", 0), ("ari", 0), ("basis data", 0), ("PY", 1)]
)
def test_search_materials(materials, query, index):
    assert logic.filter_materials(materials, query=query) == [materials[index]]


def test_combined_filter_and_search(materials):
    assert logic.filter_materials(materials, "42", "Budi") == []
    assert logic.filter_materials(materials, "42", "Ari") == [materials[0]]


def test_empty_search_returns_all(materials):
    assert logic.filter_materials(materials, query="  ") == materials


def test_valid_metadata(courses):
    assert logic.validate_metadata(" Catatan ", " Ari ", "42", courses) == {
        "title": "Catatan",
        "creator": "Ari",
        "course_id": "42",
    }


@pytest.mark.parametrize(
    "title,creator,course_id",
    [
        ("", "Ari", "42"),
        ("Catatan", " ", "42"),
        ("Catatan", "Ari", ""),
        ("Catatan", "Ari", "999"),
        ("x" * 201, "Ari", "42"),
        ("Catatan", "x" * 121, "42"),
    ],
)
def test_invalid_metadata(courses, title, creator, course_id):
    with pytest.raises(ValueError):
        logic.validate_metadata(title, creator, course_id, courses)


@pytest.mark.parametrize("size", [5, logic.MAX_PDF_SIZE])
def test_valid_pdf(size):
    logic.validate_pdf_metadata("NOTES.PDF", "application/pdf", size)
    logic.validate_pdf_header("%PDF-")


@pytest.mark.parametrize(
    "name,mime,size",
    [
        ("", "application/pdf", 10),
        ("notes.docx", "application/pdf", 10),
        ("notes.pdf", "text/plain", 10),
        ("notes.pdf", "application/pdf", 0),
        ("notes.pdf", "application/pdf", logic.MAX_PDF_SIZE + 1),
    ],
)
def test_invalid_pdf(name, mime, size):
    with pytest.raises(ValueError):
        logic.validate_pdf_metadata(name, mime, size)


@pytest.mark.parametrize("header", ["", "hello", "%PDF"])
def test_invalid_pdf_header(header):
    with pytest.raises(ValueError):
        logic.validate_pdf_header(header)


def test_parse_success_response():
    assert logic.parse_response(
        json.dumps({"data": [{"course_id": 42}]}), True, 200
    ) == [{"course_id": 42}]


def test_parse_api_error():
    with pytest.raises(ValueError, match="Materi tidak ditemukan"):
        logic.parse_response(
            '{"error":{"message":"Materi tidak ditemukan"}}', False, 404
        )


@pytest.mark.parametrize("raw", ["<html>404</html>", "[]", "{}"])
def test_parse_malformed_response(raw):
    with pytest.raises(ValueError):
        logic.parse_response(raw, True, 200)


def test_preview_and_download_urls():
    assert logic.material_urls(18) == (
        "/api/v1/materials/18/file",
        "/api/v1/materials/18/file?download=1",
    )


def test_invalid_material_id_cannot_build_url():
    with pytest.raises(ValueError):
        logic.material_urls("../admin")


@pytest.mark.parametrize(("field", "limit"), [("title", 200), ("creator", 100)])
def test_material_metadata_field_length(courses, field, limit):
    value = "\U0001f4da" * limit
    metadata = {
        "title": "Materi",
        "creator": "Ari",
        "course_id": "42",
        "courses": courses,
    }
    metadata[field] = f" {value} "
    assert logic.validate_metadata(**metadata)[field] == value

    metadata[field] = value + "x"
    with pytest.raises(ValueError, match=f"maksimal {limit} karakter"):
        logic.validate_metadata(**metadata)


def test_pdf_filename_length():
    basename = "\U0001f4da" * 251
    logic.validate_pdf_metadata(basename + ".pdf", "application/pdf", 10)

    with pytest.raises(ValueError, match="maksimal 255 karakter"):
        logic.validate_pdf_metadata(basename + "x.pdf", "application/pdf", 10)
