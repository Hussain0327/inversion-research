"""Contradiction detection engine for claim-vs-fact analysis."""

import uuid

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.extraction.schemas import COMPARABLE_FIELDS, FIELD_CONTRADICTION_TYPE
from src.models.contradiction import Contradiction
from src.models.enums import (
    ConsistencyStatus,
    ContradictionReviewStatus,
    ContradictionSeverity,
    ExtractionKind,
)
from src.models.extraction import Extraction
from src.utils.logging import get_logger

logger = get_logger(__name__)

# Financial fields that use percentage-based severity thresholds
FINANCIAL_FIELDS = {
    "annual_revenue",
    "ebitda",
    "monthly_processing_volume",
    "monthly_volume",
    "cross_border_volume",
    "effective_fee_rate",
    "interchange_rate",
    "fx_spread_current",
    "customer_count",
    "revenue_growth_rate",
    "stated_revenue",
    "stated_ebitda",
    "stated_growth_rate",
    "stated_fee_rate",
    "stated_customer_count",
    "stated_processing_volume",
}

RATE_FIELDS = {
    "effective_fee_rate",
    "interchange_rate",
    "fx_spread_current",
    "stated_fee_rate",
    "ebitda_margin",
    "revenue_growth_rate",
    "stated_growth_rate",
    "cross_border_percentage",
}

ABSOLUTE_THRESHOLD = 100.0
RATE_ABSOLUTE_THRESHOLD = 0.001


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


