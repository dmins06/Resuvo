
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.enums import CareerLevel, ScanType, UserRole
from app.core.security import hash_password
from app.infrastructure.database.models import (
    DataSource,
    ScoringProfile,
    ScoringWeight,
    User,
)

# (criterion_key, criterion_label, description)
_QUICK_SCAN_CRITERIA: dict[str, tuple[str, str]] = {
    "ats_compatibility": (
        "ATS Compatibility",
        "Machine-readable layout, standard headings, and absence of parser blockers.",
    ),
    "resume_structure": (
        "Resume Structure",
        "Logical section ordering and clear hierarchy.",
    ),
    "information_completeness": (
        "Information Completeness",
        "Presence of contact details, education, skills, and core resume sections.",
    ),
    "readability": (
        "Readability & Formatting",
        "Concise bullet points and scannable layout.",
    ),
    "skills": (
        "Skills Presentation",
        "Relevant technical, domain, and foundational skills coverage.",
    ),
    "experience": (
        "Experience & Projects",
        "Practical work experience, internships, or project delivery.",
    ),
    "content_quality": (
        "Content Quality & Impact",
        "Strong action verbs and quantified outcomes.",
    ),
}

_DEEP_SCAN_CRITERIA: dict[str, tuple[str, str]] = {
    "keyword_match": (
        "Keyword & Skill Match",
        "Overlap with required JD skills and ESCO-normalized terms.",
    ),
    "semantic_similarity": (
        "Semantic Alignment",
        "Contextual alignment between CV content and job description.",
    ),
    "experience_match": (
        "Experience Relevance",
        "Alignment of role experience, ownership, and seniority with the JD.",
    ),
    "education_qualifications": (
        "Education & Qualifications",
        "Academic degree alignment, coursework, and certifications.",
    ),
    "ats_readiness": (
        "ATS Readiness",
        "Structural parseability and ATS compliance.",
    ),
}

_QUICK_SCAN_WEIGHTS: dict[CareerLevel, dict[str, float]] = {
    CareerLevel.INTERN: {
        "ats_compatibility": 0.15,
        "resume_structure": 0.18,
        "information_completeness": 0.20,
        "readability": 0.10,
        "skills": 0.22,
        "experience": 0.05,
        "content_quality": 0.10,
    },
    CareerLevel.FRESHER: {
        "ats_compatibility": 0.14,
        "resume_structure": 0.16,
        "information_completeness": 0.18,
        "readability": 0.08,
        "skills": 0.22,
        "experience": 0.12,
        "content_quality": 0.10,
    },
    CareerLevel.JUNIOR: {
        "ats_compatibility": 0.14,
        "resume_structure": 0.13,
        "information_completeness": 0.10,
        "readability": 0.10,
        "skills": 0.20,
        "experience": 0.18,
        "content_quality": 0.15,
    },
    CareerLevel.MIDDLE: {
        "ats_compatibility": 0.12,
        "resume_structure": 0.10,
        "information_completeness": 0.07,
        "readability": 0.08,
        "skills": 0.18,
        "experience": 0.25,
        "content_quality": 0.20,
    },
    CareerLevel.SENIOR: {
        "ats_compatibility": 0.10,
        "resume_structure": 0.09,
        "information_completeness": 0.05,
        "readability": 0.08,
        "skills": 0.16,
        "experience": 0.28,
        "content_quality": 0.24,
    },
}

_DEEP_SCAN_WEIGHTS: dict[CareerLevel, dict[str, float]] = {
    CareerLevel.INTERN: {
        "keyword_match": 0.30,
        "semantic_similarity": 0.22,
        "experience_match": 0.10,
        "education_qualifications": 0.22,
        "ats_readiness": 0.16,
    },
    CareerLevel.FRESHER: {
        "keyword_match": 0.30,
        "semantic_similarity": 0.23,
        "experience_match": 0.15,
        "education_qualifications": 0.18,
        "ats_readiness": 0.14,
    },
    CareerLevel.JUNIOR: {
        "keyword_match": 0.28,
        "semantic_similarity": 0.24,
        "experience_match": 0.22,
        "education_qualifications": 0.12,
        "ats_readiness": 0.14,
    },
    CareerLevel.MIDDLE: {
        "keyword_match": 0.26,
        "semantic_similarity": 0.24,
        "experience_match": 0.30,
        "education_qualifications": 0.08,
        "ats_readiness": 0.12,
    },
    CareerLevel.SENIOR: {
        "keyword_match": 0.24,
        "semantic_similarity": 0.25,
        "experience_match": 0.34,
        "education_qualifications": 0.05,
        "ats_readiness": 0.12,
    },
}


