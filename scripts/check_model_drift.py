"""Detect drift across FastAPI OpenAPI schema, SQLAlchemy ERD, and frontend TypeScript API contracts."""

from __future__ import annotations

import copy
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
OPENAPI_PATH = ROOT_DIR / "docs" / "api" / "openapi.json"
ERD_GENERATOR_PATH = ROOT_DIR / "scripts" / "generate_erd.py"
GENERATED_ERD_PATH = ROOT_DIR / "docs" / "diagrams" / "generated" / "erd.mmd"
FRONTEND_DIR = ROOT_DIR / "frontend"
GENERATED_API_TYPES_PATH = FRONTEND_DIR / "src" / "types" / "generated-api.ts"
FRONTEND_SERVICE_PATH = FRONTEND_DIR / "src" / "services" / "api.ts"

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


def _load_fastapi_app() -> Any:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    from app.main import app  # type: ignore[import-not-found]

    return app


def _normalize_schema_node(node: Any) -> Any:
    """Strip Pydantic/FastAPI minor-version cosmetic differences without hiding real schema changes."""
    if isinstance(node, list):
        return [_normalize_schema_node(item) for item in node]
    if not isinstance(node, dict):
        return node

    cleaned: dict[str, Any] = {k: _normalize_schema_node(v) for k, v in node.items()}

    # Newer FastAPI/Pydantic emits contentMediaType on UploadFile binary fields
    if (
        cleaned.get("type") == "string"
        and cleaned.get("format") == "binary"
        and cleaned.get("contentMediaType") == "application/octet-stream"
    ):
        cleaned.pop("contentMediaType", None)

    # JSON Schema treats untyped object as allowing additionalProperties by default
    if (
        cleaned.get("type") == "object"
        and "properties" not in cleaned
        and cleaned.get("additionalProperties") is True
    ):
        cleaned.pop("additionalProperties", None)

    return cleaned


def _normalize_openapi(spec: dict[str, Any]) -> dict[str, Any]:
    normalized = _normalize_schema_node(copy.deepcopy(spec))
    schemas = normalized.get("components", {}).get("schemas", {})
    validation_err = schemas.get("ValidationError")
    if isinstance(validation_err, dict):
        props = validation_err.get("properties")
        if isinstance(props, dict):
            # Pydantic 2.10 vs 2.11+ differs on internal ValidationError optional metadata;
            # Resuvo overrides RequestValidationError with StandardErrorPayload at runtime.
            props.pop("ctx", None)
            props.pop("input", None)
    return normalized


def _format_diff(expected_text: str, actual_text: str, from_label: str, to_label: str, max_lines: int = 80) -> str:
    diff_lines = list(
        difflib.unified_diff(
            expected_text.splitlines(),
            actual_text.splitlines(),
            fromfile=from_label,
            tofile=to_label,
            lineterm="",
        )
    )
    if len(diff_lines) > max_lines:
        diff_lines = diff_lines[:max_lines] + [f"... ({len(diff_lines) - max_lines} more diff lines truncated)"]
    return "\n".join(diff_lines)


def check_openapi_drift(app: Any) -> bool:
    """Compare live FastAPI app.openapi() against tracked docs/api/openapi.json."""
    if not OPENAPI_PATH.exists():
        print(f"[FAIL] Tracked OpenAPI file missing: {OPENAPI_PATH}", file=sys.stderr)
        print("       Run: /tmp/resuvo-venv/bin/python scripts/export_openapi.py", file=sys.stderr)
        return False

    live_raw = app.openapi()
    tracked_raw = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))

    live_paths = live_raw.get("paths", {})
    tracked_paths = tracked_raw.get("paths", {})

    added_paths = sorted(set(live_paths) - set(tracked_paths))
    removed_paths = sorted(set(tracked_paths) - set(live_paths))

    method_mismatches: list[str] = []
    for path in sorted(set(live_paths) & set(tracked_paths)):
        live_methods = {m.lower() for m in live_paths[path] if m.lower() in HTTP_METHODS}
        tracked_methods = {m.lower() for m in tracked_paths[path] if m.lower() in HTTP_METHODS}
        if live_methods != tracked_methods:
            method_mismatches.append(
                f"  - {path}: live={sorted(live_methods)}, tracked={sorted(tracked_methods)}"
            )

    live_norm = _normalize_openapi(live_raw)
    tracked_norm = _normalize_openapi(tracked_raw)

    live_schemas = live_norm.get("components", {}).get("schemas", {})
    tracked_schemas = tracked_norm.get("components", {}).get("schemas", {})
    added_schemas = sorted(set(live_schemas) - set(tracked_schemas))
    removed_schemas = sorted(set(tracked_schemas) - set(live_schemas))

    if live_norm == tracked_norm and not (added_paths or removed_paths or method_mismatches):
        print(
            f"[OK] OpenAPI schema synchronized ({len(live_paths)} paths, {len(live_schemas)} component schemas)."
        )
        return True

    print("[FAIL] OpenAPI drift detected between backend FastAPI app and docs/api/openapi.json:", file=sys.stderr)
    if added_paths:
        print(f"  Added endpoints not in openapi.json: {added_paths}", file=sys.stderr)
    if removed_paths:
        print(f"  Removed endpoints still in openapi.json: {removed_paths}", file=sys.stderr)
    if method_mismatches:
        print("  HTTP method mismatches:", file=sys.stderr)
        for line in method_mismatches:
            print(line, file=sys.stderr)
    if added_schemas:
        print(f"  Added schemas: {added_schemas}", file=sys.stderr)
    if removed_schemas:
        print(f"  Removed schemas: {removed_schemas}", file=sys.stderr)

    tracked_json = json.dumps(tracked_norm, indent=2, sort_keys=True) + "\n"
    live_json = json.dumps(live_norm, indent=2, sort_keys=True) + "\n"
    diff = _format_diff(tracked_json, live_json, "docs/api/openapi.json (normalized)", "app.openapi() (normalized)")
    if diff:
        print(diff, file=sys.stderr)
    print("  Fix: regenerate docs/api/openapi.json via scripts/export_openapi.py", file=sys.stderr)
    return False


