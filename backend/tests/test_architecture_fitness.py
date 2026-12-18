import ast
import inspect
from pathlib import Path
from typing import Any

import pytest
from app.config.settings import get_settings
from app.core.enums import CareerLevel, RecommendationPriority, ScanType, UserRole
from app.core.security import hash_password
from app.infrastructure.ai.interface import AIProvider, RecommendationItem
from app.infrastructure.database.models import DataSource, ScoringProfile, User
from app.infrastructure.database.seed import seed_defaults
from app.infrastructure.database.session import init_db
from app.infrastructure.storage.file_storage import FileStorageProvider
from app.modules.admin.schemas import ScoringProfileUpdateRequest, ScoringWeightInput
from app.modules.admin.service import AdminService
from app.modules.open_data.interface import (
    NormalizedSkill,
    OccupationMatch,
    OpenDataProvider,
)
from app.modules.open_data.services import SkillNormalizationService
from app.modules.parsing.parser import JobDescriptionParser, ResumeParserService
from app.modules.recommendations.service import RecommendationService
from app.modules.resumes.service import ResumeService
from app.modules.scoring.engine import (
    DEFAULT_DEEP_SCAN_WEIGHTS,
    DEFAULT_QUICK_SCAN_WEIGHTS,
    WEIGHT_SUM_TOLERANCE,
    AdaptiveScoringEngine,
)
from app.modules.scoring.semantic import SemanticMatcher
from sqlalchemy import create_engine
from sqlalchemy.orm import selectinload, sessionmaker

from tests.conftest import make_sample_docx_bytes

BACKEND_APP_DIR = Path(__file__).resolve().parent.parent / "app"


def _module_dotted_name(py_file: Path) -> str:
    """Convert a file path under backend/app into its `app.*` dotted module name."""
    rel = py_file.relative_to(BACKEND_APP_DIR.parent).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _resolve_relative_import(current_module: str, is_pkg_init: bool, level: int, target: str | None) -> str:
    """Resolve a relative Python import (`from ..x import y`) to an absolute dotted module name."""
    parts = current_module.split(".")
    package_parts = parts if is_pkg_init else parts[:-1]
    up = level - 1
    if up > len(package_parts):
        return target or ""
    base_parts = package_parts[: len(package_parts) - up]
    if target:
        base_parts.extend(target.split("."))
    return ".".join(base_parts)


def _extract_app_imports(py_file: Path) -> set[str]:
    """Parse a Python source file with AST and return all referenced `app.*` module names."""
    source = py_file.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(py_file))
    current_mod = _module_dotted_name(py_file)
    is_pkg_init = py_file.name == "__init__.py"
    imports: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "app" or alias.name.startswith("app."):
                    imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                resolved = _resolve_relative_import(current_mod, is_pkg_init, node.level, node.module)
                if resolved == "app" or resolved.startswith("app."):
                    imports.add(resolved)
                    for alias in node.names:
                        if alias.name != "*":
                            imports.add(f"{resolved}.{alias.name}")
            elif node.module and (node.module == "app" or node.module.startswith("app.")):
                imports.add(node.module)
                for alias in node.names:
                    if alias.name != "*":
                        imports.add(f"{node.module}.{alias.name}")

    return imports


def _collect_package_imports(package_prefix: str) -> dict[Path, set[str]]:
    """Collect `app.*` imports for every Python file matching `package_prefix`."""
    rel_dir = Path(*package_prefix.split(".")[1:])
    target_dir = BACKEND_APP_DIR / rel_dir
    assert target_dir.is_dir(), f"Expected package directory not found: {target_dir}"

    results: dict[Path, set[str]] = {}
    for py_file in sorted(target_dir.rglob("*.py")):
        results[py_file] = _extract_app_imports(py_file)
    return results


def _find_cycle(graph: dict[str, set[str]]) -> list[str] | None:
    """Detect any directed cycle via 3-color DFS and return the cycle path if found."""
    white, gray, black = 0, 1, 2
    color: dict[str, int] = {node: white for node in graph}
    stack: list[str] = []

    def dfs(node: str) -> list[str] | None:
        color[node] = gray
        stack.append(node)
        for neighbor in sorted(graph.get(node, ())):
            if color.get(neighbor, white) == gray:
                idx = stack.index(neighbor)
                return [*stack[idx:], neighbor]
            if color.get(neighbor, white) == white:
                cycle = dfs(neighbor)
                if cycle is not None:
                    return cycle
        stack.pop()
        color[node] = black
        return None

    for node in sorted(graph):
        if color[node] == white:
            cycle = dfs(node)
            if cycle is not None:
                return cycle
    return None


