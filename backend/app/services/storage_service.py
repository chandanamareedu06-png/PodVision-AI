"""Cloud object storage abstraction for uploaded audio and generated assets.

Production deployments (e.g. Render) MUST use persistent cloud object storage
(S3, Cloudflare R2, Backblaze B2, MinIO, Google Cloud Storage, or Cloudinary).
Local disk storage is explicitly blocked when ``FLASK_ENV=production``.
"""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.services.config import Member3Config, load_member3_config
from app.utils.audio import sanitize_filename


class StorageError(RuntimeError):
    """Base error for object storage failures."""

    error_code: str = "STORAGE_ERROR"

    def __init__(self, message: str, error_code: str | None = None) -> None:
        super().__init__(message)
        if error_code:
            self.error_code = error_code


class StorageNotConfiguredError(StorageError):
    """Raised when cloud object storage credentials are missing or disallowed."""

    error_code: str = "STORAGE_NOT_CONFIGURED"


class StorageOperationError(StorageError):
    """Raised when an upload/download/delete operation fails."""

    error_code: str = "STORAGE_OPERATION_FAILED"


@dataclass
class StoredObject:
    provider: str
    bucket: str
    object_key: str
    url: str
    content_type: str
    size_bytes: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_object_key(prefix: str, user_id: str, podcast_id: str, filename: str) -> str:
    """Create a collision-free, tenant-scoped object storage key."""
    safe_name = sanitize_filename(filename)
    token = uuid.uuid4().hex[:12]
    clean_prefix = prefix.strip("/")
    return f"{clean_prefix}/{user_id}/{podcast_id}/{token}_{safe_name}"


class StorageService(ABC):
    """Abstract cloud object storage backend."""

    provider_name: str = "base"

    @abstractmethod
    def upload_bytes(
        self,
        *,
        data: bytes,
        object_key: str,
        content_type: str,
    ) -> StoredObject:
        """Persist bytes in storage and return stored metadata."""

    @abstractmethod
    def download_bytes(self, object_key: str) -> bytes:
        """Retrieve raw bytes for ``object_key``."""

    @abstractmethod
    def delete_object(self, object_key: str) -> None:
        """Delete ``object_key`` if it exists."""

    def object_exists(self, object_key: str) -> bool:
        """Return True if ``object_key`` exists in the storage backend."""
        raise NotImplementedError

    def get_download_url(self, object_key: str, expires_in: int = 3600) -> str | None:
        """Return a temporary signed download URL if supported by the backend."""
        return None


class S3CompatibleStorageService(StorageService):
    """S3-compatible object storage (AWS S3, Cloudflare R2, Backblaze B2, MinIO)."""

    def __init__(
        self,
        *,
        provider_name: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        region: str = "auto",
        endpoint_url: str = "",
        public_base_url: str = "",
        presign_ttl_seconds: int = 3600,
    ) -> None:
        self.provider_name = provider_name
        self.bucket = bucket.strip()
        self.access_key = access_key.strip()
        self.secret_key = secret_key.strip()
        self.region = region.strip() or "auto"
        self.endpoint_url = endpoint_url.strip()
        self.public_base_url = public_base_url.strip().rstrip("/")
        self.presign_ttl_seconds = presign_ttl_seconds
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not (self.bucket and self.access_key and self.secret_key):
            raise StorageNotConfiguredError(
                f"Storage provider '{self.provider_name}' requires STORAGE_BUCKET, "
                "STORAGE_ACCESS_KEY, and STORAGE_SECRET_KEY."
            )
        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            raise StorageNotConfiguredError(
                "The 'boto3' package is required for S3/R2 object storage."
            ) from exc

        kwargs: dict[str, Any] = {
            "service_name": "s3",
            "aws_access_key_id": self.access_key,
            "aws_secret_access_key": self.secret_key,
            "region_name": self.region,
            "config": Config(signature_version="s3v4"),
        }
        if self.endpoint_url:
            kwargs["endpoint_url"] = self.endpoint_url
        self._client = boto3.client(**kwargs)
        return self._client

    def _object_url(self, object_key: str) -> str:
        if self.public_base_url:
            return f"{self.public_base_url}/{object_key.lstrip('/')}"
        if self.endpoint_url:
            return f"{self.endpoint_url.rstrip('/')}/{self.bucket}/{object_key.lstrip('/')}"
        return f"https://{self.bucket}.s3.{self.region}.amazonaws.com/{object_key.lstrip('/')}"

    def upload_bytes(
        self,
        *,
        data: bytes,
        object_key: str,
        content_type: str,
    ) -> StoredObject:
        client = self._get_client()
        try:
            client.put_object(
                Bucket=self.bucket,
                Key=object_key,
                Body=data,
                ContentType=content_type,
            )
        except Exception as exc:
            raise StorageOperationError(
                f"Failed to upload '{object_key}' to {self.provider_name}: {exc}"
            ) from exc

        return StoredObject(
            provider=self.provider_name,
            bucket=self.bucket,
            object_key=object_key,
            url=self._object_url(object_key),
            content_type=content_type,
            size_bytes=len(data),
        )

    def download_bytes(self, object_key: str) -> bytes:
        client = self._get_client()
        try:
            resp = client.get_object(Bucket=self.bucket, Key=object_key)
            return resp["Body"].read()
        except Exception as exc:
            raise StorageOperationError(
                f"Failed to download '{object_key}' from {self.provider_name}: {exc}"
            ) from exc

    def delete_object(self, object_key: str) -> None:
        client = self._get_client()
        try:
            client.delete_object(Bucket=self.bucket, Key=object_key)
        except Exception as exc:
            raise StorageOperationError(
                f"Failed to delete '{object_key}' from {self.provider_name}: {exc}"
            ) from exc

    def object_exists(self, object_key: str) -> bool:
        client = self._get_client()
        try:
            client.head_object(Bucket=self.bucket, Key=object_key)
            return True
        except Exception as exc:
            response = getattr(exc, "response", None) or {}
            code = str(response.get("Error", {}).get("Code", ""))
            status = response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if code in {"404", "NoSuchKey", "NotFound"} or status == 404:
                return False
            raise StorageOperationError(
                f"Failed to check existence of '{object_key}' in {self.provider_name}: {exc}"
            ) from exc

    def get_download_url(self, object_key: str, expires_in: int | None = None) -> str | None:
        client = self._get_client()
        ttl = expires_in or self.presign_ttl_seconds
        try:
            return client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": object_key},
                ExpiresIn=ttl,
            )
        except Exception:
            return None


