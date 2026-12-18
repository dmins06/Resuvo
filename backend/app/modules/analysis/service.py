import logging
from typing import Any

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session, selectinload

from app.config.settings import get_settings
from app.core.enums import (
    AnalysisStatus,
    CareerLevel,
    RecommendationPriority,
    ScanType,
    UserRole,
)
from app.core.errors import AppError, AuthorizationError, NotFoundError, ValidationError
from app.core.security import redact_pii
from app.infrastructure.database.models import (
    AnalysisResult,
    AnalysisSession,
    DataSource,
    JobDescription,
    Recommendation,
    Resume,
    ResumeVersion,
    ScoringProfile,
    User,
)
from app.modules.analysis.schemas import (
    AnalysisDetailResponse,
    AnalysisSummaryResponse,
    CriterionScoreItem,
    DeepScanRequest,
    QuickScanRequest,
    RecommendationResponse,
)
from app.modules.analysis.state_machine import AnalysisStateMachine
from app.modules.jobs.schemas import JobCreateRequest
from app.modules.jobs.service import JobService
from app.modules.open_data.cache_repo import OpenDataCacheRepository
from app.modules.open_data.esco_provider import ESCOProvider
from app.modules.open_data.services import SkillNormalizationService
from app.modules.parsing.parser import JobDescriptionParser, ResumeParserService
from app.modules.parsing.schemas import ParsedJobDescription, ParsedResume
from app.modules.recommendations.service import RecommendationService
from app.modules.scoring.engine import AdaptiveScoringEngine
from app.modules.scoring.schemas import ScoringOutput

logger = logging.getLogger(__name__)

_PRIORITY_RANK = {
    RecommendationPriority.HIGH.value: 0,
    RecommendationPriority.MEDIUM.value: 1,
    RecommendationPriority.LOW.value: 2,
}


def _sanitize_error_message(exc: Exception) -> str:
    """Produce a safe error message without secrets, stack traces, or raw CV text."""
    if isinstance(exc, AppError):
        return redact_pii(exc.message)[:300]
    return f"Analysis processing failed ({type(exc).__name__})."


def _rehydrate_parsed_resume(version: ResumeVersion) -> ParsedResume:
    if version.parsed_json:
        try:
            return ParsedResume.model_validate(version.parsed_json)
        except PydanticValidationError:
            logger.warning("Stored parsed_json invalid for version %s; re-parsing raw_text.", version.id)
    return ResumeParserService().parse_text(version.raw_text or "")


def _rehydrate_parsed_jd(job: JobDescription) -> ParsedJobDescription:
    if job.parsed_json:
        try:
            return ParsedJobDescription.model_validate(job.parsed_json)
        except PydanticValidationError:
            logger.warning("Stored parsed_json invalid for job %s; re-parsing raw_text.", job.id)
    return JobDescriptionParser().parse(job.raw_text or "", title=job.title or "")


def _build_skill_normalizer(db: Session) -> SkillNormalizationService:
    settings = get_settings()
    esco_source = db.query(DataSource).filter(DataSource.name == "ESCO").first()
    if esco_source is not None and not esco_source.is_enabled:
        offline_settings = settings.model_copy(update={"OPEN_DATA_PROVIDER": "offline"})
        provider = ESCOProvider(settings=offline_settings)
    else:
        provider = ESCOProvider(settings=settings)
    return SkillNormalizationService(
        provider=provider,
        cache_repo=OpenDataCacheRepository(db),
    )


def _merge_provenance(*provenances: dict[str, str]) -> tuple[str | None, str | None]:
    non_empty = [p for p in provenances if p]
    if not non_empty:
        return None, None
    for prov in non_empty:
        if prov.get("source") == ESCOProvider.LIVE_SOURCE_LABEL:
            return prov.get("source"), prov.get("dataset_version")
    first = non_empty[0]
    return first.get("source"), first.get("dataset_version")


def _build_criterion_score_items(
    scoring_output: ScoringOutput,
    profile: ScoringProfile,
) -> list[CriterionScoreItem]:
    label_map = {w.criterion_key: w.criterion_label for w in profile.weights}
    items: list[CriterionScoreItem] = []

    for key, score in scoring_output.criterion_scores.items():
        weight = scoring_output.applied_weights.get(key, 0.0)
        detail = scoring_output.criterion_details.get(key)
        label = label_map.get(key) or key.replace("_", " ").title()
        items.append(
            CriterionScoreItem(
                key=key,
                label=label,
                score=float(score),
                weight=float(weight),
                weighted_contribution=round(float(score) * float(weight), 2),
                evidence=detail.evidence if detail else "",
            )
        )
    return items


