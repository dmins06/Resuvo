import httpx
import pytest
from app.config.settings import get_settings

from tests.conftest import make_sample_docx_bytes, make_sample_pdf_bytes

_SAMPLE_CV_TEXT = """Alex Morgan
alex.morgan@example.com | +1-415-555-0199 | https://github.com/alexmorgan

Summary
Junior backend software engineer building REST APIs with Python, FastAPI, and SQL.

Education
B.Sc. in Computer Science, Tech University (2019 - 2023)

Experience
Junior Software Engineer, DataPulse (Jul 2023 - Present)
- Developed FastAPI microservices serving 25,000 daily requests with 99.9% uptime.
- Optimized SQL queries and PostgreSQL indexes, reducing API latency by 35%.
- Built automated pytest integration suites increasing test coverage by 28%.

Skills
Python, FastAPI, SQL, PostgreSQL, Docker, Git, Automated Testing, REST APIs

Projects
TaskQueue Worker
- Implemented asynchronous job processing handling 1,500 tasks per minute.
"""

_SAMPLE_CV_V2_TEXT = _SAMPLE_CV_TEXT + "\nCertifications\nAWS Certified Cloud Practitioner\n"

_SAMPLE_JD_TEXT = """Backend Python Engineer (Junior)

Responsibilities:
- Design and maintain backend APIs using Python and FastAPI.
- Manage relational schemas in PostgreSQL and SQL.

Required:
- Bachelor's degree in Computer Science or related field.
- 1+ years of experience with Python, FastAPI, SQL, Docker, and Git.
- Experience with Kubernetes and Terraform for cloud deployments.

Preferred:
- Redis and CI/CD pipelines.
"""


def _register_and_login(
    client,
    email: str = "candidate_int@resuvo.demo",
    password: str = "StrongPass123!",
    full_name: str = "Integration Candidate",
    career_level: str = "JUNIOR",
) -> tuple[dict[str, str], dict]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "target_career_level": career_level,
        },
    )
    assert reg.status_code == 201, reg.text
    payload = reg.json()
    headers = {"Authorization": f"Bearer {payload['access_token']}"}
    return headers, payload["user"]


def _login(client, email: str, password: str) -> tuple[dict[str, str], dict]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user"]


def test_auth_flow_and_user_profile_crud(client) -> None:
    headers, user = _register_and_login(client, email="flow_user@resuvo.demo")
    assert user["email"] == "flow_user@resuvo.demo"
    assert user["role"] == "CANDIDATE"

    # Duplicate registration fails with 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "flow_user@resuvo.demo",
            "password": "StrongPass123!",
            "full_name": "Dup User",
            "target_career_level": "JUNIOR",
        },
    )
    assert dup.status_code == 409

    # Wrong password returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "flow_user@resuvo.demo", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login works
    headers, _ = _login(client, "flow_user@resuvo.demo", "StrongPass123!")

    # GET /users/me
    me_get = client.get("/api/v1/users/me", headers=headers)
    assert me_get.status_code == 200
    assert me_get.json()["full_name"] == "Integration Candidate"

    # PATCH /users/me
    me_patch = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"full_name": "Updated Candidate", "target_career_level": "MIDDLE"},
    )
    assert me_patch.status_code == 200
    assert me_patch.json()["full_name"] == "Updated Candidate"
    assert me_patch.json()["target_career_level"] == "MIDDLE"

    # POST /auth/logout
    logout_resp = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_resp.status_code == 200
    assert "logged out" in logout_resp.json()["message"].lower()

    # DELETE /users/me
    me_del = client.delete("/api/v1/users/me", headers=headers)
    assert me_del.status_code == 200

    # Deleted account can no longer access /users/me or log in
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401
    login_after_del = client.post(
        "/api/v1/auth/login",
        json={"email": "flow_user@resuvo.demo", "password": "StrongPass123!"},
    )
    assert login_after_del.status_code == 401


