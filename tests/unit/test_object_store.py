from __future__ import annotations

import pytest
from plutus.providers.object_store.store import LocalFilesystemObjectStore, S3ObjectStore


def test_local_store_hashes(tmp_path) -> None:
    store = LocalFilesystemObjectStore(tmp_path)
    meta = store.put("a/b.txt", b"hello", content_type="text/plain")
    assert len(meta["sha256"]) == 64
    assert store.get("a/b.txt") == b"hello"
    assert store.exists("a/b.txt")


def test_s3_stub_not_wired() -> None:
    s3 = S3ObjectStore("bucket")
    with pytest.raises(NotImplementedError):
        s3.put("k", b"x")
