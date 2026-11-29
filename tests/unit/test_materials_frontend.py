
from pathlib import Path
from html.parser import HTMLParser


ROOT = Path(__file__).resolve().parents[2]

HTML = ROOT / "app/templates/materials.html"
CSS = ROOT / "app/static/css/materials.css"
PYTHON = ROOT / "app/static/py/materials_client.py"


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

    file_inputs = [
        field for field in fields.values()
        if field.get("type") == "file"
    ]

    assert file_inputs
    assert any(
        "pdf" in field.get("accept", "").lower()
        for field in file_inputs
    )


def test_materials_api_endpoint():
    content = PYTHON.read_text(encoding="utf-8")
    assert "/api/v1/materials" in content


def test_python_client_syntax():
    content = PYTHON.read_text(encoding="utf-8")
    compile(content, str(PYTHON), "exec")
