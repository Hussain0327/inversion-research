"""Celery tasks for scorecard, contradiction, and bridge computations."""

from datetime import UTC, datetime
from uuid import UUID

from src.database import get_sync_session
from src.jobs.celery_app import celery_app
from src.models.enums import JobStatus
from src.models.job import Job
from src.utils.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(
    name="src.jobs.engine_tasks.recompute_scorecard", bind=True, max_retries=3
)
def recompute_scorecard(self, job_id: str, company_id: str) -> dict:
    """Recomputes the thesis-fit scorecard for a company.

    Args:
        job_id: UUID string of the tracking job.
        company_id: UUID string of the company.

    Returns:
        Dict with status, company_id, and overall_score.
    """
    job = None
    company_uuid = UUID(company_id)
    with get_sync_session() as session:
        try:
            job = session.get(Job, job_id)
            if job is None:
                logger.error("Job not found", job_id=job_id)
                return {"status": "error", "message": "Job not found"}

            job.status = JobStatus.RUNNING
            job.started_at = datetime.now(UTC)
            job.attempts += 1
            session.commit()

            from src.engine.screener import ThesisScreener

            screener = ThesisScreener()
            run = screener.compute_scorecard(session, company_uuid)
            session.commit()

            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now(UTC)
            session.commit()

            logger.info(
                "Scorecard recomputed",
                company_id=company_id,
                overall_score=run.overall_score,
            )
            return {
                "status": "completed",
                "company_id": company_id,
                "overall_score": run.overall_score,
            }

        except Exception as exc:
            session.rollback()
            if job is not None:
                if self.request.retries < self.max_retries:
                    job.status = JobStatus.RETRYING
                else:
                    job.status = JobStatus.FAILED
                job.error_message = str(exc)
                session.commit()
            logger.error("Scorecard job failed", company_id=company_id, error=str(exc))
            if self.request.retries < self.max_retries:
                raise self.retry(
                    exc=exc,
                    countdown=60 * (2 ** self.request.retries),
                )
            raise


@celery_app.task(
    name="src.jobs.engine_tasks.run_contradictions", bind=True, max_retries=3
)
def run_contradictions(self, job_id: str, company_id: str) -> dict:
    """Detects contradictions between claims and facts for a company.

    Args:
        job_id: UUID string of the tracking job.
        company_id: UUID string of the company.

    Returns:
        Dict with status, company_id, and contradictions_found count.
    """
    job = None
    company_uuid = UUID(company_id)
    with get_sync_session() as session:
        try:
            job = session.get(Job, job_id)
            if job is None:
                logger.error("Job not found", job_id=job_id)
                return {"status": "error", "message": "Job not found"}

            job.status = JobStatus.RUNNING
            job.started_at = datetime.now(UTC)
            job.attempts += 1
            session.commit()

            from src.engine.contradiction import ContradictionDetector

            detector = ContradictionDetector()
            contradictions = detector.detect_contradictions(session, company_uuid)
            session.commit()

            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now(UTC)
            session.commit()

            logger.info(
                "Contradictions detected",
                company_id=company_id,
                count=len(contradictions),
            )
            return {
                "status": "completed",
                "company_id": company_id,
                "contradictions_found": len(contradictions),
            }

        except Exception as exc:
            session.rollback()
            if job is not None:
                if self.request.retries < self.max_retries:
                    job.status = JobStatus.RETRYING
                else:
                    job.status = JobStatus.FAILED
                job.error_message = str(exc)
                session.commit()
            logger.error(
                "Contradictions job failed", company_id=company_id, error=str(exc)
            )
            if self.request.retries < self.max_retries:
                raise self.retry(
                    exc=exc,
                    countdown=60 * (2 ** self.request.retries),
                )
            raise


@celery_app.task(name="src.jobs.engine_tasks.run_bridge", bind=True, max_retries=3)
def run_bridge(self, job_id: str, company_id: str, scenario_name: str, assumptions: dict) -> dict:
    """Computes an EBITDA bridge scenario for a company.

    Builds BridgeInputs from the assumptions dict and delegates to
    the EbitdaBridgeCalculator.

    Args:
        job_id: UUID string of the tracking job.
        company_id: UUID string of the company.
        scenario_name: Name of the scenario (base, downside, etc.).
        assumptions: Dict of financial assumption parameters.

    Returns:
        Dict with status, company_id, scenario_name, and total_ebitda_impact.
    """
    job = None
    company_uuid = UUID(company_id)
    with get_sync_session() as session:
        try:
            job = session.get(Job, job_id)
            if job is None:
                logger.error("Job not found", job_id=job_id)
                return {"status": "error", "message": "Job not found"}

            job.status = JobStatus.RUNNING
            job.started_at = datetime.now(UTC)
            job.attempts += 1
            session.commit()

            from decimal import Decimal

            from src.engine.bridge import BridgeInputs, EbitdaBridgeCalculator

            # Build inputs from assumptions dict
            inputs = BridgeInputs(
                current_fee_rate=Decimal(str(assumptions.get("current_fee_rate", 0))),
                target_fee_rate=Decimal(str(assumptions.get("target_fee_rate", 0))),
                monthly_volume=Decimal(str(assumptions.get("monthly_volume", 0))),
                daily_settlement_float=Decimal(
                    str(assumptions.get("daily_settlement_float", 0))
                ),
                settlement_days_saved=Decimal(
                    str(assumptions.get("settlement_days_saved", 0))
                ),
                capital_rate=Decimal(str(assumptions.get("capital_rate", "0.05"))),
                current_fx_spread=Decimal(
                    str(assumptions.get("current_fx_spread", 0))
                ),
                target_fx_spread=Decimal(str(assumptions.get("target_fx_spread", 0))),
                monthly_cross_border_volume=Decimal(
                    str(assumptions.get("monthly_cross_border_volume", 0))
                ),
                reconciliation_fte=Decimal(
                    str(assumptions.get("reconciliation_fte", 0))
                ),
                fte_annual_cost=Decimal(
                    str(assumptions.get("fte_annual_cost", "75000"))
                ),
                automation_percentage=Decimal(
                    str(assumptions.get("automation_percentage", 0))
                ),
            )

            calculator = EbitdaBridgeCalculator()
            scenario = calculator.compute_scenario(
                session, company_uuid, scenario_name, inputs
            )
            session.commit()

            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now(UTC)
            session.commit()

            logger.info(
                "Bridge scenario computed",
                company_id=company_id,
                scenario=scenario_name,
                total=str(scenario.total_ebitda_impact),
            )
            return {
                "status": "completed",
                "company_id": company_id,
                "scenario_name": scenario_name,
                "total_ebitda_impact": str(scenario.total_ebitda_impact),
            }

        except Exception as exc:
            session.rollback()
            if job is not None:
                if self.request.retries < self.max_retries:
                    job.status = JobStatus.RETRYING
                else:
                    job.status = JobStatus.FAILED
                job.error_message = str(exc)
                session.commit()
            logger.error(
                "Bridge job failed", company_id=company_id, error=str(exc)
            )
            if self.request.retries < self.max_retries:
                raise self.retry(
                    exc=exc,
                    countdown=60 * (2 ** self.request.retries),
                )
            raise