class ContradictionDetector:
    """Detects mismatches between claims and facts in extractions."""

    def detect_contradictions(
        self, session: Session, company_id: uuid.UUID
    ) -> list[Contradiction]:
        """Run contradiction detection for a company.

        Algorithm:
        1. Clear existing contradictions for idempotent re-runs
        2. Load all extractions for the company
        3. Group by field_name
        4. For comparable field pairs, compare claim values against fact values
        5. Create Contradiction records with severity based on % difference
        """
        # Clear old contradictions to prevent accumulation across runs
        session.execute(
            sa.delete(Contradiction).where(Contradiction.company_id == company_id)
        )

        extractions = list(
            session.execute(
                select(Extraction).where(Extraction.company_id == company_id)
            )
            .scalars()
            .all()
        )

        # Index by field_name and kind
        claims_by_field: dict[str, list[Extraction]] = {}
        facts_by_field: dict[str, list[Extraction]] = {}

        for ext in extractions:
            if ext.extraction_kind == ExtractionKind.CLAIM:
                claims_by_field.setdefault(ext.field_name, []).append(ext)
            elif ext.extraction_kind == ExtractionKind.FACT:
                facts_by_field.setdefault(ext.field_name, []).append(ext)

        contradictions: list[Contradiction] = []

        # Compare using COMPARABLE_FIELDS mapping
        for claim_field, fact_field in COMPARABLE_FIELDS:
            claim_exts = claims_by_field.get(claim_field, [])
            fact_exts = facts_by_field.get(fact_field, [])

            for claim_ext in claim_exts:
                for fact_ext in fact_exts:
                    result = self._compare_extractions(
                        claim_ext, fact_ext, claim_field, fact_field
                    )
                    if result is not None:
                        contradiction = Contradiction(
                            company_id=company_id,
                            claim_extraction_id=claim_ext.id,
                            evidence_extraction_id=fact_ext.id,
                            contradiction_type=result["type"],
                            severity=result["severity"],
                            description=result["description"],
                            review_status=ContradictionReviewStatus.PENDING,
                        )
                        session.add(contradiction)
                        contradictions.append(contradiction)

                        # Update extraction consistency status
                        claim_ext.cross_source_consistency = ConsistencyStatus.INCONSISTENT
                        fact_ext.cross_source_consistency = ConsistencyStatus.INCONSISTENT

        # Also check same-field contradictions (fact vs fact from different sources)
        for field_name, fact_exts in facts_by_field.items():
            if len(fact_exts) < 2:
                continue
            for i in range(len(fact_exts)):
                for j in range(i + 1, len(fact_exts)):
                    if fact_exts[i].chunk_id == fact_exts[j].chunk_id:
                        continue  # Same source, not a contradiction
                    result = self._compare_extractions(
                        fact_exts[i], fact_exts[j], field_name, field_name
                    )
                    if result is not None:
                        contradiction = Contradiction(
                            company_id=company_id,
                            claim_extraction_id=fact_exts[i].id,
                            evidence_extraction_id=fact_exts[j].id,
                            contradiction_type=result["type"],
                            severity=result["severity"],
                            description=result["description"],
                            review_status=ContradictionReviewStatus.PENDING,
                        )
                        session.add(contradiction)
                        contradictions.append(contradiction)

                        fact_exts[i].cross_source_consistency = (
                            ConsistencyStatus.INCONSISTENT
                        )
                        fact_exts[j].cross_source_consistency = (
                            ConsistencyStatus.INCONSISTENT
                        )

        session.flush()
        logger.info(
            "Contradiction detection complete",
            company_id=str(company_id),
            contradictions_found=len(contradictions),
        )
        return contradictions

    def _compare_extractions(
        self,
        ext_a: Extraction,
        ext_b: Extraction,
        field_a: str,
        field_b: str,
    ) -> dict | None:
        """Compare two extractions and return contradiction info if they conflict."""
        val_a = _safe_get_value(ext_a.field_value)
        val_b = _safe_get_value(ext_b.field_value)

        if val_a is None or val_b is None:
            return None

        # Numeric comparison
        if isinstance(val_a, (int, float)) and isinstance(val_b, (int, float)):
            return self._compare_numeric(val_a, val_b, field_a, field_b)

        # String comparison — exact match only for now
        if isinstance(val_a, str) and isinstance(val_b, str):
            if val_a.lower().strip() != val_b.lower().strip():
                contra_type = FIELD_CONTRADICTION_TYPE.get(field_a, "other")
                return {
                    "type": contra_type,
                    "severity": ContradictionSeverity.MEDIUM,
                    "description": (
                        f"{field_a} states '{val_a}' but {field_b} shows '{val_b}'"
                    ),
                }

        return None

    def _compare_numeric(
        self,
        val_a: float,
        val_b: float,
        field_a: str,
        field_b: str,
    ) -> dict | None:
        """Compares two numeric values and determines contradiction severity.

        Uses percentage-based thresholds with separate logic for financial
        fields and rate fields.

        Args:
            val_a: First numeric value.
            val_b: Second numeric value.
            field_a: Name of the first field.
            field_b: Name of the second field.

        Returns:
            A dict with type, severity, and description if contradictory,
            or None if the values are within tolerance.
        """
        if val_b == 0 and val_a == 0:
            return None

        abs_diff = abs(val_a - val_b)
        if field_a in RATE_FIELDS or field_b in RATE_FIELDS:
            if abs_diff < RATE_ABSOLUTE_THRESHOLD:
                return None
        elif abs_diff < ABSOLUTE_THRESHOLD:
            return None

        # Calculate percentage difference
        denominator = max(abs(val_a), abs(val_b))
        if denominator == 0:
            return None

        pct_diff = abs(val_a - val_b) / denominator

        if pct_diff < 0.05:
            # Less than 5% difference — not a contradiction
            return None

        # Determine severity based on thresholds
        is_financial = field_a in FINANCIAL_FIELDS or field_b in FINANCIAL_FIELDS
        severity = self._severity_from_pct(pct_diff, is_financial)
        contra_type = FIELD_CONTRADICTION_TYPE.get(field_a, "other")

        return {
            "type": contra_type,
            "severity": severity,
            "description": (
                f"{field_a} value {val_a} differs from {field_b} value {val_b} "
                f"by {pct_diff:.1%}"
            ),
        }

    @staticmethod
    def _severity_from_pct(
        pct_diff: float, is_financial: bool
    ) -> ContradictionSeverity:
        """Map percentage difference to severity.

        >20% financial = critical
        10-20% financial = high
        Non-financial = medium
        Minor = low
        """
        if is_financial:
            if pct_diff > 0.20:
                return ContradictionSeverity.CRITICAL
            elif pct_diff > 0.10:
                return ContradictionSeverity.HIGH
            else:
                return ContradictionSeverity.MEDIUM
        else:
            if pct_diff > 0.20:
                return ContradictionSeverity.HIGH
            else:
                return ContradictionSeverity.LOW
