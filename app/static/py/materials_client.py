"""Team D browser logic, run by PyScript (Pyodide)."""

import asyncio
from html import escape
from urllib.parse import quote
from js import document, window, FormData, Object, DataTransfer, Intl, Date
from pyodide.ffi import create_proxy, to_js

from materials_logic import (
    MATERIALS_API as API,
    COURSES_API,
    parse_response,
    normalize_courses,
    normalize_materials,
    filter_materials,
    validate_metadata,
    validate_pdf_metadata,
    validate_pdf_header,
    material_urls,
)

courses = {}
courses_ready = False
items = []
active = ""
selected = None
delete_id = None
proxies = []


def el(id):
    return document.getElementById(id)


def esc(value):
    return escape(str(value or ""), quote=True)


def bind(target, event, callback):
    proxy = create_proxy(callback)
    proxies.append(proxy)
    target.addEventListener(event, proxy)


def launch(coro):
    asyncio.ensure_future(coro)


async def request(url, method="GET", body=None):
    opts = Object.new()
    opts.method = method
    if body is not None:
        opts.body = body
    response = await window.fetch(url, opts)
    return parse_response(
        str(await response.text()), bool(response.ok), response.status
    )


def categories():
    return courses


def stamp(value):
    if not value:
        return "Waktu unggah belum tersedia"
    try:
        opts = to_js(
            {"dateStyle": "medium", "timeStyle": "short", "timeZone": "Asia/Jakarta"},
            dict_converter=Object.fromEntries,
        )
        return (
            str(Intl.DateTimeFormat.new("id-ID", opts).format(Date.new(value))) + " WIB"
        )
    except Exception:
        return "Waktu unggah belum tersedia"


def render():
    cats = categories()
    el("folder-list").innerHTML = "".join(
        '<button type="button" class="folder-tile%s" data-course="%s"><svg viewBox="0 0 44 32" aria-hidden="true"><path fill="currentColor" d="M2 5 Q2 2 5 2 H17 L22 7 H39 Q42 7 42 10 V27 Q42 30 39 30 H5 Q2 30 2 27 Z"/></svg><strong>%s</strong><small>%s file</small></button>'
        % (
            " active" if c == active else "",
            esc(c),
            esc(cats[c]),
            sum(x["course_id"] == c for x in items),
        )
        for c in cats
    )
    el("tabs").innerHTML = "".join(
        '<button type="button" class="%s" data-course="%s">%s · %s</button>'
        % (
            "active" if c == active else "",
            esc(c),
            esc(cats.get(c, "Semua File")),
            sum(not c or x["course_id"] == c for x in items),
        )
        for c in [""] + list(cats)
    )
    el("folder-name").textContent = " / " + cats.get(active, "Semua file")
    filtered = filter_materials(items, active, str(el("search").value))
    el("count").textContent = "(%s)" % len(filtered)
    cards = []
    for x in filtered:
        ident = esc(x["material_id"])
        cards.append(
            '<article class="card"><div class="card-top"><span class="pdf">PDF</span><small>%s</small><button class="secondary" data-action="delete" data-id="%s">Hapus</button></div><h3>%s</h3><div>Oleh: %s<br><small>%s</small></div><div class="actions"><button class="secondary" data-action="preview" data-id="%s">Preview</button><button data-action="download" data-id="%s">Unduh</button></div></article>'
            % (
                esc(x["course_name"]),
                ident,
                esc(x["title"]),
                esc(x["creator"]),
                esc(stamp(x.get("uploaded_at"))),
                ident,
                ident,
            )
        )
    el("cards").innerHTML = "".join(cards) or '<div class="empty">%s</div>' % (
        "Tidak ada materi yang cocok."
        if items
        else "Belum ada materi. Unggah PDF pertamamu."
    )


async def refresh():
    global items, courses, active, courses_ready
    errors = []
    courses_ready = False
    el("open-upload").disabled = True
    try:
        courses = normalize_courses(await request(COURSES_API))
        courses_ready = True
        if active not in courses:
            active = ""
        if not courses:
            errors.append("Belum ada mata kuliah dari server.")
    except Exception as exc:
        courses = {}
        active = ""
        errors.append("Daftar mata kuliah gagal dimuat: " + str(exc))
    try:
        items = normalize_materials(await request(API))
    except Exception as exc:
        items = []
        errors.append("Daftar materi gagal dimuat: " + str(exc))
    render()
    el("status").textContent = " — ".join(errors)
    el("open-upload").disabled = not (courses_ready and courses)