def test_no_circular_module_dependencies() -> None:
    """Verify the `app.modules.*` dependency graph is a strict DAG with zero cycles."""
    modules_dir = BACKEND_APP_DIR / "modules"
    assert modules_dir.is_dir()

    module_names = sorted(
        p.name for p in modules_dir.iterdir() if p.is_dir() and not p.name.startswith("__")
    )
    assert module_names, "No modules discovered under backend/app/modules."

    graph: dict[str, set[str]] = {name: set() for name in module_names}
    for mod_name in module_names:
        for py_file in (modules_dir / mod_name).rglob("*.py"):
            for imp in _extract_app_imports(py_file):
                parts = imp.split(".")
                if len(parts) >= 3 and parts[0] == "app" and parts[1] == "modules":
                    target_mod = parts[2]
                    if target_mod in graph and target_mod != mod_name:
                        graph[mod_name].add(target_mod)

    cycle = _find_cycle(graph)
    assert cycle is None, f"Circular dependency detected across app.modules.*: {' -> '.join(cycle)}"


def test_layered_architecture_boundaries() -> None:
    """Enforce clean 7-layer dependency rules across core, config, modules, and infrastructure."""
    forbidden_for_core_config = ("app.api", "app.modules", "app.infrastructure", "app.main")
    for prefix in ("app.core", "app.config"):
        for py_file, imports in _collect_package_imports(prefix).items():
            violations = [
                imp
                for imp in sorted(imports)
                if any(imp == bad or imp.startswith(f"{bad}.") for bad in forbidden_for_core_config)
            ]
            assert not violations, (
                f"Layer violation in {py_file.relative_to(BACKEND_APP_DIR.parent)}: "
                f"{prefix} must not import {violations}"
            )

    domain_modules = (
        "app.modules.parsing",
        "app.modules.scoring",
        "app.modules.open_data",
        "app.modules.recommendations",
    )
    for mod_prefix in domain_modules:
        for py_file, imports in _collect_package_imports(mod_prefix).items():
            violations = [
                imp
                for imp in sorted(imports)
                if imp == "app.api" or imp.startswith("app.api.") or imp == "app.main"
            ]
            assert not violations, (
                f"Layer violation in {py_file.relative_to(BACKEND_APP_DIR.parent)}: "
                f"{mod_prefix} must not import API/entrypoint modules {violations}"
            )

    for py_file, imports in _collect_package_imports("app.infrastructure").items():
        violations = [
            imp
            for imp in sorted(imports)
            if imp == "app.api" or imp.startswith("app.api.") or imp == "app.main"
        ]
        assert not violations, (
            f"Layer violation in {py_file.relative_to(BACKEND_APP_DIR.parent)}: "
            f"app.infrastructure must not import API/entrypoint modules {violations}"
        )


def test_seeded_scoring_profiles_invariants(db_session) -> None:
    """Verify all 10 seeded scoring profiles sum to 1.0, use valid positive weights, and match criteria keys."""
    profiles = (
        db_session.query(ScoringProfile)
        .options(selectinload(ScoringProfile.weights))
        .all()
    )
    assert len(profiles) == len(CareerLevel) * len(ScanType)

    expected_pairs = {(scan.value, level.value) for scan in ScanType for level in CareerLevel}
    actual_pairs = {(p.scan_type, p.career_level) for p in profiles}
    assert actual_pairs == expected_pairs

    quick_keys = set(DEFAULT_QUICK_SCAN_WEIGHTS.keys())
    deep_keys = set(DEFAULT_DEEP_SCAN_WEIGHTS.keys())

    for profile in profiles:
        assert profile.is_active is True
        assert profile.version == 1

        weight_map = {w.criterion_key: float(w.weight) for w in profile.weights}
        expected_keys = quick_keys if profile.scan_type == ScanType.QUICK_SCAN.value else deep_keys
        assert set(weight_map.keys()) == expected_keys, (
            f"Profile ({profile.scan_type}, {profile.career_level}) key mismatch: {set(weight_map.keys())}"
        )
        assert all(0.0 < w <= 1.0 for w in weight_map.values()), (
            f"Profile ({profile.scan_type}, {profile.career_level}) has non-positive or >1 weight: {weight_map}"
        )
        total = sum(weight_map.values())
        assert abs(total - 1.0) <= WEIGHT_SUM_TOLERANCE, (
            f"Profile ({profile.scan_type}, {profile.career_level}) weights sum to {total}, expected 1.0"
        )


