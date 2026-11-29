"""Team D browser logic, run by PyScript (Pyodide)."""
import asyncio
import json
from html import escape
from urllib.parse import quote, urlsplit
from js import document, window, FormData, Object, DataTransfer, Intl, Date
from pyodide.ffi import create_proxy, to_js

API = '/api/v1/materials'
MAX = 10 * 1024 * 1024
# Temporary until E1 publishes the shared course catalog.
COURSES = ['Basis Data', 'Jaringan Komputer', 'Pemrograman', 'Sistem Operasi', 'Rekayasa Perangkat Lunak', 'Lainnya']
items = []
active = ''
selected = None
delete_id = None
proxies = []

def el(id):
    return document.getElementById(id)

def esc(value):
    return escape(str(value or ''), quote=True)

def bind(target, event, callback):
    proxy = create_proxy(callback)
    proxies.append(proxy)
    target.addEventListener(event, proxy)

def launch(coro):
    asyncio.ensure_future(coro)

async def request(url, method='GET', body=None):
    opts = Object.new()
    opts.method = method
    if body is not None:
        opts.body = body
    response = await window.fetch(url, opts)
    try:
        payload = json.loads(str(await response.text()))
    except Exception:
        raise ValueError('Respons server tidak valid (HTTP %s).' % response.status)
    if not response.ok:
        error = payload.get('error', {})
        raise ValueError(error.get('message', 'Permintaan gagal.') if isinstance(error, dict) else str(error))
    return payload['data']

def categories():
    return list(dict.fromkeys(COURSES + [x['course_label'] for x in items]))

def stamp(value):
    if not value:
        return 'Waktu unggah belum tersedia'
    try:
        opts = to_js({'dateStyle':'medium','timeStyle':'short','timeZone':'Asia/Jakarta'}, dict_converter=Object.fromEntries)
        return str(Intl.DateTimeFormat.new('id-ID', opts).format(Date.new(value))) + ' WIB'
    except Exception:
        return 'Waktu unggah belum tersedia'

def safe_url(value):
    if not isinstance(value, str) or not value:
        return ''
    if value.startswith('/') and not value.startswith('//') and '\\' not in value:
        return value
    if urlsplit(value).scheme == 'https' and urlsplit(value).netloc:
        return value
    return ''

def render():
    cats = categories()
    el('folder-list').innerHTML = ''.join('<button type="button" class="folder-tile%s" data-course="%s"><svg viewBox="0 0 44 32" aria-hidden="true"><path fill="currentColor" d="M2 5 Q2 2 5 2 H17 L22 7 H39 Q42 7 42 10 V27 Q42 30 39 30 H5 Q2 30 2 27 Z"/></svg><strong>%s</strong><small>%s file</small></button>' % (' active' if c==active else '',esc(c),esc(c),sum(x['course_label']==c for x in items)) for c in cats)
    el('tabs').innerHTML = ''.join('<button type="button" class="%s" data-course="%s">%s · %s</button>' % ('active' if c==active else '',esc(c),esc(c or 'Semua File'),sum(not c or x['course_label']==c for x in items)) for c in ['']+cats)
    el('folder-name').textContent = ' / ' + (active or 'Semua file')
    q = str(el('search').value).lower().strip()
    filtered = [x for x in items if (not active or x['course_label']==active) and q in ' '.join(str(x.get(k,'')) for k in ('title','course_label','creator')).lower()]
    el('count').textContent = '(%s)' % len(filtered)
    cards = []
    for x in filtered:
        ident = esc(x['id'])
        cards.append('<article class="card"><div class="card-top"><span class="pdf">PDF</span><small>%s</small><button class="secondary" data-action="delete" data-id="%s">Hapus</button></div><h3>%s</h3><div>Oleh: %s<br><small>%s</small></div><div class="actions"><button class="secondary" data-action="preview" data-id="%s">Preview</button><button data-action="download" data-id="%s">Unduh</button></div></article>' % (esc(x['course_label']),ident,esc(x['title']),esc(x['creator']),esc(stamp(x.get('created_at'))),ident,ident))
    el('cards').innerHTML = ''.join(cards) or '<div class="empty">%s</div>' % ('Tidak ada materi yang cocok.' if items else 'Belum ada materi. Unggah PDF pertamamu.')

async def refresh():
    global items
    try:
        items = await request(API)
        render()
        el('status').textContent = ''
    except Exception as exc:
        el('status').textContent = str(exc) + ' — coba muat ulang halaman.'