def filter_click(event):
    global active
    button = event.target.closest("[data-course]")
    if button:
        active = str(button.dataset.course)
        render()


def open_upload(event):
    global selected
    if not courses_ready or not courses:
        return
    selected = None
    el("upload-form").reset()
    el("file-label").textContent = "Pilih atau tarik PDF ke sini"
    el("error").textContent = ""
    el("courses").innerHTML = '<option value="">Pilih mata kuliah</option>' + "".join(
        '<option value="%s">%s</option>' % (esc(c), esc(name))
        for c, name in categories().items()
    )
    el("courses").value = active
    el("upload-form").elements.namedItem("creator").value = ""
    el("upload").showModal()


async def validate(file):
    if file is None:
        raise ValueError("Pilih file PDF.")
    validate_pdf_metadata(str(file.name), str(file.type), int(file.size))
    validate_pdf_header(str(await file.slice(0, 5).text()))


def choose(file):
    global selected
    selected = file
    el("file-label").textContent = (
        ("%s · %.1f KB" % (file.name, file.size / 1024))
        if file is not None
        else "Pilih atau tarik PDF ke sini"
    )
    el("error").textContent = ""


def changed(event):
    files = event.target.files
    choose(files.item(0) if files.length else None)


def drop(event):
    event.preventDefault()
    el("drop").classList.remove("drag")
    if event.dataTransfer.files.length:
        file = event.dataTransfer.files.item(0)
        transfer = DataTransfer.new()
        transfer.items.add(file)
        el("file").files = transfer.files
        choose(file)


async def upload():
    button = el("submit")
    button.disabled = True
    el("error").textContent = ""
    try:
        await validate(selected)
        form = FormData.new(el("upload-form"))
        metadata = validate_metadata(
            str(form.get("title") or ""),
            str(form.get("creator") or ""),
            str(form.get("course_id") or ""),
            courses,
        )
        for key, value in metadata.items():
            form.set(key, value)
        form.set("file", selected)
        await request(API, "POST", form)
        el("upload").close()
        await refresh()
    except Exception as exc:
        el("error").textContent = str(exc)
    finally:
        button.disabled = False


def submit(event):
    event.preventDefault()
    if not el("submit").disabled:
        el("submit").disabled = True
        launch(upload())


async def access(ident, action):
    try:
        preview, url = material_urls(ident)
        if action == "preview":
            el("preview-title").textContent = next(
                x["title"] for x in items if x["material_id"] == ident
            )
            el("frame").src = preview
            el("preview-download").href = url
            el("preview").showModal()
        else:
            window.location.assign(url)
    except Exception as exc:
        el("status").textContent = str(exc)


def card_click(event):
    global delete_id
    button = event.target.closest("[data-action]")
    if not button:
        return
    ident = str(button.dataset.id)
    action = str(button.dataset.action)
    if action == "delete":
        delete_id = ident
        el("delete-name").textContent = next(
            x["title"] for x in items if str(x["material_id"]) == ident
        )
        el("delete").showModal()
    else:
        launch(access(ident, action))


async def remove():
    button = el("confirm-delete")
    button.disabled = True
    try:
        await request(API + "/" + quote(delete_id, safe=""), "DELETE")
        el("delete").close()
        await refresh()
    except Exception as exc:
        el("delete-name").textContent = str(exc)
    finally:
        button.disabled = False


def root(event):
    global active
    active = ""
    render()


def close(event):
    el(str(event.currentTarget.dataset.close)).close()


bind(el("folder-list"), "click", filter_click)
bind(el("tabs"), "click", filter_click)
bind(el("cards"), "click", card_click)
bind(el("search"), "input", lambda e: render())
bind(el("root-folder"), "click", root)
bind(el("open-upload"), "click", open_upload)
bind(el("file"), "change", changed)
bind(
    el("drop"),
    "dragover",
    lambda e: (e.preventDefault(), el("drop").classList.add("drag")),
)
bind(el("drop"), "dragleave", lambda e: el("drop").classList.remove("drag"))
bind(el("drop"), "drop", drop)
bind(el("upload-form"), "submit", submit)
bind(el("confirm-delete"), "click", lambda e: launch(remove()))
bind(el("preview"), "close", lambda e: el("frame").removeAttribute("src"))
for button in document.querySelectorAll("[data-close]"):
    bind(button, "click", close)
launch(refresh())