def test_resume_upload_pdf_docx_versioning_and_delete(client) -> None:
    headers, _ = _register_and_login(client, email="resume_user@resuvo.demo")

    # Upload PDF v1
    pdf_bytes = make_sample_pdf_bytes(_SAMPLE_CV_TEXT)
    pdf_resp = client.post(
        "/api/v1/resumes",
        headers=headers,
        data={"title": "Backend PDF Resume"},
        files={"file": ("alex_cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert pdf_resp.status_code == 201, pdf_resp.text
    pdf_resume = pdf_resp.json()
    resume_id = pdf_resume["id"]
    assert pdf_resume["latest_version_number"] == 1
    assert len(pdf_resume["versions"]) == 1
    assert pdf_resume["versions"][0]["original_filename"] == "alex_cv.pdf"

    # Upload DOCX resume
    docx_bytes = make_sample_docx_bytes(
        paragraphs=[line for line in _SAMPLE_CV_TEXT.splitlines() if line.strip()],
        tables=[[["Skill", "Level"], ["Python", "Advanced"], ["FastAPI", "Intermediate"]]],
    )
    docx_resp = client.post(
        "/api/v1/resumes",
        headers=headers,
        data={"title": "Backend DOCX Resume"},
        files={
            "file": (
                "alex_cv.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx_resp.status_code == 201, docx_resp.text
    assert docx_resp.json()["latest_version_number"] == 1

    # Add v2 to the PDF resume (using DOCX or PDF)
    v2_bytes = make_sample_pdf_bytes(_SAMPLE_CV_V2_TEXT)
    v2_resp = client.post(
        f"/api/v1/resumes/{resume_id}/versions",
        headers=headers,
        files={"file": ("alex_cv_v2.pdf", v2_bytes, "application/pdf")},
    )
    assert v2_resp.status_code == 201, v2_resp.text
    v2_data = v2_resp.json()
    assert v2_data["version_number"] == 2

    # List versions
    versions_resp = client.get(f"/api/v1/resumes/{resume_id}/versions", headers=headers)
    assert versions_resp.status_code == 200
    versions = versions_resp.json()
    assert [v["version_number"] for v in versions] == [1, 2]

    # Get specific version
    single_v2 = client.get(
        f"/api/v1/resumes/{resume_id}/versions/{v2_data['id']}",
        headers=headers,
    )
    assert single_v2.status_code == 200
    assert single_v2.json()["id"] == v2_data["id"]

    # Delete resume
    del_resp = client.delete(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert del_resp.status_code == 204
    assert client.get(f"/api/v1/resumes/{resume_id}", headers=headers).status_code == 404


def test_quick_scan_deep_scan_and_history_filtering(client) -> None:
    headers, _ = _register_and_login(
        client, email="scan_user@resuvo.demo", career_level="JUNIOR"
    )

    pdf_bytes = make_sample_pdf_bytes(_SAMPLE_CV_TEXT)
    resume_resp = client.post(
        "/api/v1/resumes",
        headers=headers,
        data={"title": "Scan Resume"},
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )
    assert resume_resp.status_code == 201
    resume_id = resume_resp.json()["id"]

    # 1. Quick Scan
    quick_resp = client.post(
        "/api/v1/analysis/quick-scan",
        headers=headers,
        json={"resume_id": resume_id, "career_level": "JUNIOR"},
    )
    assert quick_resp.status_code == 201, quick_resp.text
    quick_data = quick_resp.json()
    assert quick_data["status"] == "COMPLETED"
    assert quick_data["scan_type"] == "QUICK_SCAN"
    assert quick_data["scoring_profile_version"] == 1
    assert 0.0 <= quick_data["overall_score"] <= 100.0
    assert len(quick_data["criterion_scores"]) == 7
    assert len(quick_data["matched_skills"]) > 0
    assert quick_data["missing_skills"] == []
    assert len(quick_data["recommendations"]) > 0

    # 2. Deep Scan via saved job_description_id
    job_resp = client.post(
        "/api/v1/job-descriptions",
        headers=headers,
        json={
            "title": "Backend Python Engineer",
            "company": "Resuvo Labs",
            "raw_text": _SAMPLE_JD_TEXT,
            "career_level": "JUNIOR",
        },
    )
    assert job_resp.status_code == 201, job_resp.text
    job_id = job_resp.json()["id"]

    deep_saved_resp = client.post(
        "/api/v1/analysis/deep-scan",
        headers=headers,
        json={"resume_id": resume_id, "job_description_id": job_id},
    )
    assert deep_saved_resp.status_code == 201, deep_saved_resp.text
    deep_saved = deep_saved_resp.json()
    assert deep_saved["status"] == "COMPLETED"
    assert deep_saved["scan_type"] == "DEEP_SCAN"
    assert deep_saved["job_description_id"] == job_id
    assert deep_saved["scoring_profile_version"] == 1
    assert len(deep_saved["criterion_scores"]) == 5
    assert "Python" in deep_saved["matched_skills"]
    assert any(skill in deep_saved["missing_skills"] for skill in ("Kubernetes", "Terraform"))
    assert len(deep_saved["recommendations"]) > 0

    # 3. Deep Scan via inline jd_text at SENIOR level
    deep_inline_resp = client.post(
        "/api/v1/analysis/deep-scan",
        headers=headers,
        json={
            "resume_id": resume_id,
            "jd_text": _SAMPLE_JD_TEXT,
            "jd_title": "Senior Platform Engineer",
            "jd_company": "Inline Corp",
            "career_level": "SENIOR",
        },
    )
    assert deep_inline_resp.status_code == 201, deep_inline_resp.text
    deep_inline = deep_inline_resp.json()
    assert deep_inline["status"] == "COMPLETED"
    assert deep_inline["career_level"] == "SENIOR"
    assert deep_inline["job_description_id"] is not None
    assert deep_inline["scoring_profile_version"] == 1
    assert len(deep_inline["criterion_scores"]) == 5
    assert len(deep_inline["matched_skills"]) > 0
    assert len(deep_inline["missing_skills"]) > 0
    assert len(deep_inline["recommendations"]) > 0

    # 4. History filtering
    all_hist = client.get("/api/v1/analysis", headers=headers)
    assert all_hist.status_code == 200
    assert len(all_hist.json()) == 3

    quick_hist = client.get("/api/v1/analysis?scan_type=QUICK_SCAN", headers=headers)
    assert quick_hist.status_code == 200
    assert len(quick_hist.json()) == 1
    assert quick_hist.json()[0]["scan_type"] == "QUICK_SCAN"

    deep_senior_hist = client.get(
        "/api/v1/analysis?scan_type=DEEP_SCAN&career_level=SENIOR",
        headers=headers,
    )
    assert deep_senior_hist.status_code == 200
    assert len(deep_senior_hist.json()) == 1
    assert deep_senior_hist.json()[0]["id"] == deep_inline["id"]


def test_admin_scoring_profiles_data_sources_and_health(client) -> None:
    admin_headers, _ = _login(client, "admin@resuvo.demo", "ResuvoAdmin123!")

    # List seeded profiles (5 levels x 2 scan types = 10)
    list_resp = client.get("/api/v1/admin/scoring-profiles", headers=admin_headers)
    assert list_resp.status_code == 200
    profiles = list_resp.json()
    assert len(profiles) == 10

    # Create new versioned profile for DEEP_SCAN + FRESHER
    create_resp = client.post(
        "/api/v1/admin/scoring-profiles",
        headers=admin_headers,
        json={
            "name": "Deep Scan - FRESHER Custom v2",
            "scan_type": "DEEP_SCAN",
            "career_level": "FRESHER",
            "description": "Custom weights emphasizing keywords.",
            "weights": [
                {"criterion_key": "keyword_match", "criterion_label": "Keyword & Skill Match", "weight": 0.40},
                {"criterion_key": "semantic_similarity", "criterion_label": "Semantic Alignment", "weight": 0.20},
                {"criterion_key": "experience_match", "criterion_label": "Experience Relevance", "weight": 0.15},
                {"criterion_key": "education_qualifications", "criterion_label": "Education", "weight": 0.15},
                {"criterion_key": "ats_readiness", "criterion_label": "ATS Readiness", "weight": 0.10},
            ],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created_profile = create_resp.json()
    assert created_profile["version"] == 2
    assert created_profile["is_active"] is True

    # Versioned update on QUICK_SCAN + MIDDLE (v1 -> v2)
    middle_quick_v1 = next(
        p
        for p in profiles
        if p["scan_type"] == "QUICK_SCAN" and p["career_level"] == "MIDDLE" and p["version"] == 1
    )
    updated_weights = []
    for item in middle_quick_v1["weights"]:
        w = 0.30 if item["criterion_key"] == "skills" else (
            0.05 if item["criterion_key"] == "readability" else (
                0.05 if item["criterion_key"] == "information_completeness" else (
                    0.15 if item["criterion_key"] == "ats_compatibility" else (
                        0.10 if item["criterion_key"] == "resume_structure" else (
                            0.20 if item["criterion_key"] == "experience" else 0.15
                        )
                    )
                )
            )
        )
        updated_weights.append(
            {
                "criterion_key": item["criterion_key"],
                "criterion_label": item["criterion_label"],
                "weight": w,
            }
        )

    patch_resp = client.patch(
        f"/api/v1/admin/scoring-profiles/{middle_quick_v1['id']}",
        headers=admin_headers,
        json={"name": "Quick Scan - MIDDLE v2", "weights": updated_weights},
    )
    assert patch_resp.status_code == 200, patch_resp.text
    v2_profile = patch_resp.json()
    assert v2_profile["version"] == 2
    assert v2_profile["is_active"] is True

    # Verify v1 was deactivated without losing its historical row
    after_list = client.get("/api/v1/admin/scoring-profiles", headers=admin_headers).json()
    old_v1 = next(p for p in after_list if p["id"] == middle_quick_v1["id"])
    assert old_v1["version"] == 1
    assert old_v1["is_active"] is False

    # Data sources list & toggle
    ds_list = client.get("/api/v1/admin/data-sources", headers=admin_headers)
    assert ds_list.status_code == 200
    sources = ds_list.json()
    esco = next(s for s in sources if s["name"] == "ESCO")
    assert esco["is_enabled"] is True

    ds_disable = client.patch(
        f"/api/v1/admin/data-sources/{esco['id']}",
        headers=admin_headers,
        json={"is_enabled": False, "status": "OFFLINE_ONLY"},
    )
    assert ds_disable.status_code == 200
    assert ds_disable.json()["is_enabled"] is False

    ds_enable = client.patch(
        f"/api/v1/admin/data-sources/{esco['id']}",
        headers=admin_headers,
        json={"is_enabled": True, "status": "ACTIVE"},
    )
    assert ds_enable.status_code == 200
    assert ds_enable.json()["is_enabled"] is True

    # System health
    health_resp = client.get("/api/v1/admin/system-health", headers=admin_headers)
    assert health_resp.status_code == 200
    health = health_resp.json()
    assert health["status"] == "ok"
    assert health["database"] == "connected"
    assert health["total_users"] >= 2
    assert health["active_scoring_profiles"] == 10


@pytest.mark.parametrize("failure_mode", ["timeout", "http_429"])
def test_ai_provider_failure_falls_back_to_rule_based(
    client,
    monkeypatch: pytest.MonkeyPatch,
    failure_mode: str,
) -> None:
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key-for-test")
    get_settings.cache_clear()

    orig_post = httpx.Client.post
    intercepted = {"count": 0}

    def _failing_post(self, url, *args, **kwargs):
        if "generativelanguage.googleapis.com" in str(url):
            intercepted["count"] += 1
            if failure_mode == "timeout":
                raise httpx.ReadTimeout("Simulated Gemini timeout")
            return httpx.Response(
                status_code=429,
                json={"error": {"message": "Rate limit exceeded"}},
                request=httpx.Request("POST", url),
            )
        return orig_post(self, url, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", _failing_post)

    headers, _ = _register_and_login(
        client, email=f"ai_fallback_{failure_mode}@resuvo.demo"
    )
    resume_resp = client.post(
        "/api/v1/resumes",
        headers=headers,
        data={"title": "AI Fallback CV"},
        files={"file": ("cv.pdf", make_sample_pdf_bytes(_SAMPLE_CV_TEXT), "application/pdf")},
    )
    assert resume_resp.status_code == 201
    resume_id = resume_resp.json()["id"]

    scan_resp = client.post(
        "/api/v1/analysis/quick-scan",
        headers=headers,
        json={"resume_id": resume_id, "career_level": "JUNIOR"},
    )
    assert scan_resp.status_code == 201, scan_resp.text
    data = scan_resp.json()
    assert intercepted["count"] == 1
    assert data["status"] == "COMPLETED"
    assert data["ai_provider_used"] == "rule_based_fallback"
    assert len(data["recommendations"]) > 0


def test_open_data_provider_failure_falls_back_to_offline(
    client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPEN_DATA_PROVIDER", "esco")
    get_settings.cache_clear()

    orig_get = httpx.Client.get
    intercepted = {"count": 0}

    def _failing_get(self, url, *args, **kwargs):
        if "ec.europa.eu" in str(url):
            intercepted["count"] += 1
            raise httpx.ConnectTimeout("Simulated ESCO API outage")
        return orig_get(self, url, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "get", _failing_get)

    headers, _ = _register_and_login(client, email="esco_fallback@resuvo.demo")
    resume_resp = client.post(
        "/api/v1/resumes",
        headers=headers,
        data={"title": "ESCO Fallback CV"},
        files={"file": ("cv.pdf", make_sample_pdf_bytes(_SAMPLE_CV_TEXT), "application/pdf")},
    )
    assert resume_resp.status_code == 201
    resume_id = resume_resp.json()["id"]

    scan_resp = client.post(
        "/api/v1/analysis/quick-scan",
        headers=headers,
        json={"resume_id": resume_id, "career_level": "JUNIOR"},
    )
    assert scan_resp.status_code == 201, scan_resp.text
    data = scan_resp.json()
    assert intercepted["count"] >= 1
    assert data["status"] == "COMPLETED"
    assert data["open_data_source"] == "esco_offline_fallback"
    assert len(data["matched_skills"]) > 0
