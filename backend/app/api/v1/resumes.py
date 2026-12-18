from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.resumes.schemas import ResumeResponse, ResumeVersionResponse
from app.modules.resumes.service import ResumeService

router = APIRouter(tags=["Resumes"])


@router.post("", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str | None, Form()] = None,
) -> ResumeResponse:
    """Upload a PDF or DOCX resume and create version 1."""
    file_bytes = await file.read()
    return ResumeService.upload_resume(
        db=db,
        user=current_user,
        file_bytes=file_bytes,
        filename=file.filename or "resume.pdf",
        content_type=file.content_type,
        title=title,
    )


@router.get("", response_model=list[ResumeResponse])
def list_resumes(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ResumeResponse]:
    """List resumes owned by the authenticated user."""
    return ResumeService.list_resumes(db, current_user)


@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeResponse:
    """Retrieve a single resume and all of its versions."""
    return ResumeService.get_resume(db, current_user, resume_id)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Delete a resume, its versions, and stored files."""
    ResumeService.delete_resume(db, current_user, resume_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{resume_id}/versions",
    response_model=ResumeVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_resume_version(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
) -> ResumeVersionResponse:
    """Upload a new version for an existing resume."""
    file_bytes = await file.read()
    return ResumeService.add_version(
        db=db,
        user=current_user,
        resume_id=resume_id,
        file_bytes=file_bytes,
        filename=file.filename or "resume.pdf",
        content_type=file.content_type,
    )


@router.get("/{resume_id}/versions", response_model=list[ResumeVersionResponse])
def list_resume_versions(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ResumeVersionResponse]:
    """List ordered versions of a resume."""
    return ResumeService.list_versions(db, current_user, resume_id)


@router.get("/{resume_id}/versions/{version_id}", response_model=ResumeVersionResponse)
def get_resume_version(
    resume_id: str,
    version_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersionResponse:
    """Retrieve a specific resume version."""
    return ResumeService.get_version(db, current_user, resume_id, version_id)
