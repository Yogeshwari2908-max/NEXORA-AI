import hashlib
import os
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import get_settings


class StorageBackend(ABC):
    """Abstract file storage interface so local disk or object storage can be swapped cleanly."""

    @abstractmethod
    def save(self, user_id: str, filename: str, data: bytes) -> str:
        """Persist bytes and return an opaque storage key/path."""

    @abstractmethod
    def read(self, storage_path: str) -> bytes:
        """Read bytes from storage."""

    @abstractmethod
    def delete(self, storage_path: str) -> None:
        """Delete file if it exists."""

    @abstractmethod
    def exists(self, storage_path: str) -> bool:
        """Return whether the stored file exists."""


class LocalFileStorage(StorageBackend):
    """Local filesystem storage scoped per user directory."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir.resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _safe_resolve(self, storage_path: str) -> Path:
        resolved = (self.base_dir / storage_path).resolve()
        if not str(resolved).startswith(str(self.base_dir)):
            raise ValueError("Invalid storage path traversal attempt.")
        return resolved

    def save(self, user_id: str, filename: str, data: bytes) -> str:
        safe_ext = Path(filename).suffix.lower()
        rel_path = f"{user_id}/{uuid.uuid4().hex}{safe_ext}"
        full_path = self._safe_resolve(rel_path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(data)
        return rel_path

    def read(self, storage_path: str) -> bytes:
        full_path = self._safe_resolve(storage_path)
        return full_path.read_bytes()

    def delete(self, storage_path: str) -> None:
        full_path = self._safe_resolve(storage_path)
        if full_path.exists():
            os.remove(full_path)

    def exists(self, storage_path: str) -> bool:
        full_path = self._safe_resolve(storage_path)
        return full_path.exists()


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_storage() -> StorageBackend:
    settings = get_settings()
    return LocalFileStorage(settings.upload_path)
