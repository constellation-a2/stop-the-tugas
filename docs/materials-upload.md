# Materials and PDF uploads

The Materi page groups shared materials by course and supports **Create, Read,
and Delete (CRD)**. There is no edit or rename operation. The browser submits
metadata and PDF content to the Flask API; PostgreSQL stores relational
metadata, while the PDF bytes live in a private S3-compatible object-storage
bucket.

For the precise file/function chain, see
[Architecture: file-by-file feature paths](architecture.md#file-by-file-feature-paths).

## Upload flow

1. The page loads the shared course dropdown and existing material metadata
   from `GET /api/v1/courses` and `GET /api/v1/materials`.
2. The user selects a course, enters a title and creator name, and selects a
   PDF. The browser checks the file name, MIME type, size, and `%PDF-` header.
3. It submits `course_id`, `title`, `creator`, and `file` as
   `multipart/form-data` to `POST /api/v1/materials`.
4. The API validates the required metadata and repeats PDF checks on the
   server. The file must have a `.pdf` extension, MIME type
   `application/pdf`, a `%PDF-` signature, and a size from 1 through
   `10485760` bytes (10 MiB).
5. The materials repository inserts the metadata row in PostgreSQL and uploads
   the bytes to the private object store using the object key
   `materials/{material_id}.pdf`.
6. On success, the API returns metadata and the page refreshes its list.

The original filename, title, size, MIME type, upload timestamp, course
relation, and creator are stored in the `material` row. Its `file_pth` column
contains the API retrieval path (for example
`/api/v1/materials/12/file`), not the bucket key. No PDF bytes are stored in
PostgreSQL, and production files are not written to local disk.

PostgreSQL and object storage are separate systems, not a distributed
transaction. The database transaction covers database writes but cannot
automatically roll back an object-store operation; both dependencies must be
available for upload, read, and delete operations.

## Preview and download

Material cards contain metadata only. For a preview, the page uses
`GET /api/v1/materials/{material_id}/file`; for download, it uses the same
endpoint with `?download=1`. The backend looks up the material in PostgreSQL,
reads its PDF object from S3-compatible storage, then streams the bytes to the
browser with an inline or attachment content disposition. The bucket itself
is private; the browser reads through the application API, not a public bucket
URL.

## Delete flow

The page displays a confirmation dialog before sending
`DELETE /api/v1/materials/{material_id}`. The backend deletes the stored PDF
object and the metadata row. The UI refreshes after success. No update,
renaming, or metadata-edit endpoint is provided.

## Frontend, backend, and storage code

- Page and browser logic:
  [`app/templates/materials.html`](../app/templates/materials.html),
  [`app/static/py/materials_client.py`](../app/static/py/materials_client.py),
  and [`app/static/py/materials_logic.py`](../app/static/py/materials_logic.py)
- API request validation and file response:
  [`api/materials.py`](../api/materials.py)
- Metadata/PDF validation rules:
  [`app/services/materials_service.py`](../app/services/materials_service.py)
- PostgreSQL and object-store orchestration:
  [`app/models/repositories.py`](../app/models/repositories.py)
- S3-compatible adapter:
  [`app/services/object_storage.py`](../app/services/object_storage.py)
- PostgreSQL material queries:
  [`app/models/material.py`](../app/models/material.py)
- Full request/response contract: [`api.md`](api.md)
