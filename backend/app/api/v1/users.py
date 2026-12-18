from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.schemas import MessageResponse, UserResponse
from app.modules.users.schemas import UserUpdateRequest
from app.modules.users.service import UserService

router = APIRouter(tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    """Fetch the authenticated user's profile."""
    return UserService.get_me(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserResponse:
    """Update the authenticated user's name or target career level."""
    return UserService.update_me(db, current_user, payload)


@router.delete("/me", response_model=MessageResponse)
def delete_me(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Permanently delete the authenticated user's account and stored resumes."""
    return UserService.delete_me(db, current_user)