def filter_click(event):
    global active
    button = event.target.closest('[data-course]')
    if button:
        active = str(button.dataset.course)
        render()

def open_upload(event):
    global selected
    selected = None
    el('upload-form').reset()
    el('file-label').textContent = 'Pilih atau tarik PDF ke sini'
    el('error').textContent = ''
    el('courses').innerHTML = '<option value="">Pilih mata kuliah</option>' + ''.join('<option value="%s">%s</option>' % (esc(c),esc(c)) for c in categories())
    el('courses').value = active
    el('upload-form').elements.namedItem('creator').value = ''
    el('upload').showModal()

async def validate(file):
    if file is None:
        raise ValueError('Pilih file PDF.')
    if not str(file.name).lower().endswith('.pdf') or str(file.type) != 'application/pdf':
        raise ValueError('Hanya file PDF (application/pdf).')
    if file.size > MAX:
        raise ValueError('Ukuran maksimal 10 MB.')
    if str(await file.slice(0,5).text()) != '%PDF-':
        raise ValueError('Header PDF tidak valid.')

def choose(file):
    global selected
    selected = file
    el('file-label').textContent = ('%s · %.1f KB' % (file.name,file.size/1024)) if file is not None else 'Pilih atau tarik PDF ke sini'
    el('error').textContent = ''

def changed(event):
    files = event.target.files
    choose(files.item(0) if files.length else None)

def drop(event):
    event.preventDefault()
    el('drop').classList.remove('drag')
    if event.dataTransfer.files.length:
        file = event.dataTransfer.files.item(0)
        transfer = DataTransfer.new()
        transfer.items.add(file)
        el('file').files = transfer.files
        choose(file)

async def upload():
    button = el('submit')
    button.disabled = True
    el('error').textContent = ''
    try:
        await validate(selected)
        form = FormData.new(el('upload-form'))
        for key in ('title','creator','course_label'):
            if not str(form.get(key) or '').strip():
                raise ValueError('Lengkapi semua metadata.')
        await request(API, 'POST', form)
        el('upload').close()
        await refresh()
    except Exception as exc:
        el('error').textContent = str(exc)
    finally:
        button.disabled = False

def submit(event):
    event.preventDefault()
    if not el('submit').disabled:
        el('submit').disabled = True
        launch(upload())

async def access(ident, action):
    try:
        x = await request(API+'/'+quote(ident,safe=''))
        url = safe_url(x.get('download_url'))
        preview = safe_url(x.get('preview_url')) or url
        if not url:
            raise ValueError('URL file belum tersedia dari backend.')
        if action == 'preview':
            el('preview-title').textContent = x['title']
            el('frame').src = preview
            el('preview-download').href = url
            el('preview').showModal()
        else:
            window.location.assign(url)
    except Exception as exc:
        el('status').textContent = str(exc)

def card_click(event):
    global delete_id
    button = event.target.closest('[data-action]')
    if not button:
        return
    ident = str(button.dataset.id)
    action = str(button.dataset.action)
    if action == 'delete':
        delete_id = ident
        el('delete-name').textContent = next(x['title'] for x in items if str(x['id'])==ident)
        el('delete').showModal()
    else:
        launch(access(ident,action))

async def remove():
    button = el('confirm-delete')
    button.disabled = True
    try:
        await request(API+'/'+quote(delete_id,safe=''),'DELETE')
        el('delete').close()
        await refresh()
    except Exception as exc:
        el('delete-name').textContent = str(exc)
    finally:
        button.disabled = False

def root(event):
    global active
    active = ''
    render()

def close(event):
    el(str(event.currentTarget.dataset.close)).close()

bind(el('folder-list'),'click',filter_click)
bind(el('tabs'),'click',filter_click)
bind(el('cards'),'click',card_click)
bind(el('search'),'input',lambda e: render())
bind(el('root-folder'),'click',root)
bind(el('open-upload'),'click',open_upload)
bind(el('file'),'change',changed)
bind(el('drop'),'dragover',lambda e: (e.preventDefault(),el('drop').classList.add('drag')))
bind(el('drop'),'dragleave',lambda e: el('drop').classList.remove('drag'))
bind(el('drop'),'drop',drop)
bind(el('upload-form'),'submit',submit)
bind(el('confirm-delete'),'click',lambda e: launch(remove()))
bind(el('preview'),'close',lambda e: el('frame').removeAttribute('src'))
for button in document.querySelectorAll('[data-close]'):
    bind(button,'click',close)
el('open-upload').disabled = False
launch(refresh())
