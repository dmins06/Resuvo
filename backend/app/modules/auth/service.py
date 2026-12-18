from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.enums import UserRole
from app.core.errors import AuthenticationError, ConflictError
from app.core.security import create_access_token, hash_password, verify_password
from app.infrastructure.database.models import User
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UserResponse,
)


class AuthService:
    """Authentication business logic for registration, login, and logout."""

    @staticmethod
    def _build_auth_response(user: User) -> AuthResponse:
        settings = get_settings()
        token = create_access_token(
            subject=user.id,
            role=user.role,
            email=user.email,
        )
        return AuthResponse(
            access_token=token,
            token_type="bearer",
            expires_in=settings.JWT_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    @staticmethod
    def register(db: Session, payload: RegisterRequest) -> AuthResponse:
        normalized_email = str(payload.email).strip().lower()
        existing = (
            db.query(User)
            .filter(func.lower(User.email) == normalized_email)
            .first()
        )
        if existing is not None:
            raise ConflictError("An account with this email already exists.")

        user = User(
            email=normalized_email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            role=UserRole.CANDIDATE.value,
            target_career_level=payload.target_career_level.value,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return AuthService._build_auth_response(user)

    @staticmethod
    def login(db: Session, payload: LoginRequest) -> AuthResponse:
        normalized_email = str(payload.email).strip().lower()
        user = (
            db.query(User)
            .filter(func.lower(User.email) == normalized_email)
            .first()
        )
        if user is None or not verify_password(payload.password, user.password_hash):
            raise AuthenticationError("Invalid email or password.")
        if not user.is_active:
            raise AuthenticationError("User account is inactive.")

        return AuthService._build_auth_response(user)

    @staticmethod
    def logout() -> MessageResponse:
        return MessageResponse(message="Logged out successfully.")
