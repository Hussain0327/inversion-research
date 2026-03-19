"""Deterministic thesis-fit scoring engine."""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.enums import ExtractionKind
from src.models.extraction import Extraction
from src.models.scorecard import ScorecardResult, ScorecardRun
from src.models.scorecard_evidence import ScorecardEvidence
from src.utils.logging import get_logger

logger = get_logger(__name__)

# Default weights per README spec
DEFAULT_WEIGHTS: dict[str, float] = {
    "finance_cost_intensity": 0.20,
    "cross_border_exposure": 0.15,
    "processor_concentration": 0.10,
    "settlement_lag": 0.15,
    "reconciliation_burden": 0.15,
    "erp_data_readiness": 0.10,
}

# Fields used by each criterion
CRITERION_FIELDS: dict[str, list[str]] = {
    "finance_cost_intensity": ["effective_fee_rate", "annual_revenue", "monthly_processing_volume"],
    "cross_border_exposure": ["cross_border_percentage", "cross_border_volume"],
    "processor_concentration": ["processor_name", "monthly_volume"],
    "settlement_lag": ["settlement_days", "settlement_lag_days"],
    "reconciliation_burden": ["erp_system_name", "data_export_readiness"],
    "erp_data_readiness": [
        "integration_api_available",
        "data_export_readiness",
        "erp_system_name",
    ],
}


@dataclass
class ScreenerConfig:
    fee_rate_ceiling: float = 0.05
    cross_border_ceiling: float = 0.50
    settlement_days_ceiling: float = 7.0


def _safe_get_value(field_value, default=None):
    """Extracts a scalar value from a field that may be wrapped in a dict.

    Args:
        field_value: Raw field value, possibly ``{"value": x}``.
        default: Fallback if the value is None.

    Returns:
        The unwrapped scalar value or default.
    """
    if isinstance(field_value, dict):
        return field_value.get("value", default)
    if field_value is None:
        return default
    return field_value


