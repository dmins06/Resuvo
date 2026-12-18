from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.jobs.schemas import JobCreateRequest, JobDescriptionResponse
from app.modules.jobs.service import JobService

router = APIRouter(tags=["Job Descriptions"])


@router.post("", response_model=JobDescriptionResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobDescriptionResponse:
    """Create and parse a target job description."""
    return JobService.create_job(db, current_user, payload)


@router.get("", response_model=list[JobDescriptionResponse])
def list_jobs(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[JobDescriptionResponse]:
    """List job descriptions created by the authenticated user."""
    return JobService.list_jobs(db, current_user)


@router.get("/{job_id}", response_model=JobDescriptionResponse)
def get_job(
    job_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobDescriptionResponse:
    """Retrieve a single job description owned by the user."""
    return JobService.get_job(db, current_user, job_id)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Delete a job description owned by the user."""
    JobService.delete_job(db, current_user, job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
