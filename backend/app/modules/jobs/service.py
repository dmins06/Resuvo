from sqlalchemy.orm import Session

from app.core.enums import UserRole
from app.core.errors import AuthorizationError, NotFoundError
from app.infrastructure.database.models import JobDescription, User
from app.modules.jobs.schemas import JobCreateRequest, JobDescriptionResponse
from app.modules.parsing.parser import JobDescriptionParser


class JobService:
    """Business logic for creating, inspecting, and deleting job descriptions."""

    @staticmethod
    def _get_owned_job(db: Session, user: User, job_id: str) -> JobDescription:
        job = db.query(JobDescription).filter(JobDescription.id == job_id).first()
        if job is None:
            raise NotFoundError(f"Job description '{job_id}' was not found.")
        if job.user_id != user.id and user.role != UserRole.ADMIN.value:
            raise AuthorizationError("You do not have permission to access this job description.")
        return job

    @staticmethod
    def create_job(
        db: Session,
        user: User,
        payload: JobCreateRequest,
    ) -> JobDescriptionResponse:
        parser = JobDescriptionParser()
        parsed = parser.parse(payload.raw_text, title=payload.title)
        parsed_dict = parsed.model_dump()
        parsed_dict["extracted_skills"] = list(parsed.all_skills)

        job = JobDescription(
            user_id=user.id,
            title=parsed.title or payload.title,
            company=payload.company,
            raw_text=parsed.raw_text or payload.raw_text,
            career_level=payload.career_level.value,
            parsed_json=parsed_dict,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return JobDescriptionResponse.model_validate(job)

    @staticmethod
    def list_jobs(db: Session, user: User) -> list[JobDescriptionResponse]:
        jobs = (
            db.query(JobDescription)
            .filter(JobDescription.user_id == user.id)
            .order_by(JobDescription.created_at.desc())
            .all()
        )
        return [JobDescriptionResponse.model_validate(j) for j in jobs]

    @staticmethod
    def get_job(db: Session, user: User, job_id: str) -> JobDescriptionResponse:
        job = JobService._get_owned_job(db, user, job_id)
        return JobDescriptionResponse.model_validate(job)

    @staticmethod
    def delete_job(db: Session, user: User, job_id: str) -> None:
        job = JobService._get_owned_job(db, user, job_id)
        db.delete(job)
        db.commit()