class GCSStorageService(StorageService):
    """Google Cloud Storage backend using ``google-cloud-storage``."""

    provider_name = "gcs"

    def __init__(self, *, bucket: str, public_base_url: str = "", presign_ttl_seconds: int = 3600) -> None:
        self.bucket_name = bucket.strip()
        self.public_base_url = public_base_url.strip().rstrip("/")
        self.presign_ttl_seconds = presign_ttl_seconds
        self._bucket: Any = None

    def _get_bucket(self) -> Any:
        if self._bucket is not None:
            return self._bucket
        if not self.bucket_name:
            raise StorageNotConfiguredError(
                "Google Cloud Storage requires STORAGE_BUCKET and GOOGLE_APPLICATION_CREDENTIALS."
            )
        try:
            from google.cloud import storage
        except ImportError as exc:
            raise StorageNotConfiguredError(
                "The 'google-cloud-storage' package is required for STORAGE_PROVIDER=gcs."
            ) from exc
        client = storage.Client()
        self._bucket = client.bucket(self.bucket_name)
        return self._bucket

    def upload_bytes(self, *, data: bytes, object_key: str, content_type: str) -> StoredObject:
        bucket = self._get_bucket()
        try:
            blob = bucket.blob(object_key)
            blob.upload_from_string(data, content_type=content_type)
        except Exception as exc:
            raise StorageOperationError(f"Failed to upload '{object_key}' to GCS: {exc}") from exc

        url = (
            f"{self.public_base_url}/{object_key.lstrip('/')}"
            if self.public_base_url
            else f"https://storage.googleapis.com/{self.bucket_name}/{object_key.lstrip('/')}"
        )
        return StoredObject(
            provider=self.provider_name,
            bucket=self.bucket_name,
            object_key=object_key,
            url=url,
            content_type=content_type,
            size_bytes=len(data),
        )

    def download_bytes(self, object_key: str) -> bytes:
        bucket = self._get_bucket()
        try:
            return bucket.blob(object_key).download_as_bytes()
        except Exception as exc:
            raise StorageOperationError(
                f"Failed to download '{object_key}' from GCS: {exc}"
            ) from exc

    def delete_object(self, object_key: str) -> None:
        bucket = self._get_bucket()
        try:
            blob = bucket.blob(object_key)
            if blob.exists():
                blob.delete()
        except Exception as exc:
            raise StorageOperationError(
                f"Failed to delete '{object_key}' from GCS: {exc}"
            ) from exc

    def object_exists(self, object_key: str) -> bool:
        bucket = self._get_bucket()
        try:
            return bool(bucket.blob(object_key).exists())
        except Exception as exc:
            raise StorageOperationError(
                f"Failed to check existence of '{object_key}' in GCS: {exc}"
            ) from exc

    def get_download_url(self, object_key: str, expires_in: int | None = None) -> str | None:
        bucket = self._get_bucket()
        try:
            from datetime import timedelta

            blob = bucket.blob(object_key)
            return blob.generate_signed_url(
                expiration=timedelta(seconds=expires_in or self.presign_ttl_seconds),
                method="GET",
            )
        except Exception:
            return None


