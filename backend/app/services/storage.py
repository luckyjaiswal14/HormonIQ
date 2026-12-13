"""Secure object storage abstraction. Keys are server-generated; user filenames are never used as paths."""
from __future__ import annotations

import re
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from ..config import get_settings

_KEY_RE = re.compile(r"^[a-z0-9_\-]+/[a-f0-9]{32}(\.[a-z0-9]{2,4})?$")


def new_key(prefix: str, ext: str = "") -> str:
    return f"{prefix}/{uuid.uuid4().hex}{('.' + ext) if ext else ''}"


class Storage(Protocol):
    def put(self, key: str, data: bytes) -> None: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...


class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        if not _KEY_RE.match(key):
            raise ValueError("invalid storage key")
        p = (self.root / key).resolve()
        if self.root not in p.parents:
            raise ValueError("path traversal blocked")
        return p

    def put(self, key: str, data: bytes) -> None:
        p = self._path(key); p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


class S3Storage:
    """S3-compatible (AWS S3, MinIO, R2...). Requires `pip install boto3` and S3_* env variables."""

    def __init__(self):
        import boto3  # lazy: optional dependency
        s = get_settings()
        self.bucket = s.s3_bucket
        self.c = boto3.client("s3", endpoint_url=s.s3_endpoint_url or None, region_name=s.s3_region or None)

    def put(self, key: str, data: bytes) -> None:
        self.c.put_object(Bucket=self.bucket, Key=key, Body=data, ServerSideEncryption="AES256")

    def get(self, key: str) -> bytes:
        return self.c.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def delete(self, key: str) -> None:
        self.c.delete_object(Bucket=self.bucket, Key=key)


@lru_cache
def get_storage() -> Storage:
    s = get_settings()
    return S3Storage() if s.storage_backend == "s3" else LocalStorage(s.storage_dir)
