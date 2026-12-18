from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.enums import AnalysisStatus, CareerLevel, ScanType
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.analysis.schemas import (
    AnalysisDetailResponse,
    AnalysisSummaryResponse,
    DeepScanRequest,
    QuickScanRequest,
    RecommendationResponse,
)
from app.modules.analysis.service import AnalysisService
from app.modules.auth.dependencies import get_current_user

router = APIRouter(tags=["Analysis"])


@router.post(
    "/quick-scan",
    response_model=AnalysisDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_quick_scan(
    payload: QuickScanRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AnalysisDetailResponse:
    """Run a 7-criterion Quick Scan ATS evaluation on a resume version."""
    return AnalysisService.run_quick_scan(db, current_user, payload)


@router.post(
    "/deep-scan",
    response_model=AnalysisDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_deep_scan(
    payload: DeepScanRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AnalysisDetailResponse:
    """Run a 5-criterion Deep Scan comparing a resume against a job description."""
    return AnalysisService.run_deep_scan(db, current_user, payload)


@router.get("", response_model=list[AnalysisSummaryResponse])
def list_analyses(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    scan_type: Annotated[ScanType | None, Query()] = None,
    career_level: Annotated[CareerLevel | None, Query()] = None,
    status_filter: Annotated[AnalysisStatus | None, Query(alias="status")] = None,
    resume_id: Annotated[str | None, Query()] = None,
) -> list[AnalysisSummaryResponse]:
    """List analysis sessions owned by the authenticated user."""
    return AnalysisService.list_analyses(
        db=db,
        user=current_user,
        scan_type=scan_type,
        career_level=career_level,
        status_filter=status_filter,
        resume_id=resume_id,
    )


@router.get("/{session_id}", response_model=AnalysisDetailResponse)
def get_analysis(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AnalysisDetailResponse:
    """Retrieve a complete analysis report and its recommendations."""
    return AnalysisService.get_analysis(db, current_user, session_id)


@router.get("/{session_id}/recommendations", response_model=list[RecommendationResponse])
def get_analysis_recommendations(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[RecommendationResponse]:
    """Retrieve prioritized recommendations for a specific analysis session."""
    return AnalysisService.get_recommendations(db, current_user, session_id)
