import secrets
from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.enums import CareerLevel, UserRole
from app.core.errors import AuthenticationError, AuthorizationError
from app.core.security import decode_access_token, hash_password
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def _provision_supabase_user(db: Session, payload: dict[str, Any], sub: str) -> User:
    raw_email = payload.get("email")
    if not isinstance(raw_email, str) or not raw_email.strip():
        raise AuthenticationError("Authenticated Supabase user is not provisioned.")

    normalized_email = raw_email.strip().lower()
    user_by_email = (
        db.query(User)
        .filter(func.lower(User.email) == normalized_email)
        .first()
    )
    if user_by_email is not None:
        return user_by_email

    metadata = payload.get("user_metadata")
    full_name = ""
    if isinstance(metadata, dict) and isinstance(metadata.get("full_name"), str):
        full_name = metadata["full_name"].strip()
    if not full_name:
        full_name = normalized_email.split("@")[0]

    new_user = User(
        id=sub,
        email=normalized_email,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        full_name=full_name,
        role=UserRole.CANDIDATE.value,
        target_career_level=CareerLevel.JUNIOR.value,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Validate Bearer JWT and return the active authenticated User."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise AuthenticationError("Authentication credentials were not provided.")

    payload = decode_access_token(credentials.credentials)
    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub.strip():
        raise AuthenticationError("Invalid access token payload: missing subject.")

    user = db.query(User).filter(User.id == sub).first()
    if user is None:
        settings = get_settings()
        if settings.AUTH_PROVIDER.strip().lower() == "supabase":
            user = _provision_supabase_user(db, payload, sub)
        else:
            raise AuthenticationError("User associated with token was not found.")

    if not user.is_active:
        raise AuthenticationError("User account is inactive.")

    return user


def require_admin(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    """Ensure the authenticated user holds ADMIN privileges."""
    if current_user.role != UserRole.ADMIN.value:
        raise AuthorizationError("Administrator privileges are required for this action.")
    return current_user
