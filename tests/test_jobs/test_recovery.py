import uuid
from datetime import UTC, datetime, timedelta

import pytest

from src.jobs.recovery import recover_stuck_jobs
from src.models.enums import JobStatus, JobType
from src.models.job import Job


@pytest.mark.asyncio(loop_scope="session")
async def test_recover_stuck_jobs_resets_old_running_jobs(sync_session):
    old_job = Job(
        job_type=JobType.PARSE_DOCUMENT,
        target_id=uuid.uuid4(),
        status=JobStatus.RUNNING,
        started_at=datetime.now(UTC) - timedelta(minutes=31),
    )
    recent_job = Job(
        job_type=JobType.EXTRACT_DOCUMENT,
        target_id=uuid.uuid4(),
        status=JobStatus.RUNNING,
        started_at=datetime.now(UTC) - timedelta(minutes=5),
    )
    sync_session.add_all([old_job, recent_job])
    sync_session.commit()

    recovered = recover_stuck_jobs(sync_session, stuck_threshold_minutes=30)
    sync_session.refresh(old_job)
    sync_session.refresh(recent_job)

    assert recovered == 1
    assert old_job.status == JobStatus.FAILED
    assert "stuck" in old_job.error_message.lower()
    assert recent_job.status == JobStatus.RUNNING
