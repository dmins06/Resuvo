from datetime import UTC, datetime

from sqlalchemy import func, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.config.settings import get_settings
from app.core.enums import ScanType
from app.core.errors import NotFoundError, ValidationError
from app.infrastructure.database.models import (
    AnalysisSession,
    DataSource,
    Resume,
    ScoringProfile,
    ScoringWeight,
    User,
)
from app.modules.admin.schemas import (
    AdminUserUpdateRequest,
    DataSourceResponse,
    DataSourceUpdateRequest,
    ScoringProfileCreateRequest,
    ScoringProfileResponse,
    ScoringProfileUpdateRequest,
    ScoringWeightInput,
    SystemHealthResponse,
)
from app.modules.auth.schemas import UserResponse
from app.modules.scoring.engine import (
    DEFAULT_DEEP_SCAN_WEIGHTS,
    DEFAULT_QUICK_SCAN_WEIGHTS,
    AdaptiveScoringEngine,
)


def _expected_keys_for_scan(scan_type: ScanType) -> list[str]:
    if scan_type == ScanType.QUICK_SCAN:
        return list(DEFAULT_QUICK_SCAN_WEIGHTS.keys())
    return list(DEFAULT_DEEP_SCAN_WEIGHTS.keys())


def _validate_weight_items(
    items: list[ScoringWeightInput],
    scan_type: ScanType,
) -> dict[str, float]:
    weight_map: dict[str, float] = {}
    for item in items:
        if item.criterion_key in weight_map:
            raise ValidationError(
                f"Duplicate criterion_key '{item.criterion_key}' in scoring weights."
            )
        weight_map[item.criterion_key] = float(item.weight)

    return AdaptiveScoringEngine.validate_weights(
        weight_map,
        expected_keys=_expected_keys_for_scan(scan_type),
    )


