
import logging

import httpx
from sqlalchemy.orm import Session

from app.infrastructure.database.models import Resume, ResumeVersion, User
from app.infrastructure.storage.file_storage import (
    FileStorageProvider,
    get_storage_provider,
)
from app.modules.auth.schemas import MessageResponse, UserResponse
from app.modules.users.schemas import UserUpdateRequest

logger = logging.getLogger(__name__)


class UserService:
    """User profile management and account deletion service."""

    @staticmethod
    def get_me(user: User) -> UserResponse:
        return UserResponse.model_validate(user)

    @staticmethod
    def update_me(db: Session, user: User, payload: UserUpdateRequest) -> UserResponse:
        if payload.full_name is not None:
            user.full_name = payload.full_name
        if payload.target_career_level is not None:
            user.target_career_level = payload.target_career_level.value

        db.add(user)
        db.commit()
        db.refresh(user)
        return UserResponse.model_validate(user)

    @staticmethod
    def delete_me(
        db: Session,
        user: User,
        storage: FileStorageProvider | None = None,
    ) -> MessageResponse:
        storage_provider = storage or get_storage_provider()
        user_id = user.id

        storage_paths: list[str] = [
            row[0]
            for row in (
                db.query(ResumeVersion.storage_path)
                .join(Resume, Resume.id == ResumeVersion.resume_id)
                .filter(Resume.user_id == user_id)
                .all()
            )
            if row[0]
        ]

        db.delete(user)
        db.commit()

        for path in storage_paths:
            try:
                storage_provider.delete_file(path)
            except (OSError, httpx.HTTPError, ValueError) as exc:
                logger.warning("Failed to delete storage file %s during account deletion: %s", path, exc)

        try:
            storage_provider.delete_prefix(user_id)
        except (OSError, httpx.HTTPError, ValueError) as exc:
            logger.warning("Failed to delete storage prefix %s during account deletion: %s", user_id, exc)

        return MessageResponse(message="Account and associated data permanently deleted.")