class CloudinaryStorageService(StorageService):
    """Cloudinary storage backend via signed HTTPS REST API (zero extra SDK needed)."""

    provider_name = "cloudinary"

    def __init__(self, *, cloud_name: str, api_key: str, api_secret: str) -> None:
        self.cloud_name = cloud_name.strip()
        self.api_key = api_key.strip()
        self.api_secret = api_secret.strip()

    def _validate(self) -> None:
        if not (self.cloud_name and self.api_key and self.api_secret):
            raise StorageNotConfiguredError(
                "Cloudinary storage requires CLOUDINARY_CLOUD_NAME, "
                "CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
            )

    def _sign(self, params: dict[str, Any]) -> str:
        joined = "&".join(f"{k}={params[k]}" for k in sorted(params))
        return hashlib.sha1(f"{joined}{self.api_secret}".encode("utf-8")).hexdigest()

    def _resource_type(self, content_type: str) -> str:
        if content_type.startswith("image/"):
            return "image"
        if content_type.startswith("audio/") or content_type.startswith("video/"):
            return "video"
        return "raw"

    def upload_bytes(self, *, data: bytes, object_key: str, content_type: str) -> StoredObject:
        self._validate()
        import requests

        resource_type = self._resource_type(content_type)
        timestamp = int(time.time())
        normalized_key = object_key.replace("\\", "/")
        # Cloudinary strips extensions on image/video public_ids; raw assets keep them.
        public_id = (
            normalized_key
            if resource_type == "raw"
            else normalized_key.rsplit(".", 1)[0]
        )
        params_to_sign = {"public_id": public_id, "timestamp": timestamp}
        signature = self._sign(params_to_sign)

        endpoint = f"https://api.cloudinary.com/v1_1/{self.cloud_name}/{resource_type}/upload"
        filename = Path(object_key).name
        try:
            resp = requests.post(
                endpoint,
                data={
                    "api_key": self.api_key,
                    "timestamp": str(timestamp),
                    "public_id": public_id,
                    "signature": signature,
                },
                files={"file": (filename, data, content_type)},
                timeout=180,
            )
        except Exception as exc:
            raise StorageOperationError(f"Cloudinary upload failed: {exc}") from exc

        if resp.status_code >= 400:
            raise StorageOperationError(
                f"Cloudinary upload returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        body = resp.json()
        return StoredObject(
            provider=self.provider_name,
            bucket=self.cloud_name,
            object_key=body.get("secure_url") or public_id,
            url=body.get("secure_url", ""),
            content_type=content_type,
            size_bytes=len(data),
        )

    def download_bytes(self, object_key: str) -> bytes:
        self._validate()
        import requests

        if not object_key.startswith("http"):
            raise StorageOperationError(
                "Cloudinary object_key must be a stored secure URL for direct download."
            )
        try:
            resp = requests.get(object_key, timeout=180)
            resp.raise_for_status()
            return resp.content
        except Exception as exc:
            raise StorageOperationError(f"Cloudinary download failed: {exc}") from exc

    def delete_object(self, object_key: str) -> None:
        self._validate()
        import re
        import requests

        if not object_key:
            return

        public_id = object_key
        resource_type = "video"
        if object_key.startswith("http"):
            # Extract resource_type and public_id from Cloudinary delivery URL if possible.
            match = re.search(r"/(image|video|raw)/upload/(?:v\d+/)?(.+)$", object_key.split("?", 1)[0])
            if not match:
                return
            resource_type = match.group(1)
            raw_public_id = match.group(2)
            # Raw assets keep their file extension in Cloudinary public_id; video/image strip it.
            public_id = (
                raw_public_id
                if resource_type == "raw"
                else re.sub(r"\.[A-Za-z0-9]+$", "", raw_public_id)
            )

        timestamp = int(time.time())
        signature = self._sign({"public_id": public_id, "timestamp": timestamp})
        endpoint = f"https://api.cloudinary.com/v1_1/{self.cloud_name}/{resource_type}/destroy"
        try:
            requests.post(
                endpoint,
                data={
                    "public_id": public_id,
                    "api_key": self.api_key,
                    "timestamp": str(timestamp),
                    "signature": signature,
                },
                timeout=30,
            )
        except Exception as exc:
            raise StorageOperationError(f"Cloudinary delete failed: {exc}") from exc

    def object_exists(self, object_key: str) -> bool:
        self._validate()
        import requests

        if not object_key.startswith("http"):
            return False
        try:
            resp = requests.head(object_key, timeout=30, allow_redirects=True)
            return resp.status_code == 200
        except Exception as exc:
            raise StorageOperationError(
                f"Failed to check Cloudinary object existence: {exc}"
            ) from exc


class LocalDevStorageService(StorageService):
    """Local filesystem storage strictly restricted to non-production development/testing."""

    provider_name = "local"

    def __init__(self, base_dir: str) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, object_key: str) -> Path:
        target = (self.base_dir / object_key.lstrip("/")).resolve()
        if self.base_dir not in target.parents and target != self.base_dir:
            raise StorageOperationError("Invalid object key path traversal attempt.")
        return target

    def upload_bytes(self, *, data: bytes, object_key: str, content_type: str) -> StoredObject:
        target = self._resolve_safe_path(object_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return StoredObject(
            provider=self.provider_name,
            bucket=str(self.base_dir),
            object_key=object_key,
            url=f"local://{object_key}",
            content_type=content_type,
            size_bytes=len(data),
        )

    def download_bytes(self, object_key: str) -> bytes:
        target = self._resolve_safe_path(object_key)
        if not target.is_file():
            raise StorageOperationError(f"Object '{object_key}' not found in local dev storage.")
        return target.read_bytes()

    def delete_object(self, object_key: str) -> None:
        target = self._resolve_safe_path(object_key)
        if target.is_file():
            target.unlink()

    def object_exists(self, object_key: str) -> bool:
        target = self._resolve_safe_path(object_key)
        return target.is_file()


def build_storage_service(config: Member3Config | None = None) -> StorageService:
    """Create the configured storage backend.

    Refuses to run without cloud object storage in production so apps never
    silently depend on Render's ephemeral local filesystem.
    """
    cfg = config or load_member3_config()
    provider = cfg.storage_provider

    if not provider:
        raise StorageNotConfiguredError(
            "Cloud object storage is not configured. Set STORAGE_PROVIDER "
            "(s3, r2, gcs, or cloudinary) and the required credentials. "
            "For local development only, set FLASK_ENV=development and STORAGE_PROVIDER=local."
        )

    if provider in {"s3", "r2", "b2", "minio", "s3_compatible"}:
        service = S3CompatibleStorageService(
            provider_name=provider,
            bucket=cfg.storage_bucket,
            access_key=cfg.storage_access_key,
            secret_key=cfg.storage_secret_key,
            region=cfg.storage_region,
            endpoint_url=cfg.storage_endpoint_url,
            public_base_url=cfg.storage_public_base_url,
            presign_ttl_seconds=cfg.storage_presign_ttl_seconds,
        )
        if not (cfg.storage_bucket and cfg.storage_access_key and cfg.storage_secret_key):
            raise StorageNotConfiguredError(
                f"Storage provider '{provider}' requires STORAGE_BUCKET, "
                "STORAGE_ACCESS_KEY, and STORAGE_SECRET_KEY."
            )
        return service

    if provider == "gcs":
        if not cfg.storage_bucket:
            raise StorageNotConfiguredError(
                "Storage provider 'gcs' requires STORAGE_BUCKET and GOOGLE_APPLICATION_CREDENTIALS."
            )
        return GCSStorageService(
            bucket=cfg.storage_bucket,
            public_base_url=cfg.storage_public_base_url,
            presign_ttl_seconds=cfg.storage_presign_ttl_seconds,
        )

    if provider == "cloudinary":
        if not (
            cfg.cloudinary_cloud_name
            and cfg.cloudinary_api_key
            and cfg.cloudinary_api_secret
        ):
            raise StorageNotConfiguredError(
                "Storage provider 'cloudinary' requires CLOUDINARY_CLOUD_NAME, "
                "CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET."
            )
        return CloudinaryStorageService(
            cloud_name=cfg.cloudinary_cloud_name,
            api_key=cfg.cloudinary_api_key,
            api_secret=cfg.cloudinary_api_secret,
        )

    if provider == "local":
        if cfg.is_production:
            raise StorageNotConfiguredError(
                "STORAGE_PROVIDER=local is disallowed in production (ephemeral filesystem). "
                "Configure a cloud object storage provider (s3, r2, gcs, or cloudinary)."
            )
        base_dir = cfg.local_storage_dir or os.path.join(os.getcwd(), ".dev_storage")
        return LocalDevStorageService(base_dir)

    raise StorageNotConfiguredError(
        f"Unsupported STORAGE_PROVIDER '{provider}'. Choose s3, r2, b2, minio, gcs, "
        "cloudinary, or local (development only)."
    )
