"""Export FastAPI OpenAPI schema to docs/api/openapi.json and verify core /api/v1/ routes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
OUTPUT_PATH = ROOT_DIR / "docs" / "api" / "openapi.json"

REQUIRED_CORE_PATHS = [
    "/api/v1/health",
    "/api/v1/auth/register",
    "/api/v1/auth/login",
    "/api/v1/users/me",
    "/api/v1/resumes",
    "/api/v1/job-descriptions",
    "/api/v1/analysis",
    "/api/v1/analysis/quick-scan",
    "/api/v1/analysis/deep-scan",
    "/api/v1/admin/scoring-profiles",
]


def _normalize_path(path: str) -> str:
    if path != "/" and path.endswith("/"):
        return path.rstrip("/")
    return path


def main() -> int:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    main_py = BACKEND_DIR / "app" / "main.py"
    if not main_py.exists():
        print(
            f"[ERROR] {main_py} does not exist yet. "
            "Run this script after Wave 3 merges backend/app/main.py.",
            file=sys.stderr,
        )
        return 1

    try:
        from app.main import app  # type: ignore import-not-found
    except (ImportError, RuntimeError, OSError) as exc:
        print(f"[ERROR] Failed to import `app` from `app.main`: {exc}", file=sys.stderr)
        return 1

    schema = app.openapi()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    raw_paths = set(schema.get("paths", {}).keys())
    normalized_paths = {_normalize_path(p) for p in raw_paths}

    missing = [p for p in REQUIRED_CORE_PATHS if _normalize_path(p) not in normalized_paths]
    if missing:
        print("[FAIL] Exported OpenAPI schema is missing required core paths:", file=sys.stderr)
        for path in missing:
            print(f"  - {path}", file=sys.stderr)
        return 1

    print(f"[OK] Exported OpenAPI schema ({len(raw_paths)} paths) to {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
