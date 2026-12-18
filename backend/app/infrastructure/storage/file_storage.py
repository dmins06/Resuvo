import re
import shutil
from abc import ABC, abstractmethod
from pathlib import Path, PurePosixPath
from urllib.parse import quote

import httpx

from app.config.settings import get_settings

_SAFE_SEGMENT_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    basename = Path(filename.replace("\\", "/")).name
    cleaned = _SAFE_SEGMENT_RE.sub("_", basename).strip("._")
    return cleaned or "resume_file"


def build_storage_path(user_id: str, resume_id: str, filename: str) -> str:
    """Construct a normalized relative storage path `{user_id}/{resume_id}/{filename}`."""
    safe_user = _SAFE_SEGMENT_RE.sub("_", user_id.strip())
    safe_resume = _SAFE_SEGMENT_RE.sub("_", resume_id.strip())
    if not safe_user or not safe_resume:
        raise ValueError("user_id and resume_id must be non-empty.")
    safe_name = _sanitize_filename(filename)
    return f"{safe_user}/{safe_resume}/{safe_name}"


def _normalize_relative_path(raw_path: str) -> str:
    """Validate and normalize a relative POSIX storage path, blocking traversal attempts."""
    if not raw_path or "\x00" in raw_path:
        raise ValueError("Invalid storage path.")
    normalized_input = raw_path.replace("\\", "/").strip()
    if normalized_input.startswith("/"):
        raise ValueError("Absolute storage paths are not allowed.")

    posix = PurePosixPath(normalized_input)
    parts: list[str] = [p for p in posix.parts if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise ValueError("Path traversal segments are not allowed in storage path.")

    return "/".join(parts)


class FileStorageProvider(ABC):
    """Abstract interface for resume file persistence."""

    @abstractmethod
    def save_file(
        self,
        storage_path: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Persist file bytes at `storage_path` and return the canonical storage path."""

    @abstractmethod
    def read_file(self, storage_path: str) -> bytes:
        """Read and return raw bytes stored at `storage_path`."""

    @abstractmethod
    def delete_file(self, storage_path: str) -> bool:
        """Delete a single file at `storage_path`. Returns True if deleted, False if absent."""

    @abstractmethod
    def delete_prefix(self, prefix: str) -> int:
        """Delete all files under `prefix` (e.g., `{user_id}/`). Returns count deleted."""


class LocalFileStorage(FileStorageProvider):
    """Local filesystem storage rooted at `base_dir` with strict path-traversal guards."""

    def __init__(self, base_dir: str) -> None:
        if not base_dir or not base_dir.strip():
            raise ValueError("LocalFileStorage requires a non-empty base_dir.")
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, storage_path: str) -> tuple[Path, str]:
        normalized = _normalize_relative_path(storage_path)
        target = (self.base_dir / normalized).resolve()
        if target == self.base_dir or not target.is_relative_to(self.base_dir):
            raise ValueError("Resolved path escapes storage base directory.")
        return target, normalized

    def _cleanup_empty_parents(self, directory: Path) -> None:
        current = directory
        while current != self.base_dir and current.is_relative_to(self.base_dir):
            try:
                current.rmdir()
            except OSError:
                break
            current = current.parent

    def save_file(
        self,
        storage_path: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        target, normalized = self._resolve_safe_path(storage_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return normalized

    def read_file(self, storage_path: str) -> bytes:
        target, _ = self._resolve_safe_path(storage_path)
        if not target.is_file():
            raise FileNotFoundError(f"Stored file not found: {storage_path}")
        return target.read_bytes()

    def delete_file(self, storage_path: str) -> bool:
        target, _ = self._resolve_safe_path(storage_path)
        if not target.is_file():
            return False
        parent = target.parent
        target.unlink()
        self._cleanup_empty_parents(parent)
        return True

    def delete_prefix(self, prefix: str) -> int:
        target, _ = self._resolve_safe_path(prefix)
        if not target.exists():
            return 0
        if target.is_file():
            parent = target.parent
            target.unlink()
            self._cleanup_empty_parents(parent)
            return 1

        file_count = sum(1 for item in target.rglob("*") if item.is_file())
        parent = target.parent
        shutil.rmtree(target)
        self._cleanup_empty_parents(parent)
        return file_count


class SupabaseStorageProvider(FileStorageProvider):
    """Supabase Storage REST API adapter using httpx."""

    def __init__(
        self,
        supabase_url: str,
        service_role_key: str,
        bucket: str = "resumes",
        timeout: float = 15.0,
    ) -> None:
        if not supabase_url or not supabase_url.strip():
            raise RuntimeError("Supabase Storage misconfigured: SUPABASE_URL is required.")
        if not service_role_key or not service_role_key.strip():
            raise RuntimeError(
                "Supabase Storage misconfigured: SUPABASE_SERVICE_ROLE_KEY is required."
            )
        if not bucket or not bucket.strip():
            raise RuntimeError(
                "Supabase Storage misconfigured: SUPABASE_STORAGE_BUCKET is required."
            )

        self.base_url = supabase_url.rstrip("/")
        self.service_role_key = service_role_key.strip()
        self.bucket = bucket.strip()
        self.timeout = timeout

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.service_role_key}",
            "apikey": self.service_role_key,
        }
        if extra:
            headers.update(extra)
        return headers

    def _object_url(self, normalized_path: str) -> str:
        encoded_path = quote(normalized_path, safe="/")
        return f"{self.base_url}/storage/v1/object/{self.bucket}/{encoded_path}"

    def save_file(
        self,
        storage_path: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        normalized = _normalize_relative_path(storage_path)
        url = self._object_url(normalized)
        headers = self._headers({"Content-Type": content_type, "x-upsert": "true"})
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(url, headers=headers, content=content)
            response.raise_for_status()
        return normalized

    def read_file(self, storage_path: str) -> bytes:
        normalized = _normalize_relative_path(storage_path)
        url = self._object_url(normalized)
        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(url, headers=self._headers())
            if response.status_code == 404:
                raise FileNotFoundError(f"Stored file not found in Supabase: {normalized}")
            response.raise_for_status()
            return response.content

    def delete_file(self, storage_path: str) -> bool:
        normalized = _normalize_relative_path(storage_path)
        url = f"{self.base_url}/storage/v1/object/{self.bucket}"
        with httpx.Client(timeout=self.timeout) as client:
            response = client.request(
                "DELETE",
                url,
                headers=self._headers({"Content-Type": "application/json"}),
                json={"prefixes": [normalized]},
            )
            if response.status_code == 404:
                return False
            response.raise_for_status()
            deleted = response.json()
            return bool(deleted)

    def _list_paths_recursive(self, client: httpx.Client, prefix: str) -> list[str]:
        list_url = f"{self.base_url}/storage/v1/object/list/{self.bucket}"
        collected: list[str] = []
        offset = 0
        limit = 100

        while True:
            response = client.post(
                list_url,
                headers=self._headers({"Content-Type": "application/json"}),
                json={"prefix": prefix, "limit": limit, "offset": offset},
            )
            response.raise_for_status()
            items = response.json()
            if not items:
                break
            for item in items:
                name = item.get("name")
                if not name:
                    continue
                full_path = f"{prefix.rstrip('/')}/{name}" if prefix else name
                if item.get("id") is None:
                    collected.extend(self._list_paths_recursive(client, full_path))
                else:
                    collected.append(full_path)
            if len(items) < limit:
                break
            offset += limit

        return collected

    def delete_prefix(self, prefix: str) -> int:
        normalized = _normalize_relative_path(prefix)
        with httpx.Client(timeout=self.timeout) as client:
            paths = self._list_paths_recursive(client, normalized)
            if not paths:
                return 0
            delete_url = f"{self.base_url}/storage/v1/object/{self.bucket}"
            response = client.request(
                "DELETE",
                delete_url,
                headers=self._headers({"Content-Type": "application/json"}),
                json={"prefixes": paths},
            )
            response.raise_for_status()
            return len(paths)


def get_storage_provider() -> FileStorageProvider:
    """Factory returning the configured FileStorageProvider instance."""
    settings = get_settings()
    provider = settings.STORAGE_PROVIDER.strip().lower()
    if provider == "supabase":
        return SupabaseStorageProvider(
            supabase_url=settings.SUPABASE_URL,
            service_role_key=settings.SUPABASE_SERVICE_ROLE_KEY,
            bucket=settings.SUPABASE_STORAGE_BUCKET,
        )
    if provider == "local":
        return LocalFileStorage(settings.STORAGE_DIR)
    raise ValueError(f"Unsupported STORAGE_PROVIDER: {settings.STORAGE_PROVIDER}")
