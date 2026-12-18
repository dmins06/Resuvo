from tests.conftest import make_sample_pdf_bytes

_E2E_CV_TEXT = """Jordan Lee
jordan.lee@example.com | +1-415-555-0142 | https://github.com/jordanlee

Summary
Junior backend engineer with hands-on experience in Python, FastAPI, SQL, and Docker.

Education
B.Sc. in Computer Science, Pacific State University (2019 - 2023)

Experience
Junior Software Engineer, NovaTech (Jul 2023 - Present)
- Built RESTful services with Python and FastAPI serving 15,000+ daily users.
- Tuned PostgreSQL queries and indexes to reduce endpoint latency by 32%.
- Automated pytest suites and Docker builds in CI/CD pipelines.

Skills
Python, FastAPI, SQL, PostgreSQL, Docker, Git, Automated Testing, CI/CD

Projects
Order Ledger API
- Implemented idempotent checkout APIs handling 500 requests per minute.
"""

_E2E_JD_TEXT = """Junior Backend Python Developer

Responsibilities:
- Build and maintain scalable REST APIs in Python and FastAPI.
- Collaborate on PostgreSQL schema design and automated testing.

Required:
- Bachelor's degree in Computer Science.
- 1+ years of experience with Python, FastAPI, SQL, PostgreSQL, and Docker.
- Experience deploying workloads with Kubernetes and Terraform.

Preferred:
- Redis caching and Git workflows.
"""


