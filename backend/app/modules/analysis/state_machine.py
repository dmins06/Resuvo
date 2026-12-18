from datetime import UTC, datetime
from typing import ClassVar

from app.core.enums import AnalysisStatus
from app.core.errors import InvalidStateTransitionError
from app.infrastructure.database.models import AnalysisSession


class AnalysisStateMachine:
    """Enforces valid lifecycle transitions and retry policy for AnalysisSession."""

    VALID_TRANSITIONS: ClassVar[dict[AnalysisStatus, frozenset[AnalysisStatus]]] = {
        AnalysisStatus.PENDING: frozenset({AnalysisStatus.PROCESSING, AnalysisStatus.FAILED}),
        AnalysisStatus.PROCESSING: frozenset({AnalysisStatus.COMPLETED, AnalysisStatus.FAILED}),
        AnalysisStatus.COMPLETED: frozenset(),
        AnalysisStatus.FAILED: frozenset(),
    }

    @classmethod
    def transition(
        cls,
        session: AnalysisSession,
        target: AnalysisStatus,
        error_message: str | None = None,
    ) -> AnalysisSession:
        """Transition session to `target` status, raising InvalidStateTransitionError if illegal."""
        try:
            current = AnalysisStatus(session.status)
        except ValueError as exc:
            raise InvalidStateTransitionError(
                f"Unknown current analysis status '{session.status}'."
            ) from exc

        allowed = cls.VALID_TRANSITIONS.get(current, set())
        if target not in allowed:
            raise InvalidStateTransitionError(
                f"Invalid analysis state transition from '{current.value}' to '{target.value}'."
            )

        now = datetime.now(UTC)
        session.status = target.value

        if target == AnalysisStatus.PROCESSING:
            if session.started_at is None:
                session.started_at = now
            session.error_message = None
        elif target == AnalysisStatus.COMPLETED:
            session.completed_at = now
            session.error_message = None
        elif target == AnalysisStatus.FAILED:
            session.completed_at = now
            session.error_message = (error_message or "Analysis execution failed.").strip()

        return session

    @classmethod
    def can_retry(cls, session: AnalysisSession, max_retries: int = 2) -> bool:
        """Return True when a FAILED session has remaining retry budget."""
        current_retries = int(session.retry_count or 0)
        return (
            session.status == AnalysisStatus.FAILED.value
            and current_retries < max_retries
        )

    @classmethod
    def reset_for_retry(
        cls,
        session: AnalysisSession,
        max_retries: int = 2,
    ) -> AnalysisSession:
        """Documented retry transition: FAILED -> PENDING when retry_count < max_retries."""
        if session.status != AnalysisStatus.FAILED.value:
            raise InvalidStateTransitionError(
                f"Only FAILED sessions can be retried (current status: '{session.status}')."
            )
        current_retries = int(session.retry_count or 0)
        if current_retries >= max_retries:
            raise InvalidStateTransitionError(
                f"Maximum retry count ({max_retries}) reached for session '{session.id}'."
            )

        session.retry_count = current_retries + 1
        session.status = AnalysisStatus.PENDING.value
        session.error_message = None
        session.started_at = None
        session.completed_at = None
        return session
