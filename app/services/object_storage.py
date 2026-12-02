"""S3-compatible object storage for material PDF files."""

from __future__ import annotations

from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.services.errors import ServiceUnavailableError


class ObjectStorageError(ServiceUnavailableError):
    """Raised when an object storage operation fails."""


class ObjectStorageNotConfiguredError(ObjectStorageError):
    """Raised when object storage is required but not configured."""


class StoredObjectNotFoundError(LookupError):
    """Raised when the requested material object does not exist."""


class S3ObjectStorage:
    """Store material PDFs in a private S3-compatible bucket."""

    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> S3ObjectStorage | None:
        """Create a client from Flask configuration, or return None if unset."""
        bucket = config.get("S3_BUCKET", "")
        access_key = config.get("S3_ACCESS_KEY_ID", "")
        secret_key = config.get("S3_SECRET_ACCESS_KEY", "")
        endpoint_url = config.get("S3_ENDPOINT_URL", "") or None

        if not any((bucket, access_key, secret_key, endpoint_url)):
            return None
        if not all((bucket, access_key, secret_key)):
            raise ValueError(
                "S3_BUCKET, S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY "
                "must all be configured."
            )

        addressing_style = config.get("S3_ADDRESSING_STYLE", "path")
        if addressing_style not in {"auto", "path", "virtual"}:
            raise ValueError("S3_ADDRESSING_STYLE must be auto, path, or virtual.")

        client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name=config.get("S3_REGION", "us-east-1"),
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(s3={"addressing_style": addressing_style}),
        )
        return cls(client, bucket)

    @staticmethod
    def _key(material_id: int) -> str:
        return f"materials/{material_id}.pdf"

    def upload(self, key: str, content: bytes) -> None:
        """Upload PDF bytes under an opaque object key."""
        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=content,
                ContentType="application/pdf",
            )
        except (BotoCoreError, ClientError) as exc:
            raise ObjectStorageError("Object storage is unavailable.") from exc

    def download(self, key: str) -> bytes:
        """Read an object and close its provider response stream."""
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            body = response["Body"]
            try:
                return body.read()
            finally:
                body.close()
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code in {"NoSuchKey", "NotFound", "404"}:
                raise StoredObjectNotFoundError("Material file was not found.") from exc
            raise ObjectStorageError("Object storage is unavailable.") from exc
        except BotoCoreError as exc:
            raise ObjectStorageError("Object storage is unavailable.") from exc

    def delete(self, key: str) -> None:
        """Delete an object from the configured bucket."""
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise ObjectStorageError("Object storage is unavailable.") from exc

    def put_pdf(self, material_id: int, content: bytes) -> None:
        """Upload a material PDF using a stable key derived from its database ID."""
        self.upload(self._key(material_id), content)

    def get_pdf(self, material_id: int) -> bytes:
        """Read a PDF, raising a not-found error if its object is absent."""
        return self.download(self._key(material_id))

    def delete_pdf(self, material_id: int) -> None:
        """Delete a material PDF using its stable object key."""
        self.delete(self._key(material_id))