def check_erd_drift() -> bool:
    """Compare SQLAlchemy-generated ERD against docs/diagrams/generated/erd.mmd if available."""
    if not ERD_GENERATOR_PATH.exists():
        print("[SKIP] scripts/generate_erd.py not present; skipping SQLAlchemy ERD drift check.")
        return True

    if not GENERATED_ERD_PATH.exists():
        print(
            f"[SKIP] {GENERATED_ERD_PATH.relative_to(ROOT_DIR)} not yet generated; skipping ERD drift check."
        )
        return True

    generator_src = ERD_GENERATOR_PATH.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_erd = Path(tmp_dir) / "erd.mmd"
        cmd = [sys.executable, str(ERD_GENERATOR_PATH)]
        if "--output" in generator_src:
            cmd.extend(["--output", str(tmp_erd)])
        proc = subprocess.run(cmd, cwd=ROOT_DIR, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            print(f"[FAIL] scripts/generate_erd.py failed (exit {proc.returncode}):", file=sys.stderr)
            print(proc.stderr or proc.stdout, file=sys.stderr)
            return False

        generated_text = tmp_erd.read_text(encoding="utf-8") if tmp_erd.exists() else proc.stdout
        tracked_text = GENERATED_ERD_PATH.read_text(encoding="utf-8")
        if generated_text == tracked_text:
            print(f"[OK] Generated ERD synchronized ({GENERATED_ERD_PATH.relative_to(ROOT_DIR)}).")
            return True

        print("[FAIL] SQLAlchemy ERD drift detected against docs/diagrams/generated/erd.mmd:", file=sys.stderr)
        print(_format_diff(tracked_text, generated_text, "tracked erd.mmd", "generated erd.mmd"), file=sys.stderr)
        return False


def _build_node_env() -> dict[str, str]:
    env = os.environ.copy()
    if shutil.which("node", path=env.get("PATH")):
        return env

    nvm_dir = Path.home() / ".nvm" / "versions" / "node"
    if nvm_dir.is_dir():
        candidates = sorted(nvm_dir.iterdir(), reverse=True)
        for candidate in candidates:
            bin_dir = candidate / "bin"
            if (bin_dir / "node").is_file():
                env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
                return env
    return env


def check_frontend_generated_types() -> bool:
    """Regenerate openapi-typescript output into a temp file and compare with generated-api.ts."""
    if not OPENAPI_PATH.exists():
        print(f"[FAIL] Cannot check frontend types because {OPENAPI_PATH} is missing.", file=sys.stderr)
        return False

    if not GENERATED_API_TYPES_PATH.exists():
        print(f"[FAIL] Missing {GENERATED_API_TYPES_PATH.relative_to(ROOT_DIR)}.", file=sys.stderr)
        print("       Run: cd frontend && npm run generate:api-types", file=sys.stderr)
        return False

    env = _build_node_env()
    local_bin = FRONTEND_DIR / "node_modules" / ".bin" / "openapi-typescript"
    if local_bin.is_file():
        base_cmd = [str(local_bin)]
    elif shutil.which("npx", path=env.get("PATH")):
        base_cmd = ["npx", "--no-install", "openapi-typescript"]
    else:
        print(
            "[FAIL] Neither frontend/node_modules/.bin/openapi-typescript nor npx was found.",
            file=sys.stderr,
        )
        return False

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_ts = Path(tmp_dir) / "generated-api.ts"
        cmd = [*base_cmd, str(OPENAPI_PATH), "-o", str(tmp_ts)]
        proc = subprocess.run(cmd, cwd=FRONTEND_DIR, env=env, capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not tmp_ts.exists():
            print("[FAIL] openapi-typescript execution failed:", file=sys.stderr)
            print(proc.stderr or proc.stdout, file=sys.stderr)
            return False

        generated_text = tmp_ts.read_text(encoding="utf-8")
        tracked_text = GENERATED_API_TYPES_PATH.read_text(encoding="utf-8")

    if generated_text == tracked_text:
        print(
            f"[OK] Frontend generated API types synchronized ({GENERATED_API_TYPES_PATH.relative_to(ROOT_DIR)})."
        )
        return True

    print("[FAIL] Drift detected in frontend/src/types/generated-api.ts:", file=sys.stderr)
    print(
        _format_diff(tracked_text, generated_text, "frontend/src/types/generated-api.ts", "openapi-typescript output"),
        file=sys.stderr,
    )
    print("  Fix: cd frontend && npm run generate:api-types", file=sys.stderr)
    return False


def _canonicalize_route_pattern(path: str) -> tuple[str, ...]:
    trimmed = path.strip("/")
    if not trimmed:
        return ()
    segments = trimmed.split("/")
    return tuple("{param}" if (seg.startswith("{") and seg.endswith("}")) else seg for seg in segments)


def _extract_frontend_api_calls(service_path: Path) -> list[tuple[int, str, str]]:
    """Parse request<T>(...) calls in frontend/src/services/api.ts into (line, METHOD, /api/v1/...)."""
    content = service_path.read_text(encoding="utf-8")
    api_section_start = content.find("export const api =")
    if api_section_start == -1:
        return []
    body = content[api_section_start:]
    base_line = content[:api_section_start].count("\n")

    call_pattern = re.compile(
        r"request<[^>]+>\(\s*(['\"`])(?P<path>.*?)\1\s*(?:,\s*\{(?P<opts>.*?)\}\s*)?\)",
        re.DOTALL,
    )
    method_pattern = re.compile(r"\bmethod\s*:\s*['\"]([A-Za-z]+)['\"]")

    calls: list[tuple[int, str, str]] = []
    for match in call_pattern.finditer(body):
        raw_path = match.group("path")
        opts = match.group("opts") or ""

        # Strip optional template query suffix like ${qs ? `?${qs}` : ''} or static ?...
        clean_path = re.sub(r"\$\{[^}]*\?\s*`[^`]*`\s*:[^}]*\}", "", raw_path)
        clean_path = clean_path.split("?", 1)[0]
        # Replace template interpolations like ${encodeURIComponent(id)} with {param}
        clean_path = re.sub(r"\$\{[^}]+\}", "{param}", clean_path)
        if not clean_path.startswith("/"):
            clean_path = "/" + clean_path
        full_path = f"/api/v1{clean_path}"

        method_match = method_pattern.search(opts)
        method = method_match.group(1).upper() if method_match else "GET"
        line_no = base_line + body[: match.start()].count("\n") + 1
        calls.append((line_no, method, full_path))

    return calls


def check_frontend_service_routes(app: Any) -> bool:
    """Validate that every path/method in frontend/src/services/api.ts exists in backend FastAPI routes."""
    if not FRONTEND_SERVICE_PATH.exists():
        print(f"[FAIL] Missing frontend service file: {FRONTEND_SERVICE_PATH}", file=sys.stderr)
        return False

    backend_routes: set[tuple[str, tuple[str, ...]]] = set()
    for route in app.routes:
        methods = getattr(route, "methods", None)
        path = getattr(route, "path", None)
        if not methods or not path:
            continue
        pattern = _canonicalize_route_pattern(path)
        for method in methods:
            if method.upper() in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                backend_routes.add((method.upper(), pattern))

    calls = _extract_frontend_api_calls(FRONTEND_SERVICE_PATH)
    if not calls:
        print(f"[FAIL] Could not extract any request<T>(...) calls from {FRONTEND_SERVICE_PATH}", file=sys.stderr)
        return False

    mismatches: list[str] = []
    for line_no, method, full_path in calls:
        pattern = _canonicalize_route_pattern(full_path)
        if (method, pattern) not in backend_routes:
            mismatches.append(f"  - line {line_no}: {method} {full_path} (no matching FastAPI route)")

    if mismatches:
        print("[FAIL] Frontend service route drift detected in frontend/src/services/api.ts:", file=sys.stderr)
        for msg in mismatches:
            print(msg, file=sys.stderr)
        return False

    print(
        f"[OK] Frontend service routes verified ({len(calls)} operations in frontend/src/services/api.ts match backend router)."
    )
    return True


def main() -> int:
    try:
        app = _load_fastapi_app()
    except (ImportError, RuntimeError, OSError) as exc:
        print(f"[FAIL] Unable to import FastAPI app from backend/app/main.py: {exc}", file=sys.stderr)
        return 1

    results = [
        check_openapi_drift(app),
        check_erd_drift(),
        check_frontend_generated_types(),
        check_frontend_service_routes(app),
    ]

    if all(results):
        print("\nAll model, OpenAPI, and frontend contract checks passed.")
        return 0

    print("\nContract/model drift check failed.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