def _seed_scoring_profiles(db: Session) -> None:
    profile_specs: list[tuple[ScanType, CareerLevel, dict[str, float], dict[str, tuple[str, str]]]] = []
    for level in CareerLevel:
        profile_specs.append(
            (ScanType.QUICK_SCAN, level, _QUICK_SCAN_WEIGHTS[level], _QUICK_SCAN_CRITERIA)
        )
        profile_specs.append(
            (ScanType.DEEP_SCAN, level, _DEEP_SCAN_WEIGHTS[level], _DEEP_SCAN_CRITERIA)
        )

    for scan_type, career_level, weight_map, criteria_meta in profile_specs:
        existing = (
            db.query(ScoringProfile)
            .filter(
                ScoringProfile.scan_type == scan_type.value,
                ScoringProfile.career_level == career_level.value,
                ScoringProfile.version == 1,
            )
            .first()
        )
        if existing is not None:
            continue

        scan_label = "Quick Scan" if scan_type == ScanType.QUICK_SCAN else "Deep Scan"
        profile = ScoringProfile(
            name=f"{scan_label} - {career_level.value} (Provisional)",
            scan_type=scan_type.value,
            career_level=career_level.value,
            version=1,
            is_active=True,
            is_provisional=True,
            description=(
                f"Provisional {scan_label} scoring profile tailored for "
                f"{career_level.value} candidates."
            ),
        )
        for criterion_key, weight in weight_map.items():
            label, desc = criteria_meta[criterion_key]
            profile.weights.append(
                ScoringWeight(
                    criterion_key=criterion_key,
                    criterion_label=label,
                    weight=weight,
                    description=desc,
                )
            )
        db.add(profile)


def _seed_data_sources(db: Session) -> None:
    existing_esco = db.query(DataSource).filter(DataSource.name == "ESCO").first()
    if existing_esco is not None:
        return

    db.add(
        DataSource(
            name="ESCO",
            provider_type="open_data",
            base_url="https://ec.europa.eu/esco/api",
            is_enabled=True,
            status="ACTIVE",
            dataset_version="ESCO v1.1.x",
            attribution_text=(
                "European Skills, Competences, Qualifications and Occupations "
                "(ESCO) — European Commission"
            ),
            config_json={"language": "en", "cache_enabled": True},
        )
    )


def _seed_demo_users(db: Session) -> None:
    settings = get_settings()
    if settings.APP_ENV.strip().lower() == "production" or not settings.SEED_DEMO_DATA:
        return

    demo_users = [
        {
            "email": "candidate@resuvo.demo",
            "password": "ResuvoDemo123!",
            "role": UserRole.CANDIDATE.value,
            "full_name": "Demo Candidate",
            "target_career_level": CareerLevel.JUNIOR.value,
        },
        {
            "email": "admin@resuvo.demo",
            "password": "ResuvoAdmin123!",
            "role": UserRole.ADMIN.value,
            "full_name": "Resuvo Administrator",
            "target_career_level": CareerLevel.SENIOR.value,
        },
    ]

    for spec in demo_users:
        existing = db.query(User).filter(User.email == spec["email"]).first()
        if existing is not None:
            continue

        db.add(
            User(
                email=spec["email"],
                password_hash=hash_password(spec["password"]),
                full_name=spec["full_name"],
                role=spec["role"],
                target_career_level=spec["target_career_level"],
                is_active=True,
            )
        )


def seed_defaults(db: Session) -> None:
    """Idempotently populate default scoring profiles, ESCO data source, and demo users."""
    _seed_scoring_profiles(db)
    _seed_data_sources(db)
    _seed_demo_users(db)
    db.commit()
