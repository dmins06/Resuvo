import hashlib
import logging
import uuid
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.core.enums import UserRole
from app.core.errors import AuthorizationError, NotFoundError
from app.infrastructure.database.models import Resume, ResumeVersion, User
from app.infrastructure.storage.file_storage import (
    FileStorageProvider,
    build_storage_path,
    get_storage_provider,
)
from app.modules.parsing.parser import ResumeParserService
from app.modules.parsing.schemas import ParsedResume
from app.modules.resumes.schemas import ResumeResponse, ResumeVersionResponse

logger = logging.getLogger(__name__)

_DEFAULT_MIME_BY_EXT = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _build_parsed_json(parsed: ParsedResume) -> dict[str, Any]:
    """Serialize ParsedResume while adding a section-text map for UI consumption."""
    payload = parsed.model_dump()
    sections_map: dict[str, str] = {}
    for section_name in parsed.sections_detected:
        section_val = getattr(parsed, section_name, None)
        if isinstance(section_val, list):
            sections_map[section_name] = "\n".join(str(item) for item in section_val)
        elif isinstance(section_val, str):
            sections_map[section_name] = section_val
    payload["sections"] = sections_map
    return payload


def _resolve_mime_type(ext: str, content_type: str | None) -> str:
    if content_type and content_type.split(";")[0].strip():
        return content_type.split(";")[0].strip().lower()
    return _DEFAULT_MIME_BY_EXT.get(ext, "application/octet-stream")


def _to_resume_response(resume: Resume, include_versions: bool) -> ResumeResponse:
    ordered_versions = sorted(resume.versions or [], key=lambda v: v.version_number)
    latest_version: ResumeVersion | None = None
    if ordered_versions:
        if resume.current_version_id:
            latest_version = next(
                (v for v in ordered_versions if v.id == resume.current_version_id),
                ordered_versions[-1],
            )
        else:
            latest_version = ordered_versions[-1]

    return ResumeResponse(
        id=resume.id,
        user_id=resume.user_id,
        title=resume.title,
        current_version_id=resume.current_version_id,
        latest_version_number=latest_version.version_number if latest_version else None,
        original_filename=latest_version.original_filename if latest_version else None,
        created_at=resume.created_at,
        updated_at=resume.updated_at,
        versions=(
            [ResumeVersionResponse.model_validate(v) for v in ordered_versions]
            if include_versions
            else None
        ),
    )