def test_updating_one_career_level_profile_does_not_mutate_others(db_session) -> None:
    """Verify profile versioning isolates edits to the target (scan_type, career_level) only."""
    admin = User(
        email="fitness_admin@resuvo.test",
        password_hash=hash_password("FitnessAdmin123!"),
        full_name="Fitness Admin",
        role=UserRole.ADMIN.value,
        target_career_level=CareerLevel.SENIOR.value,
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)

    target_profile = (
        db_session.query(ScoringProfile)
        .options(selectinload(ScoringProfile.weights))
        .filter(
            ScoringProfile.scan_type == ScanType.QUICK_SCAN.value,
            ScoringProfile.career_level == CareerLevel.JUNIOR.value,
            ScoringProfile.is_active.is_(True),
        )
        .first()
    )
    assert target_profile is not None

    snapshot_others_before: dict[tuple[str, str], tuple[str, int, dict[str, float]]] = {}
    for p in (
        db_session.query(ScoringProfile)
        .options(selectinload(ScoringProfile.weights))
        .filter(ScoringProfile.is_active.is_(True))
        .all()
    ):
        if p.id != target_profile.id:
            snapshot_others_before[(p.scan_type, p.career_level)] = (
                p.id,
                p.version,
                {w.criterion_key: float(w.weight) for w in p.weights},
            )

    new_weights = [
        ScoringWeightInput(
            criterion_key="ats_compatibility",
            criterion_label="ATS Compatibility",
            weight=0.20,
        ),
        ScoringWeightInput(
            criterion_key="resume_structure",
            criterion_label="Resume Structure",
            weight=0.10,
        ),
        ScoringWeightInput(
            criterion_key="information_completeness",
            criterion_label="Information Completeness",
            weight=0.10,
        ),
        ScoringWeightInput(
            criterion_key="readability",
            criterion_label="Readability & Formatting",
            weight=0.10,
        ),
        ScoringWeightInput(
            criterion_key="skills",
            criterion_label="Skills Presentation",
            weight=0.20,
        ),
        ScoringWeightInput(
            criterion_key="experience",
            criterion_label="Experience & Projects",
            weight=0.15,
        ),
        ScoringWeightInput(
            criterion_key="content_quality",
            criterion_label="Content Quality & Impact",
            weight=0.15,
        ),
    ]
    updated = AdminService.update_scoring_profile(
        db=db_session,
        admin_user=admin,
        profile_id=target_profile.id,
        payload=ScoringProfileUpdateRequest(
            name="Quick Scan - JUNIOR (Calibrated)",
            is_provisional=False,
            weights=new_weights,
        ),
    )
    assert updated.version == 2
    assert updated.is_active is True

    old_reloaded = db_session.query(ScoringProfile).filter(ScoringProfile.id == target_profile.id).first()
    assert old_reloaded is not None
    assert old_reloaded.is_active is False

    active_after = (
        db_session.query(ScoringProfile)
        .options(selectinload(ScoringProfile.weights))
        .filter(ScoringProfile.is_active.is_(True))
        .all()
    )
    assert len(active_after) == 10

    for p in active_after:
        if (p.scan_type, p.career_level) == (ScanType.QUICK_SCAN.value, CareerLevel.JUNIOR.value):
            continue
        prev_id, prev_ver, prev_weights = snapshot_others_before[(p.scan_type, p.career_level)]
        assert p.id == prev_id
        assert p.version == prev_ver == 1
        assert {w.criterion_key: float(w.weight) for w in p.weights} == prev_weights


class _StubAIProvider(AIProvider):
    def generate_recommendations(self, context: dict[str, Any]) -> tuple[list[RecommendationItem], str]:
        return (
            [
                RecommendationItem(
                    issue="Custom stub issue",
                    criterion="skills",
                    evidence="stub_evidence",
                    explanation="Custom stub explanation",
                    suggested_improvement="Custom stub improvement",
                    priority=RecommendationPriority.LOW,
                )
            ],
            "custom_stub_ai",
        )


class _StubOpenDataProvider(OpenDataProvider):
    @property
    def provider_name(self) -> str:
        return "custom_stub_open_data"

    @property
    def dataset_version(self) -> str:
        return "stub-v1"

    def search_skill(self, query: str) -> list[NormalizedSkill]:
        return [
            NormalizedSkill(
                raw_name=query,
                uri=f"urn:resuvo:skill:{query.lower().replace(' ', '-')}",
                preferred_label=query.title(),
                skill_type="knowledge",
                aliases=[query.lower()],
                source=self.provider_name,
                confidence=1.0,
            )
        ]

    def get_skill_details(self, uri: str) -> NormalizedSkill | None:
        return None

    def search_occupation(self, query: str) -> list[OccupationMatch]:
        return []


class _StubSemanticMatcher(SemanticMatcher):
    def compute_similarity(self, text_a: str, text_b: str) -> float:
        return 77.5


