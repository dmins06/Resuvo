from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.admin.schemas import (
    AdminUserUpdateRequest,
    DataSourceResponse,
    DataSourceUpdateRequest,
    ScoringProfileCreateRequest,
    ScoringProfileResponse,
    ScoringProfileUpdateRequest,
    SystemHealthResponse,
)
from app.modules.admin.service import AdminService
from app.modules.auth.dependencies import require_admin
from app.modules.auth.schemas import UserResponse

router = APIRouter(tags=["Admin"], dependencies=[Depends(require_admin)])


@router.get("/users", response_model=list[UserResponse])
def list_users(
    db: Annotated[Session, Depends(get_db)],
) -> list[UserResponse]:
    """List all registered users (admin only)."""
    return AdminService.list_users(db)


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
) -> UserResponse:
    """Update a user's active status or role (admin only)."""
    return AdminService.update_user(db, user_id, payload)


@router.get("/scoring-profiles", response_model=list[ScoringProfileResponse])
def list_scoring_profiles(
    db: Annotated[Session, Depends(get_db)],
) -> list[ScoringProfileResponse]:
    """List all scoring profiles ordered by scan type, career level, and version desc."""
    return AdminService.list_scoring_profiles(db)


@router.post(
    "/scoring-profiles",
    response_model=ScoringProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_scoring_profile(
    payload: ScoringProfileCreateRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> ScoringProfileResponse:
    """Create a new active versioned scoring profile."""
    return AdminService.create_scoring_profile(db, admin_user, payload)


@router.patch("/scoring-profiles/{profile_id}", response_model=ScoringProfileResponse)
def update_scoring_profile(
    profile_id: str,
    payload: ScoringProfileUpdateRequest,
    admin_user: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> ScoringProfileResponse:
    """Publish a new immutable scoring profile version while preserving historical runs."""
    return AdminService.update_scoring_profile(db, admin_user, profile_id, payload)


@router.get("/data-sources", response_model=list[DataSourceResponse])
def list_data_sources(
    db: Annotated[Session, Depends(get_db)],
) -> list[DataSourceResponse]:
    """List configured external open-data providers."""
    return AdminService.list_data_sources(db)


@router.patch("/data-sources/{source_id}", response_model=DataSourceResponse)
def update_data_source(
    source_id: str,
    payload: DataSourceUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
) -> DataSourceResponse:
    """Update open-data source configuration or enabled status."""
    return AdminService.update_data_source(db, source_id, payload)


@router.get("/system-health", response_model=SystemHealthResponse)
def get_system_health(
    db: Annotated[Session, Depends(get_db)],
) -> SystemHealthResponse:
    """Return platform-wide system health and aggregate metrics."""
    return AdminService.get_system_health(db)


@router.get("/health", response_model=SystemHealthResponse, include_in_schema=False)
def get_system_health_alias(
    db: Annotated[Session, Depends(get_db)],
) -> SystemHealthResponse:
    """Frontend-compatible alias for `/admin/system-health`."""
    return AdminService.get_system_health(db)