class ResumeService:
    """Business logic for uploading, versioning, inspecting, and deleting resumes."""

    @staticmethod
    def _get_owned_resume(
        db: Session,
        user: User,
        resume_id: str,
        load_versions: bool = True,
    ) -> Resume:
        query = db.query(Resume)
        if load_versions:
            query = query.options(selectinload(Resume.versions))
        resume = query.filter(Resume.id == resume_id).first()
        if resume is None:
            raise NotFoundError(f"Resume '{resume_id}' was not found.")
        if resume.user_id != user.id and user.role != UserRole.ADMIN.value:
            raise AuthorizationError("You do not have permission to access this resume.")
        return resume

    @staticmethod
    def upload_resume(
        db: Session,
        user: User,
        file_bytes: bytes,
        filename: str,
        content_type: str | None = None,
        title: str | None = None,
        storage: FileStorageProvider | None = None,
    ) -> ResumeResponse:
        parser = ResumeParserService()
        ext = parser.validate_upload(file_bytes, filename, content_type=content_type)
        parsed = parser.parse_bytes(file_bytes, filename, content_type=content_type)

        storage_provider = storage or get_storage_provider()
        resume_id = str(uuid.uuid4())
        clean_filename = Path((filename or "resume" + ext).replace("\\", "/")).name
        resolved_title = (title or "").strip() or Path(clean_filename).stem or clean_filename
        resolved_mime = _resolve_mime_type(ext, content_type)
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        object_name = f"v1_{uuid.uuid4().hex}{ext}"
        storage_path = build_storage_path(user.id, resume_id, object_name)
        saved_path = storage_provider.save_file(
            storage_path, file_bytes, content_type=resolved_mime
        )

        try:
            resume = Resume(
                id=resume_id,
                user_id=user.id,
                title=resolved_title[:255],
            )
            db.add(resume)
            db.flush()

            version = ResumeVersion(
                resume_id=resume.id,
                version_number=1,
                original_filename=clean_filename[:255],
                mime_type=resolved_mime,
                file_size_bytes=len(file_bytes),
                storage_path=saved_path,
                file_hash=file_hash,
                raw_text=parsed.raw_text,
                parsed_json=_build_parsed_json(parsed),
                parse_warnings=parsed.parse_warnings,
            )
            db.add(version)
            db.flush()

            resume.current_version_id = version.id
            db.commit()
            db.refresh(resume)
        except Exception:
            db.rollback()
            try:
                storage_provider.delete_file(saved_path)
            except (OSError, httpx.HTTPError, ValueError) as cleanup_exc:
                logger.warning("Failed to clean up uploaded file %s: %s", saved_path, cleanup_exc)
            raise

        loaded = ResumeService._get_owned_resume(db, user, resume.id, load_versions=True)
        return _to_resume_response(loaded, include_versions=True)

    @staticmethod
    def add_version(
        db: Session,
        user: User,
        resume_id: str,
        file_bytes: bytes,
        filename: str,
        content_type: str | None = None,
        storage: FileStorageProvider | None = None,
    ) -> ResumeVersionResponse:
        resume = ResumeService._get_owned_resume(db, user, resume_id, load_versions=False)

        parser = ResumeParserService()
        ext = parser.validate_upload(file_bytes, filename, content_type=content_type)
        parsed = parser.parse_bytes(file_bytes, filename, content_type=content_type)

        max_ver = (
            db.query(func.max(ResumeVersion.version_number))
            .filter(ResumeVersion.resume_id == resume.id)
            .scalar()
        ) or 0
        next_version = int(max_ver) + 1

        storage_provider = storage or get_storage_provider()
        clean_filename = Path((filename or "resume" + ext).replace("\\", "/")).name
        resolved_mime = _resolve_mime_type(ext, content_type)
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        object_name = f"v{next_version}_{uuid.uuid4().hex}{ext}"
        storage_path = build_storage_path(resume.user_id, resume.id, object_name)
        saved_path = storage_provider.save_file(
            storage_path, file_bytes, content_type=resolved_mime
        )

        try:
            version = ResumeVersion(
                resume_id=resume.id,
                version_number=next_version,
                original_filename=clean_filename[:255],
                mime_type=resolved_mime,
                file_size_bytes=len(file_bytes),
                storage_path=saved_path,
                file_hash=file_hash,
                raw_text=parsed.raw_text,
                parsed_json=_build_parsed_json(parsed),
                parse_warnings=parsed.parse_warnings,
            )
            db.add(version)
            db.flush()

            resume.current_version_id = version.id
            db.add(resume)
            db.commit()
            db.refresh(version)
        except Exception:
            db.rollback()
            try:
                storage_provider.delete_file(saved_path)
            except (OSError, httpx.HTTPError, ValueError) as cleanup_exc:
                logger.warning("Failed to clean up version file %s: %s", saved_path, cleanup_exc)
            raise

        return ResumeVersionResponse.model_validate(version)

    @staticmethod
    def list_resumes(db: Session, user: User) -> list[ResumeResponse]:
        resumes = (
            db.query(Resume)
            .options(selectinload(Resume.versions))
            .filter(Resume.user_id == user.id)
            .order_by(Resume.updated_at.desc(), Resume.created_at.desc())
            .all()
        )
        return [_to_resume_response(r, include_versions=False) for r in resumes]

    @staticmethod
    def get_resume(db: Session, user: User, resume_id: str) -> ResumeResponse:
        resume = ResumeService._get_owned_resume(db, user, resume_id, load_versions=True)
        return _to_resume_response(resume, include_versions=True)

    @staticmethod
    def list_versions(
        db: Session,
        user: User,
        resume_id: str,
    ) -> list[ResumeVersionResponse]:
        ResumeService._get_owned_resume(db, user, resume_id, load_versions=False)
        versions = (
            db.query(ResumeVersion)
            .filter(ResumeVersion.resume_id == resume_id)
            .order_by(ResumeVersion.version_number.asc())
            .all()
        )
        return [ResumeVersionResponse.model_validate(v) for v in versions]

    @staticmethod
    def get_version(
        db: Session,
        user: User,
        resume_id: str,
        version_id: str,
    ) -> ResumeVersionResponse:
        ResumeService._get_owned_resume(db, user, resume_id, load_versions=False)
        version = (
            db.query(ResumeVersion)
            .filter(ResumeVersion.id == version_id, ResumeVersion.resume_id == resume_id)
            .first()
        )
        if version is None:
            raise NotFoundError(f"Resume version '{version_id}' was not found.")
        return ResumeVersionResponse.model_validate(version)

    @staticmethod
    def delete_resume(
        db: Session,
        user: User,
        resume_id: str,
        storage: FileStorageProvider | None = None,
    ) -> None:
        resume = ResumeService._get_owned_resume(db, user, resume_id, load_versions=True)
        owner_id = resume.user_id
        storage_provider = storage or get_storage_provider()

        db.delete(resume)
        db.commit()

        prefix = f"{owner_id}/{resume_id}"
        try:
            storage_provider.delete_prefix(prefix)
        except (OSError, httpx.HTTPError, ValueError) as exc:
            logger.warning("Failed to delete storage prefix %s: %s", prefix, exc)
