from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ObjectStore(Protocol):
    def put(self, key: str, data: bytes, *, content_type: str = "application/octet-stream") -> dict: ...

    def get(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...


class LocalFilesystemObjectStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, key: str, data: bytes, *, content_type: str = "application/octet-stream") -> dict:
        digest = hashlib.sha256(data).hexdigest()
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {"key": key, "sha256": digest, "bytes": len(data), "content_type": content_type}

    def get(self, key: str) -> bytes:
        return (self.root / key).read_bytes()

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()


class S3ObjectStore:
    """Stub. Not wired in v1."""

    def __init__(self, bucket: str) -> None:
        self.bucket = bucket

    def put(self, key: str, data: bytes, *, content_type: str = "application/octet-stream") -> dict:
        raise NotImplementedError("S3ObjectStore is not wired")

    def get(self, key: str) -> bytes:
        raise NotImplementedError("S3ObjectStore is not wired")

    def exists(self, key: str) -> bool:
        raise NotImplementedError("S3ObjectStore is not wired")