def _deserialize_criterion_scores(
    result: AnalysisResult | None,
    profile: ScoringProfile | None,
) -> list[CriterionScoreItem]:
    if result is None:
        return []
    raw = result.criterion_scores_json
    if isinstance(raw, dict) and isinstance(raw.get("items"), list):
        items: list[CriterionScoreItem] = []
        for entry in raw["items"]:
            if isinstance(entry, dict):
                items.append(CriterionScoreItem.model_validate(entry))
        return items

    if isinstance(raw, dict):
        weight_map = {w.criterion_key: w for w in (profile.weights if profile else [])}
        items = []
        for key, val in raw.items():
            if not isinstance(val, (int, float)):
                continue
            w_row = weight_map.get(key)
            weight = float(w_row.weight) if w_row else 0.0
            label = w_row.criterion_label if w_row else key.replace("_", " ").title()
            score = float(val)
            items.append(
                CriterionScoreItem(
                    key=key,
                    label=label,
                    score=score,
                    weight=weight,
                    weighted_contribution=round(score * weight, 2),
                    evidence="",
                )
            )
        return items

    return []


def _to_summary_response(session: AnalysisSession) -> AnalysisSummaryResponse:
    result = session.result
    return AnalysisSummaryResponse(
        id=session.id,
        scan_type=ScanType(session.scan_type),
        career_level=CareerLevel(session.career_level),
        status=AnalysisStatus(session.status),
        resume_id=session.resume_id,
        resume_title=session.resume.title if session.resume else None,
        resume_version_id=session.resume_version_id,
        job_description_id=session.job_description_id,
        scoring_profile_id=session.scoring_profile_id,
        scoring_profile_version=(
            session.scoring_profile.version if session.scoring_profile else None
        ),
        overall_score=result.overall_score if result else None,
        keyword_match_score=result.keyword_match_score if result else None,
        semantic_similarity_score=result.semantic_similarity_score if result else None,
        created_at=session.created_at,
        completed_at=session.completed_at,
    )


def _to_recommendation_response(rec: Recommendation) -> RecommendationResponse:
    return RecommendationResponse(
        id=rec.id,
        issue=rec.issue,
        criterion=rec.criterion,
        evidence=rec.evidence or "",
        explanation=rec.explanation,
        suggested_improvement=rec.suggested_improvement,
        priority=RecommendationPriority(rec.priority),
        source=rec.source,
    )


def _to_detail_response(session: AnalysisSession) -> AnalysisDetailResponse:
    result = session.result
    summary = _to_summary_response(session)
    ordered_recs = sorted(
        list(result.recommendations) if result else [],
        key=lambda r: _PRIORITY_RANK.get(r.priority, 99),
    )

    return AnalysisDetailResponse(
        **summary.model_dump(),
        experience_match_score=result.experience_match_score if result else None,
        criterion_scores=_deserialize_criterion_scores(result, session.scoring_profile),
        matched_skills=list(result.matched_skills_json or []) if result else [],
        missing_skills=list(result.missing_skills_json or []) if result else [],
        strengths=list(result.strengths_json or []) if result else [],
        issues=list(result.issues_json or []) if result else [],
        explanation=result.explanation if result else None,
        open_data_source=result.open_data_source if result else None,
        open_data_version=result.open_data_version if result else None,
        ai_provider_used=result.ai_provider_used if result else None,
        error_message=session.error_message,
        recommendations=[_to_recommendation_response(r) for r in ordered_recs],
    )


