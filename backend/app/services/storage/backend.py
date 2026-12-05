import hashlib
import os
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import BinaryIO, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundError, ValidationError

SAFE_KEY_RE = re.compile(r"^[a-zA-Z0-9_\-./]+$")


def validate_storage_key(key: str) -> str:
    """Ensure storage keys are safe, relative, and free from path traversal."""
    normalized = key.replace("\\", "/").lstrip("/")
    if not normalized or ".." in normalized.split("/") or not SAFE_KEY_RE.match(normalized):
        raise ValidationError(f"Invalid object storage key: {key}", code="INVALID_STORAGE_KEY")
    return normalized


def compute_sha256_file(file_path: Path) -> str:
    digest = hashlib.sha256()
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class StorageBackend(ABC):
    """Abstract interface for secure object storage."""

    @abstractmethod
    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> dict:
        raise NotImplementedError

    @abstractmethod
    def put_file(self, key: str, local_path: Path, content_type: str = "application/octet-stream") -> dict:
        raise NotImplementedError

    @abstractmethod
    def put_stream(
        self,
        key: str,
        stream: BinaryIO,
        content_type: str = "application/octet-stream",
        max_bytes: Optional[int] = None,
    ) -> dict:
        raise NotImplementedError

    @abstractmethod
    def get_local_path(self, key: str, destination_dir: Optional[Path] = None) -> Path:
        """Return a readable local path (downloading to destination_dir for remote S3)."""
        raise NotImplementedError

    @abstractmethod
    def read_bytes(self, key: str) -> bytes:
        raise NotImplementedError

    @abstractmethod
    def exists(self, key: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete(self, key: str) -> None:
        raise NotImplementedError


class LocalSecureStorageBackend(StorageBackend):
    """Local filesystem object store with strict root confinement and atomic writes."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir.resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_path(self, key: str) -> Path:
        clean_key = validate_storage_key(key)
        target = (self.root_dir / clean_key).resolve()
        if self.root_dir not in target.parents and target != self.root_dir:
            raise ValidationError("Storage path escapes root directory", code="STORAGE_PATH_ESCAPE")
        return target

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> dict:
        target = self._resolve_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target.with_suffix(target.suffix + ".tmp")
        with open(tmp_path, "wb") as fh:
            fh.write(data)
        os.replace(tmp_path, target)
        return {
            "storage_key": validate_storage_key(key),
            "size_bytes": len(data),
            "checksum_sha256": hashlib.sha256(data).hexdigest(),
            "content_type": content_type,
        }

    def put_file(self, key: str, local_path: Path, content_type: str = "application/octet-stream") -> dict:
        if not local_path.exists():
            raise ResourceNotFoundError(f"Source file not found: {local_path}")
        target = self._resolve_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target.with_suffix(target.suffix + ".tmp")
        digest = hashlib.sha256()
        total_size = 0
        with open(local_path, "rb") as src, open(tmp_path, "wb") as dst:
            for chunk in iter(lambda: src.read(1024 * 1024), b""):
                dst.write(chunk)
                digest.update(chunk)
                total_size += len(chunk)
        os.replace(tmp_path, target)
        return {
            "storage_key": validate_storage_key(key),
            "size_bytes": total_size,
            "checksum_sha256": digest.hexdigest(),
            "content_type": content_type,
        }

    def put_stream(self, key: str, stream: BinaryIO, content_type: str = "application/octet-stream", max_bytes: Optional[int] = None) -> dict:
        target = self._resolve_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target.with_suffix(target.suffix + ".tmp")
        digest = hashlib.sha256()
        total_size = 0
        try:
            with open(tmp_path, "wb") as dst:
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    total_size += len(chunk)
                    if max_bytes is not None and total_size > max_bytes:
                        raise ValidationError(
                            f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes",
                            code="UPLOAD_TOO_LARGE",
                        )
                    dst.write(chunk)
                    digest.update(chunk)
            os.replace(tmp_path, target)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
        return {
            "storage_key": validate_storage_key(key),
            "size_bytes": total_size,
            "checksum_sha256": digest.hexdigest(),
            "content_type": content_type,
        }

    def get_local_path(self, key: str, destination_dir: Optional[Path] = None) -> Path:
        target = self._resolve_path(key)
        if not target.exists():
            raise ResourceNotFoundError(f"Stored object not found: {key}")
        return target

    def read_bytes(self, key: str) -> bytes:
        path = self.get_local_path(key)
        return path.read_bytes()

    def exists(self, key: str) -> bool:
        return self._resolve_path(key).exists()

    def delete(self, key: str) -> None:
        target = self._resolve_path(key)
        if target.exists():
            target.unlink()


class S3StorageBackend(StorageBackend):
    """S3 / MinIO compatible object storage backend."""

    def __init__(
        self,
        bucket_name: str,
        endpoint_url: Optional[str],
        access_key: str,
        secret_key: str,
        region_name: str = "us-east-1",
    ) -> None:
        self.bucket_name = bucket_name
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint_url or None,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region_name,
        )

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> dict:
        clean_key = validate_storage_key(key)
        try:
            self.client.put_object(
                Bucket=self.bucket_name,
                Key=clean_key,
                Body=data,
                ContentType=content_type,
            )
        except (BotoCoreError, ClientError) as exc:
            raise ValidationError(f"Failed to upload object to S3: {exc}", code="STORAGE_UPLOAD_FAILED") from exc
        return {
            "storage_key": clean_key,
            "size_bytes": len(data),
            "checksum_sha256": hashlib.sha256(data).hexdigest(),
            "content_type": content_type,
        }

    def put_file(self, key: str, local_path: Path, content_type: str = "application/octet-stream") -> dict:
        clean_key = validate_storage_key(key)
        if not local_path.exists():
            raise ResourceNotFoundError(f"Source file not found: {local_path}")
        try:
            self.client.upload_file(
                str(local_path),
                self.bucket_name,
                clean_key,
                ExtraArgs={"ContentType": content_type},
            )
        except (BotoCoreError, ClientError) as exc:
            raise ValidationError(f"Failed to upload file to S3: {exc}", code="STORAGE_UPLOAD_FAILED") from exc
        return {
            "storage_key": clean_key,
            "size_bytes": local_path.stat().st_size,
            "checksum_sha256": compute_sha256_file(local_path),
            "content_type": content_type,
        }

    def put_stream(
        self,
        key: str,
        stream: BinaryIO,
        content_type: str = "application/octet-stream",
        max_bytes: Optional[int] = None,
    ) -> dict:
        import tempfile

        clean_key = validate_storage_key(key)
        digest = hashlib.sha256()
        total_size = 0
        with tempfile.NamedTemporaryFile(delete=True) as tmp:
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                total_size += len(chunk)
                if max_bytes is not None and total_size > max_bytes:
                    raise ValidationError(
                        f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes",
                        code="UPLOAD_TOO_LARGE",
                    )
                tmp.write(chunk)
                digest.update(chunk)
            tmp.flush()
            tmp.seek(0)
            try:
                self.client.upload_fileobj(
                    tmp,
                    self.bucket_name,
                    clean_key,
                    ExtraArgs={"ContentType": content_type},
                )
            except (BotoCoreError, ClientError) as exc:
                raise ValidationError(f"Failed to upload stream to S3: {exc}", code="STORAGE_UPLOAD_FAILED") from exc
        return {
            "storage_key": clean_key,
            "size_bytes": total_size,
            "checksum_sha256": digest.hexdigest(),
            "content_type": content_type,
        }

    def get_local_path(self, key: str, destination_dir: Optional[Path] = None) -> Path:
        clean_key = validate_storage_key(key)
        dest_root = (destination_dir or Path("./storage_cache")).resolve()
        dest_root.mkdir(parents=True, exist_ok=True)
        dest_file = dest_root / Path(clean_key).name
        try:
            self.client.download_file(self.bucket_name, clean_key, str(dest_file))
        except (BotoCoreError, ClientError) as exc:
            raise ResourceNotFoundError(f"Object not found in S3: {clean_key} ({exc})") from exc
        return dest_file

    def read_bytes(self, key: str) -> bytes:
        clean_key = validate_storage_key(key)
        try:
            resp = self.client.get_object(Bucket=self.bucket_name, Key=clean_key)
            return resp["Body"].read()
        except (BotoCoreError, ClientError) as exc:
            raise ResourceNotFoundError(f"Object not found in S3: {clean_key} ({exc})") from exc

    def exists(self, key: str) -> bool:
        clean_key = validate_storage_key(key)
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=clean_key)
            return True
        except (BotoCoreError, ClientError):
            return False

    def delete(self, key: str) -> None:
        clean_key = validate_storage_key(key)
        self.client.delete_object(Bucket=self.bucket_name, Key=clean_key)


def get_storage_backend() -> StorageBackend:
    """Factory returning the configured storage backend."""
    settings = get_settings()
    if settings.STORAGE_BACKEND.lower() == "s3":
        return S3StorageBackend(
            bucket_name=settings.S3_BUCKET_NAME,
            endpoint_url=settings.S3_ENDPOINT_URL,
            access_key=settings.S3_ACCESS_KEY,
            secret_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
        )
    return LocalSecureStorageBackend(settings.storage_root_path)