class _InMemoryFileStorage(FileStorageProvider):
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def save_file(
        self,
        storage_path: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        self.files[storage_path] = content
        return storage_path

    def read_file(self, storage_path: str) -> bytes:
        if storage_path not in self.files:
            raise FileNotFoundError(storage_path)
        return self.files[storage_path]

    def delete_file(self, storage_path: str) -> bool:
        return self.files.pop(storage_path, None) is not None

    def delete_prefix(self, prefix: str) -> int:
        keys = [k for k in self.files if k.startswith(prefix)]
        for k in keys:
            del self.files[k]
        return len(keys)


def test_provider_interfaces_are_abstract_and_substitutable(db_session) -> None:
    """Verify core extension interfaces are ABCs and custom implementations substitute cleanly."""
    for iface in (AIProvider, OpenDataProvider, SemanticMatcher, FileStorageProvider):
        assert inspect.isabstract(iface), f"{iface.__name__} must be an abstract base class."
        with pytest.raises(TypeError):
            iface()  # type: ignore[abstract]

    parsed_cv = ResumeParserService().parse_text(
        "Alex@example.com\nSummary\nEngineer\nExperience\nDev 2022-2024\nSkills\nPython, SQL\nEducation\nB.Sc. CS"
    )
    parsed_jd = JobDescriptionParser().parse("Required:\n- Python, SQL\n", title="Backend Dev")

    # 1. SemanticMatcher substitution
    engine = AdaptiveScoringEngine(semantic_matcher=_StubSemanticMatcher())
    score_out = engine.score_deep_scan(parsed_resume=parsed_cv, parsed_jd=parsed_jd)
    assert score_out.semantic_similarity_score == 77.5

    # 2. AIProvider substitution
    rec_service = RecommendationService(ai_provider=_StubAIProvider())
    recs, ai_source = rec_service.generate(
        scoring_output=score_out,
        parsed_resume=parsed_cv,
        parsed_jd=parsed_jd,
        career_level=CareerLevel.JUNIOR,
        scan_type=ScanType.DEEP_SCAN,
    )
    assert ai_source == "custom_stub_ai"
    assert len(recs) == 1
    assert recs[0].issue == "Custom stub issue"

    # 3. OpenDataProvider substitution
    norm_service = SkillNormalizationService(provider=_StubOpenDataProvider())
    normalized, provenance = norm_service.normalize_skills(["python"])
    assert len(normalized) == 1
    assert normalized[0].uri == "urn:resuvo:skill:python"
    assert provenance["provider"] == "custom_stub_open_data"

    # 4. FileStorageProvider substitution
    user = User(
        email="stub_storage@resuvo.test",
        password_hash=hash_password("StubPass123!"),
        full_name="Stub User",
        role=UserRole.CANDIDATE.value,
        target_career_level=CareerLevel.JUNIOR.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    mem_storage = _InMemoryFileStorage()
    docx_bytes = make_sample_docx_bytes(
        ["Stub Candidate", "stub@example.com", "Skills", "Python, FastAPI", "Education", "B.Sc. CS"]
    )
    resume = ResumeService.upload_resume(
        db=db_session,
        user=user,
        file_bytes=docx_bytes,
        filename="stub_cv.docx",
        storage=mem_storage,
    )
    assert len(mem_storage.files) == 1
    ResumeService.delete_resume(db=db_session, user=user, resume_id=resume.id, storage=mem_storage)
    assert len(mem_storage.files) == 0


@pytest.mark.parametrize(
    ("app_env", "seed_demo_data"),
    [
        ("production", "true"),
        ("development", "false"),
    ],
)
def test_production_and_disabled_demo_seed_skips_demo_users(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    app_env: str,
    seed_demo_data: str,
) -> None:
    """Verify seed_defaults() never creates demo accounts in production or when SEED_DEMO_DATA=False."""
    db_path = tmp_path / f"prod_seed_{app_env}_{seed_demo_data}.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    monkeypatch.setenv("APP_ENV", app_env)
    monkeypatch.setenv("SEED_DEMO_DATA", seed_demo_data)
    get_settings.cache_clear()

    try:
        init_db(engine)
        with session_factory() as db:
            seed_defaults(db)
            demo_emails = {"candidate@resuvo.demo", "admin@resuvo.demo"}
            found_demo = db.query(User).filter(User.email.in_(demo_emails)).all()
            assert found_demo == [], (
                f"Demo users must NOT be seeded when APP_ENV={app_env!r}, SEED_DEMO_DATA={seed_demo_data!r}"
            )
            assert db.query(ScoringProfile).count() == 10
            assert db.query(DataSource).filter(DataSource.name == "ESCO").count() == 1
    finally:
        engine.dispose()
        get_settings.cache_clear()
