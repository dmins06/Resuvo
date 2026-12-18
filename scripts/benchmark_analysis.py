"""Reproducible local latency & throughput benchmark for Resuvo Quick Scan and Deep Scan.

Runs completely isolated against a temporary SQLite database, temporary local file storage,
offline ESCO taxonomy fixture (`OPEN_DATA_PROVIDER=offline`), and deterministic rule-based AI
(`AI_PROVIDER=rule_based`) via FastAPI's `TestClient`.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import statistics
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

SAMPLE_RESUME_PARAGRAPHS = [
    "Jordan Rivera",
    "jordan.rivera@example.com | +1-415-555-0142 | https://github.com/jordanrivera",
    "Summary",
    "Backend Software Engineer with 3+ years of experience building Python REST APIs, PostgreSQL schemas, and Dockerized services.",
    "Education",
    "B.Sc. in Computer Science, Pacific State University (2018 - 2022)",
    "Experience",
    "Software Engineer, CloudPulse Systems (Jun 2022 - Present)",
    "- Architected FastAPI microservices handling 30,000+ daily requests with 99.95% availability.",
    "- Reduced PostgreSQL query latency by 42% through composite indexing and query tuning.",
    "- Automated CI/CD pipelines and Docker deployments across 8 production services.",
    "- Implemented pytest integration suites increasing automated test coverage by 35%.",
    "Backend Intern, DataForge Labs (May 2021 - Aug 2021)",
    "- Built ETL ingestion scripts in Python and SQL processing 500,000 records per batch.",
    "Skills",
    "Python, FastAPI, SQL, PostgreSQL, Docker, Git, Automated Testing, REST API, Linux, CI/CD",
    "Projects",
    "Distributed Task Telemetry",
    "- Engineered an event collector sustaining 2,500 requests per second with structured metrics.",
]

SAMPLE_JD_TEXT = """Backend Python Engineer (Junior / Middle)

Responsibilities:
- Design, build, and maintain scalable REST APIs in Python and FastAPI.
- Optimize PostgreSQL schemas, indexes, and transactional queries.
- Collaborate on CI/CD automation, Docker packaging, and automated testing.

Required:
- Bachelor's degree in Computer Science or equivalent technical field.
- 2+ years of hands-on experience with Python, FastAPI, SQL, PostgreSQL, Docker, and Git.
- Experience with Automated Testing and REST API design.