class ThesisScreener:
    """Deterministic thesis-fit scorer. No LLM in the loop."""

    def __init__(
        self,
        weights: dict[str, float] | None = None,
        config: ScreenerConfig | None = None,
    ):
        self.weights = weights or DEFAULT_WEIGHTS.copy()
        self.config = config or ScreenerConfig()

    def compute_scorecard(
        self, session: Session, company_id: uuid.UUID
    ) -> ScorecardRun:
        """Compute a full scorecard for a company based on its extractions."""
        # Load all extractions for the company
        extractions = list(
            session.execute(
                select(Extraction).where(Extraction.company_id == company_id)
            )
            .scalars()
            .all()
        )

        # Index extractions by field_name
        by_field: dict[str, list[Extraction]] = {}
        for ext in extractions:
            by_field.setdefault(ext.field_name, []).append(ext)

        # Score each criterion
        scores: dict[str, tuple[float | None, list[uuid.UUID]]] = {}
        scoring_funcs = {
            "finance_cost_intensity": self._score_finance_cost_intensity,
            "cross_border_exposure": self._score_cross_border_exposure,
            "processor_concentration": self._score_processor_concentration,
            "settlement_lag": self._score_settlement_lag,
            "reconciliation_burden": self._score_reconciliation_burden,
            "erp_data_readiness": self._score_erp_data_readiness,
        }

        for criterion, func in scoring_funcs.items():
            score, evidence_ids = func(by_field)
            scores[criterion] = (score, evidence_ids)

        # Redistribute weights for criteria with no data
        active_weights = {
            c: w for c, w in self.weights.items() if scores.get(c, (None, []))[0] is not None
        }
        if active_weights:
            total_active = sum(active_weights.values())
            normalized_weights = {c: w / total_active for c, w in active_weights.items()}
        else:
            normalized_weights = {}

        # Compute overall score
        overall = 0.0
        for criterion, norm_weight in normalized_weights.items():
            score_val = scores[criterion][0]
            if score_val is not None:
                overall += score_val * norm_weight

        # Build weights_used snapshot
        weights_snapshot = {}
        for criterion in self.weights:
            weights_snapshot[criterion] = {
                "original": self.weights[criterion],
                "effective": normalized_weights.get(criterion, 0.0),
            }

        # Create ScorecardRun
        run = ScorecardRun(
            company_id=company_id,
            overall_score=round(overall, 4),
            weights_used=weights_snapshot,
        )
        session.add(run)
        session.flush()

        # Create ScorecardResult + ScorecardEvidence
        for criterion in self.weights:
            score_val, evidence_ids = scores.get(criterion, (None, []))
            result = ScorecardResult(
                run_id=run.id,
                company_id=company_id,
                criterion=criterion,
                score=round(score_val, 4) if score_val is not None else None,
                weight=normalized_weights.get(criterion, 0.0),
            )
            session.add(result)
            session.flush()

            for eid in evidence_ids:
                ev = ScorecardEvidence(
                    scorecard_result_id=result.id,
                    extraction_id=eid,
                )
                session.add(ev)

        session.flush()
        logger.info(
            "Scorecard computed",
            company_id=str(company_id),
            overall_score=run.overall_score,
            criteria_scored=len(normalized_weights),
        )
        return run

    def _score_finance_cost_intensity(
        self, by_field: dict[str, list[Extraction]]
    ) -> tuple[float | None, list[uuid.UUID]]:
        """Score based on payment/finance costs as % of revenue.

        Higher fee rates = higher thesis fit (more room for improvement).

        Returns:
            A tuple of (score, evidence_extraction_ids) or (None, []) if no data.
        """
        fee_exts = by_field.get("effective_fee_rate", [])
        if not fee_exts:
            return None, []

        evidence_ids = [e.id for e in fee_exts]
        # Use fact extractions preferentially
        facts = [e for e in fee_exts if e.extraction_kind == ExtractionKind.FACT]
        source = facts if facts else fee_exts

        fee_rate = _safe_get_value(source[0].field_value, 0)
        if not isinstance(fee_rate, (int, float)) or fee_rate <= 0:
            return None, evidence_ids

        # Normalize: 0% = 0, 5%+ = 1.0
        score = min(fee_rate / self.config.fee_rate_ceiling, 1.0)
        return score, evidence_ids

    def _score_cross_border_exposure(
        self, by_field: dict[str, list[Extraction]]
    ) -> tuple[float | None, list[uuid.UUID]]:
        """Higher cross-border % = higher thesis fit.

        Returns:
            A tuple of (score, evidence_extraction_ids) or (None, []) if no data.
        """
        exts = by_field.get("cross_border_percentage", [])
        if not exts:
            return None, []

        evidence_ids = [e.id for e in exts]
        value = _safe_get_value(exts[0].field_value, 0)
        if not isinstance(value, (int, float)):
            return None, evidence_ids

        # Normalize: 0% = 0, 50%+ = 1.0
        score = min(value / self.config.cross_border_ceiling, 1.0)
        return score, evidence_ids

    def _score_processor_concentration(
        self, by_field: dict[str, list[Extraction]]
    ) -> tuple[float | None, list[uuid.UUID]]:
        """Single processor dependency = higher thesis fit (renegotiation leverage).

        Returns:
            A tuple of (score, evidence_extraction_ids) or (None, []) if no data.
        """
        name_exts = by_field.get("processor_name", [])
        if not name_exts:
            return None, []

        evidence_ids = [e.id for e in name_exts]
        # Count distinct processor names
        unique_names = {
            _safe_get_value(e.field_value, "")
            for e in name_exts
            if _safe_get_value(e.field_value)
        }
        if not unique_names:
            return None, evidence_ids

        # 1 processor = 1.0 (concentrated), many = lower score
        score = 1.0 / len(unique_names)
        return score, evidence_ids

    def _score_settlement_lag(
        self, by_field: dict[str, list[Extraction]]
    ) -> tuple[float | None, list[uuid.UUID]]:
        """Longer settlement days = higher thesis fit (more room for improvement).

        Returns:
            A tuple of (score, evidence_extraction_ids) or (None, []) if no data.
        """
        exts = by_field.get("settlement_days", []) + by_field.get("settlement_lag_days", [])
        if not exts:
            return None, []

        evidence_ids = [e.id for e in exts]
        days = _safe_get_value(exts[0].field_value, 0)
        if not isinstance(days, (int, float)) or days <= 0:
            return None, evidence_ids

        # Normalize: 0 days = 0, 7+ days = 1.0
        score = min(days / self.config.settlement_days_ceiling, 1.0)
        return score, evidence_ids

    def _score_reconciliation_burden(
        self, by_field: dict[str, list[Extraction]]
    ) -> tuple[float | None, list[uuid.UUID]]:
        """Higher manual reconciliation burden = higher thesis fit.

        Returns:
            A tuple of (score, evidence_extraction_ids) or (None, []) if no data.
        """
        exts = by_field.get("data_export_readiness", [])
        if not exts:
            return None, []

        evidence_ids = [e.id for e in exts]
        readiness = str(_safe_get_value(exts[0].field_value, "")).lower()

        # Score inversely: poor readiness = high burden = high thesis fit
        readiness_scores = {
            "poor": 1.0,
            "low": 0.8,
            "medium": 0.5,
            "moderate": 0.5,
            "high": 0.2,
            "excellent": 0.0,
        }
        score = readiness_scores.get(readiness)
        if score is None:
            return 0.5, evidence_ids  # default for unknown values
        return score, evidence_ids

    def _score_erp_data_readiness(
        self, by_field: dict[str, list[Extraction]]
    ) -> tuple[float | None, list[uuid.UUID]]:
        """Better ERP integration = higher thesis fit (easier to implement).

        Returns:
            A tuple of (score, evidence_extraction_ids) or (None, []) if no data.
        """
        api_exts = by_field.get("integration_api_available", [])
        name_exts = by_field.get("erp_system_name", [])

        all_exts = api_exts + name_exts
        if not all_exts:
            return None, []

        evidence_ids = [e.id for e in all_exts]
        score = 0.5  # base score for having any ERP info

        if api_exts:
            has_api = _safe_get_value(api_exts[0].field_value, False)
            score = 0.8 if has_api else 0.3

        return score, evidence_ids