class AnalysisService:
    """Orchestrates Quick Scan and Deep Scan execution, persistence, and retrieval."""

    @staticmethod
    def _resolve_resume_and_version(
        db: Session,
        user: User,
        resume_id: str,
        resume_version_id: str | None,
    ) -> tuple[Resume, ResumeVersion]:
        resume = (
            db.query(Resume)
            .options(selectinload(Resume.versions))
            .filter(Resume.id == resume_id)
            .first()
        )
        if resume is None:
            raise NotFoundError(f"Resume '{resume_id}' was not found.")
        if resume.user_id != user.id and user.role != UserRole.ADMIN.value:
            raise AuthorizationError("You do not have permission to analyze this resume.")

        target_version_id = resume_version_id or resume.current_version_id
        version: ResumeVersion | None = None
        if target_version_id:
            version = next(
                (v for v in resume.versions if v.id == target_version_id),
                None,
            )
            if version is None:
                raise NotFoundError(
                    f"Resume version '{target_version_id}' was not found for resume '{resume_id}'."
                )
        elif resume.versions:
            version = max(resume.versions, key=lambda v: v.version_number)
        else:
            raise ValidationError("Resume has no uploaded versions to analyze.")

        return resume, version

    @staticmethod
    def _get_active_profile(
        db: Session,
        scan_type: ScanType,
        career_level: CareerLevel,
    ) -> ScoringProfile:
        profile = (
            db.query(ScoringProfile)
            .options(selectinload(ScoringProfile.weights))
            .filter(
                ScoringProfile.scan_type == scan_type.value,
                ScoringProfile.career_level == career_level.value,
                ScoringProfile.is_active.is_(True),
            )
            .order_by(ScoringProfile.version.desc())
            .first()
        )
        if profile is None:
            raise NotFoundError(
                f"No active scoring profile found for {scan_type.value} ({career_level.value})."
            )
        return profile

    @staticmethod
    def _load_session_for_response(db: Session, session_id: str) -> AnalysisSession:
        session = (
            db.query(AnalysisSession)
            .options(
                selectinload(AnalysisSession.resume),
                selectinload(AnalysisSession.scoring_profile).selectinload(ScoringProfile.weights),
                selectinload(AnalysisSession.result).selectinload(AnalysisResult.recommendations),
            )
            .filter(AnalysisSession.id == session_id)
            .first()
        )
        if session is None:
            raise NotFoundError(f"Analysis session '{session_id}' was not found.")
        return session

    @staticmethod
    def _persist_result_and_complete(
        db: Session,
        session: AnalysisSession,
        profile: ScoringProfile,
        scoring_output: ScoringOutput,
        rec_items: list[Any],
        ai_source: str,
        open_data_source: str | None,
        open_data_version: str | None,
    ) -> None:
        criterion_items = _build_criterion_score_items(scoring_output, profile)
        result = AnalysisResult(
            session_id=session.id,
            overall_score=scoring_output.overall_score,
            keyword_match_score=scoring_output.keyword_match_score,
            semantic_similarity_score=scoring_output.semantic_similarity_score,
            experience_match_score=scoring_output.experience_match_score,
            criterion_scores_json={
                "items": [item.model_dump() for item in criterion_items],
                "scores": dict(scoring_output.criterion_scores),
            },
            matched_skills_json=list(scoring_output.matched_skills),
            missing_skills_json=list(scoring_output.missing_skills),
            strengths_json=list(scoring_output.strengths),
            issues_json=list(scoring_output.issues),
            explanation=scoring_output.explanation,
            open_data_source=open_data_source,
            open_data_version=open_data_version,
            ai_provider_used=ai_source,
        )
        for item in rec_items:
            result.recommendations.append(
                Recommendation(
                    issue=item.issue,
                    criterion=item.criterion,
                    evidence=item.evidence,
                    explanation=item.explanation,
                    suggested_improvement=item.suggested_improvement,
                    priority=item.priority.value,
                    source=ai_source,
                )
            )
        db.add(result)
        db.flush()

        AnalysisStateMachine.transition(session, AnalysisStatus.COMPLETED)
        db.add(session)
        db.commit()

    @staticmethod
    def run_quick_scan(
        db: Session,
        user: User,
        payload: QuickScanRequest,
    ) -> AnalysisDetailResponse:
        resume, version = AnalysisService._resolve_resume_and_version(
            db, user, payload.resume_id, payload.resume_version_id
        )
        career_level = payload.career_level or CareerLevel(user.target_career_level)
        profile = AnalysisService._get_active_profile(db, ScanType.QUICK_SCAN, career_level)

        session = AnalysisSession(
            user_id=user.id,
            resume_id=resume.id,
            resume_version_id=version.id,
            job_description_id=None,
            scoring_profile_id=profile.id,
            scan_type=ScanType.QUICK_SCAN.value,
            career_level=career_level.value,
            status=AnalysisStatus.PENDING.value,
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        session_id = session.id
        AnalysisStateMachine.transition(session, AnalysisStatus.PROCESSING)
        db.commit()
        db.refresh(session)

        try:
            parsed_resume = _rehydrate_parsed_resume(version)
            normalizer = _build_skill_normalizer(db)
            norm_cv_skills, cv_prov = normalizer.normalize_skills(parsed_resume.skills)

            weights = {w.criterion_key: float(w.weight) for w in profile.weights}
            scoring_output = AdaptiveScoringEngine().score_quick_scan(
                parsed_resume=parsed_resume,
                career_level=career_level,
                weights=weights,
                normalized_cv_skills=norm_cv_skills,
                profile_id=profile.id,
                profile_version=str(profile.version),
            )
            rec_items, ai_source = RecommendationService().generate(
                scoring_output=scoring_output,
                parsed_resume=parsed_resume,
                parsed_jd=None,
                career_level=career_level,
                scan_type=ScanType.QUICK_SCAN,
            )
            od_source, od_version = _merge_provenance(cv_prov)

            session_ref = db.query(AnalysisSession).filter(AnalysisSession.id == session_id).first()
            profile_ref = (
                db.query(ScoringProfile)
                .options(selectinload(ScoringProfile.weights))
                .filter(ScoringProfile.id == profile.id)
                .first()
            )
            assert session_ref is not None and profile_ref is not None

            AnalysisService._persist_result_and_complete(
                db=db,
                session=session_ref,
                profile=profile_ref,
                scoring_output=scoring_output,
                rec_items=rec_items,
                ai_source=ai_source,
                open_data_source=od_source,
                open_data_version=od_version,
            )
        except Exception as exc:
            db.rollback()
            failed_session = db.query(AnalysisSession).filter(AnalysisSession.id == session_id).first()
            if failed_session is not None and failed_session.status != AnalysisStatus.FAILED.value:
                AnalysisStateMachine.transition(
                    failed_session,
                    AnalysisStatus.FAILED,
                    error_message=_sanitize_error_message(exc),
                )
                db.commit()
            raise

        loaded = AnalysisService._load_session_for_response(db, session_id)
        return _to_detail_response(loaded)

    @staticmethod
    def run_deep_scan(
        db: Session,
        user: User,
        payload: DeepScanRequest,
    ) -> AnalysisDetailResponse:
        resume, version = AnalysisService._resolve_resume_and_version(
            db, user, payload.resume_id, payload.resume_version_id
        )

        if payload.job_description_id:
            job = db.query(JobDescription).filter(JobDescription.id == payload.job_description_id).first()
            if job is None:
                raise NotFoundError(f"Job description '{payload.job_description_id}' was not found.")
            if job.user_id != user.id and user.role != UserRole.ADMIN.value:
                raise AuthorizationError("You do not have permission to use this job description.")
            career_level = payload.career_level or CareerLevel(job.career_level)
        else:
            career_level = payload.career_level or CareerLevel(user.target_career_level)
            created_job = JobService.create_job(
                db,
                user,
                JobCreateRequest(
                    title=(payload.jd_title or "").strip() or "Target Job Description",
                    company=payload.jd_company,
                    raw_text=payload.jd_text or "",
                    career_level=career_level,
                ),
            )
            job = db.query(JobDescription).filter(JobDescription.id == created_job.id).first()
            assert job is not None

        profile = AnalysisService._get_active_profile(db, ScanType.DEEP_SCAN, career_level)

        session = AnalysisSession(
            user_id=user.id,
            resume_id=resume.id,
            resume_version_id=version.id,
            job_description_id=job.id,
            scoring_profile_id=profile.id,
            scan_type=ScanType.DEEP_SCAN.value,
            career_level=career_level.value,
            status=AnalysisStatus.PENDING.value,
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        session_id = session.id
        AnalysisStateMachine.transition(session, AnalysisStatus.PROCESSING)
        db.commit()
        db.refresh(session)

        try:
            parsed_resume = _rehydrate_parsed_resume(version)
            parsed_jd = _rehydrate_parsed_jd(job)
            normalizer = _build_skill_normalizer(db)

            norm_cv_skills, cv_prov = normalizer.normalize_skills(parsed_resume.skills)
            norm_jd_req, req_prov = normalizer.normalize_skills(parsed_jd.required_skills)
            norm_jd_pref, pref_prov = normalizer.normalize_skills(parsed_jd.preferred_skills)

            weights = {w.criterion_key: float(w.weight) for w in profile.weights}
            scoring_output = AdaptiveScoringEngine().score_deep_scan(
                parsed_resume=parsed_resume,
                parsed_jd=parsed_jd,
                career_level=career_level,
                weights=weights,
                normalized_cv_skills=norm_cv_skills,
                normalized_jd_required=norm_jd_req,
                normalized_jd_preferred=norm_jd_pref,
                profile_id=profile.id,
                profile_version=str(profile.version),
            )
            rec_items, ai_source = RecommendationService().generate(
                scoring_output=scoring_output,
                parsed_resume=parsed_resume,
                parsed_jd=parsed_jd,
                career_level=career_level,
                scan_type=ScanType.DEEP_SCAN,
            )
            od_source, od_version = _merge_provenance(cv_prov, req_prov, pref_prov)

            session_ref = db.query(AnalysisSession).filter(AnalysisSession.id == session_id).first()
            profile_ref = (
                db.query(ScoringProfile)
                .options(selectinload(ScoringProfile.weights))
                .filter(ScoringProfile.id == profile.id)
                .first()
            )
            assert session_ref is not None and profile_ref is not None

            AnalysisService._persist_result_and_complete(
                db=db,
                session=session_ref,
                profile=profile_ref,
                scoring_output=scoring_output,
                rec_items=rec_items,
                ai_source=ai_source,
                open_data_source=od_source,
                open_data_version=od_version,
            )
        except Exception as exc:
            db.rollback()
            failed_session = db.query(AnalysisSession).filter(AnalysisSession.id == session_id).first()
            if failed_session is not None and failed_session.status != AnalysisStatus.FAILED.value:
                AnalysisStateMachine.transition(
                    failed_session,
                    AnalysisStatus.FAILED,
                    error_message=_sanitize_error_message(exc),
                )
                db.commit()
            raise

        loaded = AnalysisService._load_session_for_response(db, session_id)
        return _to_detail_response(loaded)

    @staticmethod
    def list_analyses(
        db: Session,
        user: User,
        scan_type: ScanType | None = None,
        career_level: CareerLevel | None = None,
        status_filter: AnalysisStatus | None = None,
        resume_id: str | None = None,
    ) -> list[AnalysisSummaryResponse]:
        query = (
            db.query(AnalysisSession)
            .options(
                selectinload(AnalysisSession.resume),
                selectinload(AnalysisSession.scoring_profile),
                selectinload(AnalysisSession.result),
            )
            .filter(AnalysisSession.user_id == user.id)
        )
        if scan_type is not None:
            query = query.filter(AnalysisSession.scan_type == scan_type.value)
        if career_level is not None:
            query = query.filter(AnalysisSession.career_level == career_level.value)
        if status_filter is not None:
            query = query.filter(AnalysisSession.status == status_filter.value)
        if resume_id is not None:
            query = query.filter(AnalysisSession.resume_id == resume_id)

        sessions = query.order_by(AnalysisSession.created_at.desc()).all()
        return [_to_summary_response(s) for s in sessions]

    @staticmethod
    def get_analysis(
        db: Session,
        user: User,
        session_id: str,
    ) -> AnalysisDetailResponse:
        session = AnalysisService._load_session_for_response(db, session_id)
        if session.user_id != user.id and user.role != UserRole.ADMIN.value:
            raise AuthorizationError("You do not have permission to access this analysis.")
        return _to_detail_response(session)

    @staticmethod
    def get_recommendations(
        db: Session,
        user: User,
        session_id: str,
    ) -> list[RecommendationResponse]:
        session = AnalysisService._load_session_for_response(db, session_id)
        if session.user_id != user.id and user.role != UserRole.ADMIN.value:
            raise AuthorizationError("You do not have permission to access these recommendations.")
        if session.result is None:
            return []
        ordered = sorted(
            session.result.recommendations,
            key=lambda r: _PRIORITY_RANK.get(r.priority, 99),
        )
        return [_to_recommendation_response(r) for r in ordered]
