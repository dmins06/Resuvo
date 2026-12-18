from datetime import UTC, datetime

import pytest
from app.core.enums import AnalysisStatus, CareerLevel, ScanType
from app.core.errors import InvalidStateTransitionError
from app.infrastructure.database.models import AnalysisSession
from app.modules.analysis.state_machine import AnalysisStateMachine


def _make_session(
    status: AnalysisStatus = AnalysisStatus.PENDING,
    retry_count: int = 0,
    error_message: str | None = None,
) -> AnalysisSession:
    return AnalysisSession(
        id="session-test-1",
        user_id="user-1",
        resume_id="resume-1",
        resume_version_id="version-1",
        scoring_profile_id="profile-1",
        scan_type=ScanType.QUICK_SCAN.value,
        career_level=CareerLevel.JUNIOR.value,
        status=status.value,
        retry_count=retry_count,
        error_message=error_message,
    )


def test_valid_transition_pending_to_processing_to_completed() -> None:
    session = _make_session(AnalysisStatus.PENDING, error_message="stale error")

    AnalysisStateMachine.transition(session, AnalysisStatus.PROCESSING)
    assert session.status == AnalysisStatus.PROCESSING.value
    assert session.started_at is not None
    assert session.completed_at is None
    assert session.error_message is None

    AnalysisStateMachine.transition(session, AnalysisStatus.COMPLETED)
    assert session.status == AnalysisStatus.COMPLETED.value
    assert session.completed_at is not None
    assert session.error_message is None


def test_valid_transition_pending_to_failed() -> None:
    session = _make_session(AnalysisStatus.PENDING)

    AnalysisStateMachine.transition(
        session, AnalysisStatus.FAILED, error_message="  Pre-flight validation failed.  "
    )
    assert session.status == AnalysisStatus.FAILED.value
    assert session.completed_at is not None
    assert session.error_message == "Pre-flight validation failed."


def test_valid_transition_processing_to_failed_with_default_message() -> None:
    session = _make_session(AnalysisStatus.PROCESSING)
    session.started_at = datetime.now(UTC)

    AnalysisStateMachine.transition(session, AnalysisStatus.FAILED)
    assert session.status == AnalysisStatus.FAILED.value
    assert session.completed_at is not None
    assert session.error_message == "Analysis execution failed."


@pytest.mark.parametrize(
    ("initial_status", "target_status"),
    [
        (AnalysisStatus.COMPLETED, AnalysisStatus.PROCESSING),
        (AnalysisStatus.COMPLETED, AnalysisStatus.FAILED),
        (AnalysisStatus.COMPLETED, AnalysisStatus.PENDING),
        (AnalysisStatus.PENDING, AnalysisStatus.COMPLETED),
        (AnalysisStatus.FAILED, AnalysisStatus.COMPLETED),
        (AnalysisStatus.FAILED, AnalysisStatus.PROCESSING),
        (AnalysisStatus.PROCESSING, AnalysisStatus.PENDING),
    ],
)
def test_invalid_state_transitions_raise_error(
    initial_status: AnalysisStatus,
    target_status: AnalysisStatus,
) -> None:
    session = _make_session(initial_status)

    with pytest.raises(InvalidStateTransitionError):
        AnalysisStateMachine.transition(session, target_status)

    assert session.status == initial_status.value


def test_unknown_current_status_raises_invalid_transition() -> None:
    session = _make_session(AnalysisStatus.PENDING)
    session.status = "UNKNOWN_STATUS"

    with pytest.raises(InvalidStateTransitionError):
        AnalysisStateMachine.transition(session, AnalysisStatus.PROCESSING)


def test_retry_policy_can_retry_and_reset_up_to_max_retries() -> None:
    session = _make_session(AnalysisStatus.PENDING)
    assert AnalysisStateMachine.can_retry(session, max_retries=2) is False

    AnalysisStateMachine.transition(session, AnalysisStatus.PROCESSING)
    assert AnalysisStateMachine.can_retry(session, max_retries=2) is False

    AnalysisStateMachine.transition(session, AnalysisStatus.FAILED, error_message="Timeout")
    assert AnalysisStateMachine.can_retry(session, max_retries=2) is True

    # Retry 1 (retry_count: 0 -> 1)
    AnalysisStateMachine.reset_for_retry(session, max_retries=2)
    assert session.status == AnalysisStatus.PENDING.value
    assert session.retry_count == 1
    assert session.error_message is None
    assert session.started_at is None
    assert session.completed_at is None

    # Fail again -> Retry 2 (retry_count: 1 -> 2)
    AnalysisStateMachine.transition(session, AnalysisStatus.PROCESSING)
    AnalysisStateMachine.transition(session, AnalysisStatus.FAILED, error_message="Rate limited")
    assert AnalysisStateMachine.can_retry(session, max_retries=2) is True

    AnalysisStateMachine.reset_for_retry(session, max_retries=2)
    assert session.status == AnalysisStatus.PENDING.value
    assert session.retry_count == 2

    # Fail a third time -> retries exhausted
    AnalysisStateMachine.transition(session, AnalysisStatus.PROCESSING)
    AnalysisStateMachine.transition(session, AnalysisStatus.FAILED, error_message="Exhausted")
    assert AnalysisStateMachine.can_retry(session, max_retries=2) is False

    with pytest.raises(InvalidStateTransitionError):
        AnalysisStateMachine.reset_for_retry(session, max_retries=2)


@pytest.mark.parametrize(
    "non_failed_status",
    [AnalysisStatus.PENDING, AnalysisStatus.PROCESSING, AnalysisStatus.COMPLETED],
)
def test_reset_for_retry_rejects_non_failed_sessions(non_failed_status: AnalysisStatus) -> None:
    session = _make_session(non_failed_status)

    with pytest.raises(InvalidStateTransitionError):
        AnalysisStateMachine.reset_for_retry(session, max_retries=2)
