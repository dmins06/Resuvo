"""Authentication module exports."""

from app.modules.auth.dependencies import bearer_scheme, get_current_user, require_admin
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UserResponse,
)
from app.modules.auth.service import AuthService

__all__ = [
    "AuthResponse",
    "AuthService",
    "LoginRequest",
    "MessageResponse",
    "RegisterRequest",
    "UserResponse",
    "bearer_scheme",
    "get_current_user",
    "require_admin",
]
