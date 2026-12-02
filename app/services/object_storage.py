"""Persistent object storage for material PDF files."""

from __future__ import annotations

from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.services.errors import ServiceUnavailableError


class S3ObjectStorage:
    """Store PDFs in an S3-compatible bucket without using local disk."""

    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> S3ObjectStorage | None:
        """Create a client only when all required S3 settings are configured."""
        endpoint = config.get("S3_ENDPOINT_URL")
        bucket = config.get("S3_BUCKET")
        access_key = config.get("S3_ACCESS_KEY_ID")
        secret_key = config.get("S3_SECRET_ACCESS_KEY")
        region = config.get("S3_REGION")
        if not all((endpoint, bucket, access_key, secret_key, region)):
            return None

        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )
        return cls(client, bucket)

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
            raise ServiceUnavailableError("Object storage is unavailable.") from exc

    def download(self, key: str) -> bytes:
        """Read an object's bytes and close the provider response stream."""
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            body = response["Body"]
            try:
                return body.read()
            finally:
                body.close()
        except (BotoCoreError, ClientError) as exc:
            raise ServiceUnavailableError("Object storage is unavailable.") from exc

    def delete(self, key: str) -> None:
        """Delete an object from the configured bucket."""
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (BotoCoreError, ClientError) as exc:
            raise ServiceUnavailableError("Object storage is unavailable.") from exc
