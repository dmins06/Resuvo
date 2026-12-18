"""Users module exports."""

from app.modules.users.schemas import UserUpdateRequest
from app.modules.users.service import UserService

__all__ = [
    "UserService",
    "UserUpdateRequest",
]