Preferred:
- Kubernetes, Redis, Terraform, and CI/CD pipelines.
"""


def _build_sample_docx_bytes() -> bytes:
    import docx

    document = docx.Document()
    for para in SAMPLE_RESUME_PARAGRAPHS:
        document.add_paragraph(para)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (len(sorted_values) - 1) * (pct / 100.0)
    low = int(rank)
    high = min(low + 1, len(sorted_values) - 1)
    frac = rank - low
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * frac


def _summarize_scenario(
    name: str,
    requests_count: int,
    concurrency: int,
    latencies_ms: list[float],
    errors: int,
    total_wall_ms: float,
) -> dict[str, Any]:
    success_count = len(latencies_ms)
    sorted_lat = sorted(latencies_ms)
    error_rate_pct = (errors / requests_count * 100.0) if requests_count else 0.0
    throughput_rps = (requests_count / (total_wall_ms / 1000.0)) if total_wall_ms > 0 else 0.0

    return {
        "scenario": name,
        "requests": requests_count,
        "concurrency": concurrency,
        "success_count": success_count,
        "error_count": errors,
        "error_rate_pct": round(error_rate_pct, 2),
        "total_wall_ms": round(total_wall_ms, 2),
        "throughput_rps": round(throughput_rps, 2),
        "min_ms": round(sorted_lat[0], 2) if sorted_lat else 0.0,
        "avg_ms": round(statistics.mean(sorted_lat), 2) if sorted_lat else 0.0,
        "p50_ms": round(_percentile(sorted_lat, 50.0), 2),
        "p95_ms": round(_percentile(sorted_lat, 95.0), 2),
        "max_ms": round(sorted_lat[-1], 2) if sorted_lat else 0.0,
    }


def _run_scenario(
    *,
    name: str,
    app: Any,
    endpoint: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    requests_count: int,
    concurrency: int,
) -> dict[str, Any]:
    from fastapi.testclient import TestClient

    thread_local = threading.local()

    def _get_client() -> TestClient:
        client = getattr(thread_local, "client", None)
        if client is None:
            client = TestClient(app, raise_server_exceptions=False)
            thread_local.client = client
        return client

    def _one_request() -> tuple[bool, float]:
        client = _get_client()
        t0 = time.perf_counter()
        try:
            resp = client.post(endpoint, json=payload, headers=headers)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return resp.status_code == 201, elapsed_ms
        except Exception:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return False, elapsed_ms

    latencies_ms: list[float] = []
    errors = 0

    wall_start = time.perf_counter()
    if concurrency <= 1:
        for _ in range(requests_count):
            ok, elapsed_ms = _one_request()
            if ok:
                latencies_ms.append(elapsed_ms)
            else:
                errors += 1
    else:
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            futures = [pool.submit(_one_request) for _ in range(requests_count)]
            for future in as_completed(futures):
                ok, elapsed_ms = future.result()
                if ok:
                    latencies_ms.append(elapsed_ms)
                else:
                    errors += 1
    total_wall_ms = (time.perf_counter() - wall_start) * 1000.0

    return _summarize_scenario(
        name=name,
        requests_count=requests_count,
        concurrency=concurrency,
        latencies_ms=latencies_ms,
        errors=errors,
        total_wall_ms=total_wall_ms,
    )


def run_benchmark(requests_count: int = 20, concurrency: int = 4) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="resuvo-benchmark-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        db_path = tmp_path / "benchmark.db"
        storage_dir = tmp_path / "uploads"
        storage_dir.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{db_path}"

        os.environ["DATABASE_URL"] = db_url
        os.environ["STORAGE_PROVIDER"] = "local"
        os.environ["STORAGE_DIR"] = str(storage_dir)
        os.environ["OPEN_DATA_PROVIDER"] = "offline"
        os.environ["AI_PROVIDER"] = "rule_based"
        os.environ["APP_ENV"] = "development"
        os.environ["SEED_DEMO_DATA"] = "false"

        from app.config.settings import get_settings
        from app.infrastructure.database.seed import seed_defaults
        from app.infrastructure.database.session import configure_engine, init_db
        from app.main import create_app
        from fastapi.testclient import TestClient

        get_settings.cache_clear()
        engine, session_factory = configure_engine(db_url)
        init_db(engine)
        with session_factory() as db:
            seed_defaults(db)

        app = create_app()

        try:
            with TestClient(app) as setup_client:
                reg_resp = setup_client.post(
                    "/api/v1/auth/register",
                    json={
                        "email": "benchmark@example.com",
                        "password": "BenchPassword123!",
                        "full_name": "Benchmark Runner",
                        "target_career_level": "JUNIOR",
                    },
                )
                if reg_resp.status_code != 201:
                    raise RuntimeError(f"Failed to register benchmark user: {reg_resp.status_code} {reg_resp.text}")
                token = reg_resp.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}

                docx_bytes = _build_sample_docx_bytes()
                upload_resp = setup_client.post(
                    "/api/v1/resumes",
                    headers=headers,
                    data={"title": "Benchmark Resume"},
                    files={
                        "file": (
                            "benchmark_resume.docx",
                            docx_bytes,
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        )
                    },
                )
                if upload_resp.status_code != 201:
                    raise RuntimeError(f"Failed to upload benchmark resume: {upload_resp.status_code} {upload_resp.text}")
                resume_id = upload_resp.json()["id"]

                job_resp = setup_client.post(
                    "/api/v1/job-descriptions",
                    headers=headers,
                    json={
                        "title": "Backend Python Engineer",
                        "company": "Resuvo Bench",
                        "raw_text": SAMPLE_JD_TEXT,
                        "career_level": "JUNIOR",
                    },
                )
                if job_resp.status_code != 201:
                    raise RuntimeError(f"Failed to create benchmark JD: {job_resp.status_code} {job_resp.text}")
                jd_id = job_resp.json()["id"]

                # Warm-up request for each endpoint before timing
                warm_quick = setup_client.post(
                    "/api/v1/analysis/quick-scan",
                    headers=headers,
                    json={"resume_id": resume_id, "career_level": "JUNIOR"},
                )
                if warm_quick.status_code != 201:
                    raise RuntimeError(f"Warmup quick-scan failed: {warm_quick.status_code} {warm_quick.text}")

                warm_deep = setup_client.post(
                    "/api/v1/analysis/deep-scan",
                    headers=headers,
                    json={"resume_id": resume_id, "job_description_id": jd_id, "career_level": "JUNIOR"},
                )
                if warm_deep.status_code != 201:
                    raise RuntimeError(f"Warmup deep-scan failed: {warm_deep.status_code} {warm_deep.text}")

            scenarios = [
                _run_scenario(
                    name="Quick Scan (Sequential)",
                    app=app,
                    endpoint="/api/v1/analysis/quick-scan",
                    payload={"resume_id": resume_id, "career_level": "JUNIOR"},
                    headers=headers,
                    requests_count=requests_count,
                    concurrency=1,
                ),
                _run_scenario(
                    name=f"Quick Scan (Concurrent x{concurrency})",
                    app=app,
                    endpoint="/api/v1/analysis/quick-scan",
                    payload={"resume_id": resume_id, "career_level": "JUNIOR"},
                    headers=headers,
                    requests_count=requests_count,
                    concurrency=concurrency,
                ),
                _run_scenario(
                    name="Deep Scan (Sequential)",
                    app=app,
                    endpoint="/api/v1/analysis/deep-scan",
                    payload={"resume_id": resume_id, "job_description_id": jd_id, "career_level": "JUNIOR"},
                    headers=headers,
                    requests_count=requests_count,
                    concurrency=1,
                ),
                _run_scenario(
                    name=f"Deep Scan (Concurrent x{concurrency})",
                    app=app,
                    endpoint="/api/v1/analysis/deep-scan",
                    payload={"resume_id": resume_id, "job_description_id": jd_id, "career_level": "JUNIOR"},
                    headers=headers,
                    requests_count=requests_count,
                    concurrency=concurrency,
                ),
            ]

            return {
                "config": {
                    "database": "temporary_sqlite",
                    "open_data_provider": "offline",
                    "ai_provider": "rule_based",
                    "transport": "fastapi.testclient.TestClient",
                    "requests_per_scenario": requests_count,
                    "concurrency": concurrency,
                },
                "results": scenarios,
            }
        finally:
            engine.dispose()
            get_settings.cache_clear()


def _format_markdown_table(results: list[dict[str, Any]]) -> str:
    header = (
        "| Scenario | Requests | Concurrency | Success | Errors | Error Rate (%) | "
        "Throughput (req/s) | Min (ms) | Avg (ms) | P50 (ms) | P95 (ms) | Max (ms) |"
    )
    sep = "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
    rows = [header, sep]
    for r in results:
        rows.append(
            f"| {r['scenario']} | {r['requests']} | {r['concurrency']} | {r['success_count']} | "
            f"{r['error_count']} | {r['error_rate_pct']:.2f}% | {r['throughput_rps']:.2f} | "
            f"{r['min_ms']:.2f} | {r['avg_ms']:.2f} | {r['p50_ms']:.2f} | "
            f"{r['p95_ms']:.2f} | {r['max_ms']:.2f} |"
        )
    return "\n".join(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark Resuvo Quick Scan and Deep Scan endpoints.")
    parser.add_argument("--requests", type=int, default=20, help="Number of requests per scenario (default: 20).")
    parser.add_argument("--concurrency", type=int, default=4, help="ThreadPoolExecutor concurrency (default: 4).")
    parser.add_argument("--json-only", action="store_true", help="Output JSON only.")
    args = parser.parse_args()

    report = run_benchmark(requests_count=args.requests, concurrency=args.concurrency)
    if args.json_only:
        print(json.dumps(report, indent=2))
        return 0

    print("### Resuvo Analysis Benchmark (Offline ESCO + Rule-Based AI + Temp SQLite)\n")
    print(_format_markdown_table(report["results"]))
    print("\n```json")
    print(json.dumps(report, indent=2))
    print("```")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