def test_full_12_step_e2e_workflow(client) -> None:
    # Step 1: Register candidate (e2e_candidate@resuvo.demo) and login
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "e2e_candidate@resuvo.demo",
            "password": "E2ePassword123!",
            "full_name": "E2E Candidate",
            "target_career_level": "JUNIOR",
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "e2e_candidate@resuvo.demo", "password": "E2ePassword123!"},
    )
    assert login_resp.status_code == 200, login_resp.text
    cand_headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # Step 2: Upload synthetic CV (PDF)
    cv_bytes = make_sample_pdf_bytes(_E2E_CV_TEXT)
    upload_resp = client.post(
        "/api/v1/resumes",
        headers=cand_headers,
        data={"title": "E2E Junior Python CV"},
        files={"file": ("jordan_lee_cv.pdf", cv_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 201, upload_resp.text
    resume_id = upload_resp.json()["id"]

    # Step 3: Select career level (JUNIOR)
    profile_resp = client.patch(
        "/api/v1/users/me",
        headers=cand_headers,
        json={"target_career_level": "JUNIOR"},
    )
    assert profile_resp.status_code == 200
    assert profile_resp.json()["target_career_level"] == "JUNIOR"

    # Step 4: Run Quick Scan
    quick_v1_resp = client.post(
        "/api/v1/analysis/quick-scan",
        headers=cand_headers,
        json={"resume_id": resume_id, "career_level": "JUNIOR"},
    )
    assert quick_v1_resp.status_code == 201, quick_v1_resp.text
    quick_v1 = quick_v1_resp.json()
    original_quick_id = quick_v1["id"]

    # Step 5: Review Quick Scan score (0..100), criterion breakdown, and recommendations
    assert quick_v1["status"] == "COMPLETED"
    assert quick_v1["scoring_profile_version"] == 1
    assert 0.0 <= quick_v1["overall_score"] <= 100.0
    assert len(quick_v1["criterion_scores"]) == 7
    assert len(quick_v1["recommendations"]) > 0
    original_overall_score = quick_v1["overall_score"]
    original_weights = {
        item["key"]: item["weight"] for item in quick_v1["criterion_scores"]
    }

    # Step 6: Create / enter Job Description
    job_resp = client.post(
        "/api/v1/job-descriptions",
        headers=cand_headers,
        json={
            "title": "Junior Backend Python Developer",
            "company": "Acme Cloud",
            "raw_text": _E2E_JD_TEXT,
            "career_level": "JUNIOR",
        },
    )
    assert job_resp.status_code == 201, job_resp.text
    job_id = job_resp.json()["id"]

    # Step 7: Run Deep Scan
    deep_resp = client.post(
        "/api/v1/analysis/deep-scan",
        headers=cand_headers,
        json={
            "resume_id": resume_id,
            "job_description_id": job_id,
            "career_level": "JUNIOR",
        },
    )
    assert deep_resp.status_code == 201, deep_resp.text
    deep_data = deep_resp.json()

    # Step 8: Review matched/missing skills, keyword match, semantic similarity, recommendations
    assert deep_data["status"] == "COMPLETED"
    assert len(deep_data["criterion_scores"]) == 5
    assert "Python" in deep_data["matched_skills"]
    assert any(skill in deep_data["missing_skills"] for skill in ("Kubernetes", "Terraform"))
    assert deep_data["keyword_match_score"] is not None
    assert 0.0 <= deep_data["keyword_match_score"] <= 100.0
    assert deep_data["semantic_similarity_score"] is not None
    assert 0.0 <= deep_data["semantic_similarity_score"] <= 100.0
    assert len(deep_data["recommendations"]) > 0

    # Step 9: View analysis history and verify both Quick Scan and Deep Scan appear
    history_resp = client.get("/api/v1/analysis", headers=cand_headers)
    assert history_resp.status_code == 200
    history_ids = {item["id"] for item in history_resp.json()}
    assert original_quick_id in history_ids
    assert deep_data["id"] in history_ids

    # Step 10: Login as admin and update active QUICK_SCAN + JUNIOR scoring profile -> version=2
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@resuvo.demo", "password": "ResuvoAdmin123!"},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    profiles_resp = client.get("/api/v1/admin/scoring-profiles", headers=admin_headers)
    assert profiles_resp.status_code == 200
    junior_quick_v1 = next(
        p
        for p in profiles_resp.json()
        if p["scan_type"] == "QUICK_SCAN"
        and p["career_level"] == "JUNIOR"
        and p["is_active"] is True
    )
    assert junior_quick_v1["version"] == 1

    new_weights_map = {
        "ats_compatibility": 0.05,
        "resume_structure": 0.05,
        "information_completeness": 0.05,
        "readability": 0.05,
        "skills": 0.35,
        "experience": 0.25,
        "content_quality": 0.20,
    }
    patch_payload = {
        "name": "Quick Scan - JUNIOR (Calibrated v2)",
        "description": "Updated v2 calibration emphasizing skills and experience.",
        "weights": [
            {
                "criterion_key": w["criterion_key"],
                "criterion_label": w["criterion_label"],
                "weight": new_weights_map[w["criterion_key"]],
            }
            for w in junior_quick_v1["weights"]
        ],
    }
    patch_resp = client.patch(
        f"/api/v1/admin/scoring-profiles/{junior_quick_v1['id']}",
        headers=admin_headers,
        json=patch_payload,
    )
    assert patch_resp.status_code == 200, patch_resp.text
    junior_quick_v2 = patch_resp.json()
    assert junior_quick_v2["version"] == 2
    assert junior_quick_v2["is_active"] is True

    # Step 11: Run a new Quick Scan as candidate and verify scoring_profile_version == 2 & updated weights
    quick_v2_resp = client.post(
        "/api/v1/analysis/quick-scan",
        headers=cand_headers,
        json={"resume_id": resume_id, "career_level": "JUNIOR"},
    )
    assert quick_v2_resp.status_code == 201, quick_v2_resp.text
    quick_v2 = quick_v2_resp.json()
    assert quick_v2["scoring_profile_id"] == junior_quick_v2["id"]
    assert quick_v2["scoring_profile_version"] == 2
    v2_applied_weights = {
        item["key"]: item["weight"] for item in quick_v2["criterion_scores"]
    }
    assert v2_applied_weights == new_weights_map

    # Step 12: Fetch original Quick Scan and verify it STILL references version=1, original score & weights
    original_fetched_resp = client.get(
        f"/api/v1/analysis/{original_quick_id}",
        headers=cand_headers,
    )
    assert original_fetched_resp.status_code == 200, original_fetched_resp.text
    original_fetched = original_fetched_resp.json()
    assert original_fetched["scoring_profile_id"] == junior_quick_v1["id"]
    assert original_fetched["scoring_profile_version"] == 1
    assert original_fetched["overall_score"] == original_overall_score
    fetched_weights = {
        item["key"]: item["weight"] for item in original_fetched["criterion_scores"]
    }
    assert fetched_weights == original_weights
    assert fetched_weights != v2_applied_weights