class AdminService:
    """Administrative business logic for users, versioned scoring profiles, data sources, and health."""

    @staticmethod
    def list_users(db: Session) -> list[UserResponse]:
        users = db.query(User).order_by(User.created_at.desc()).all()
        return [UserResponse.model_validate(u) for u in users]

    @staticmethod
    def update_user(
        db: Session,
        user_id: str,
        payload: AdminUserUpdateRequest,
    ) -> UserResponse:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise NotFoundError(f"User '{user_id}' was not found.")

        if payload.is_active is not None:
            user.is_active = payload.is_active
        if payload.role is not None:
            user.role = payload.role.value

        db.add(user)
        db.commit()
        db.refresh(user)
        return UserResponse.model_validate(user)

    @staticmethod
    def list_scoring_profiles(db: Session) -> list[ScoringProfileResponse]:
        profiles = (
            db.query(ScoringProfile)
            .options(selectinload(ScoringProfile.weights))
            .order_by(
                ScoringProfile.scan_type.asc(),
                ScoringProfile.career_level.asc(),
                ScoringProfile.version.desc(),
            )
            .all()
        )
        return [ScoringProfileResponse.model_validate(p) for p in profiles]

    @staticmethod
    def create_scoring_profile(
        db: Session,
        admin_user: User,
        payload: ScoringProfileCreateRequest,
    ) -> ScoringProfileResponse:
        validated_weights = _validate_weight_items(payload.weights, payload.scan_type)

        max_version = (
            db.query(func.max(ScoringProfile.version))
            .filter(
                ScoringProfile.scan_type == payload.scan_type.value,
                ScoringProfile.career_level == payload.career_level.value,
            )
            .scalar()
        ) or 0

        (
            db.query(ScoringProfile)
            .filter(
                ScoringProfile.scan_type == payload.scan_type.value,
                ScoringProfile.career_level == payload.career_level.value,
                ScoringProfile.is_active.is_(True),
            )
            .update({"is_active": False}, synchronize_session="fetch")
        )

        new_profile = ScoringProfile(
            name=payload.name,
            scan_type=payload.scan_type.value,
            career_level=payload.career_level.value,
            version=int(max_version) + 1,
            is_active=True,
            is_provisional=False,
            description=payload.description,
            created_by=admin_user.id,
        )
        for item in payload.weights:
            new_profile.weights.append(
                ScoringWeight(
                    criterion_key=item.criterion_key,
                    criterion_label=item.criterion_label,
                    weight=validated_weights[item.criterion_key],
                    description=item.description,
                )
            )

        db.add(new_profile)
        db.commit()

        loaded = (
            db.query(ScoringProfile)
            .options(selectinload(ScoringProfile.weights))
            .filter(ScoringProfile.id == new_profile.id)
            .first()
        )
        return ScoringProfileResponse.model_validate(loaded)

    @staticmethod
    def update_scoring_profile(
        db: Session,
        admin_user: User,
        profile_id: str,
        payload: ScoringProfileUpdateRequest,
    ) -> ScoringProfileResponse:
        target = (
            db.query(ScoringProfile)
            .options(selectinload(ScoringProfile.weights))
            .filter(ScoringProfile.id == profile_id)
            .first()
        )
        if target is None:
            raise NotFoundError(f"Scoring profile '{profile_id}' was not found.")

        scan_type = ScanType(target.scan_type)
        validated_weights = _validate_weight_items(payload.weights, scan_type)

        max_version = (
            db.query(func.max(ScoringProfile.version))
            .filter(
                ScoringProfile.scan_type == target.scan_type,
                ScoringProfile.career_level == target.career_level,
            )
            .scalar()
        ) or 0

        # Deactivate previous active profile(s) without mutating historical versions or weights
        (
            db.query(ScoringProfile)
            .filter(
                ScoringProfile.scan_type == target.scan_type,
                ScoringProfile.career_level == target.career_level,
                ScoringProfile.is_active.is_(True),
            )
            .update({"is_active": False}, synchronize_session="fetch")
        )

        new_profile = ScoringProfile(
            name=payload.name if payload.name is not None else target.name,
            scan_type=target.scan_type,
            career_level=target.career_level,
            version=int(max_version) + 1,
            is_active=True,
            is_provisional=(
                payload.is_provisional if payload.is_provisional is not None else False
            ),
            description=(
                payload.description if payload.description is not None else target.description
            ),
            created_by=admin_user.id,
        )
        for item in payload.weights:
            new_profile.weights.append(
                ScoringWeight(
                    criterion_key=item.criterion_key,
                    criterion_label=item.criterion_label,
                    weight=validated_weights[item.criterion_key],
                    description=item.description,
                )
            )

        db.add(new_profile)
        db.commit()

        loaded = (
            db.query(ScoringProfile)
            .options(selectinload(ScoringProfile.weights))
            .filter(ScoringProfile.id == new_profile.id)
            .first()
        )
        return ScoringProfileResponse.model_validate(loaded)

    @staticmethod
    def list_data_sources(db: Session) -> list[DataSourceResponse]:
        sources = db.query(DataSource).order_by(DataSource.name.asc()).all()
        return [DataSourceResponse.model_validate(s) for s in sources]

    @staticmethod
    def update_data_source(
        db: Session,
        source_id: str,
        payload: DataSourceUpdateRequest,
    ) -> DataSourceResponse:
        source = db.query(DataSource).filter(DataSource.id == source_id).first()
        if source is None:
            raise NotFoundError(f"Data source '{source_id}' was not found.")

        if payload.is_enabled is not None:
            source.is_enabled = payload.is_enabled
            if payload.status is None:
                source.status = "ACTIVE" if payload.is_enabled else "DISABLED"
        if payload.status is not None:
            source.status = payload.status.strip()
        if payload.dataset_version is not None:
            source.dataset_version = payload.dataset_version.strip()
        if payload.base_url is not None:
            source.base_url = payload.base_url.strip()

        source.last_checked_at = datetime.now(UTC)
        db.add(source)
        db.commit()
        db.refresh(source)
        return DataSourceResponse.model_validate(source)

    @staticmethod
    def get_system_health(db: Session) -> SystemHealthResponse:
        settings = get_settings()
        db_status = "connected"
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError:
            db_status = "error"

        total_users = int(db.query(func.count(User.id)).scalar() or 0)
        total_resumes = int(db.query(func.count(Resume.id)).scalar() or 0)
        total_analyses = int(db.query(func.count(AnalysisSession.id)).scalar() or 0)
        active_profiles = int(
            db.query(func.count(ScoringProfile.id))
            .filter(ScoringProfile.is_active.is_(True))
            .scalar()
            or 0
        )

        return SystemHealthResponse(
            status="ok" if db_status == "connected" else "degraded",
            app=settings.APP_NAME,
            version=settings.APP_VERSION,
            database=db_status,
            ai_provider=settings.AI_PROVIDER,
            open_data_provider=settings.OPEN_DATA_PROVIDER,
            total_users=total_users,
            total_resumes=total_resumes,
            total_analyses=total_analyses,
            active_scoring_profiles=active_profiles,
        )
