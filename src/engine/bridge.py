"""EBITDA bridge financial model calculator."""

import uuid
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy.orm import Session

from src.models.bridge import BridgeScenario
from src.models.bridge_evidence import BridgeScenarioEvidence
from src.models.enums import BridgeReviewStatus, ScenarioName
from src.utils.logging import get_logger

logger = get_logger(__name__)

SCENARIO_MULTIPLIERS: dict[str, Decimal] = {
    ScenarioName.BASE: Decimal("1.0"),
    ScenarioName.DOWNSIDE: Decimal("0.5"),
    ScenarioName.PARTIAL_ADOPTION: Decimal("0.7"),
}


@dataclass
class BridgeInputs:
    """All inputs for an EBITDA bridge calculation."""

    # Fee compression
    current_fee_rate: Decimal = Decimal("0")
    target_fee_rate: Decimal = Decimal("0")
    monthly_volume: Decimal = Decimal("0")

    # Settlement reduction
    daily_settlement_float: Decimal = Decimal("0")
    settlement_days_saved: Decimal = Decimal("0")
    capital_rate: Decimal = Decimal("0.05")  # annual cost of capital

    # FX spread
    current_fx_spread: Decimal = Decimal("0")
    target_fx_spread: Decimal = Decimal("0")
    monthly_cross_border_volume: Decimal = Decimal("0")

    # Manual close
    reconciliation_fte: Decimal = Decimal("0")
    fte_annual_cost: Decimal = Decimal("75000")
    automation_percentage: Decimal = Decimal("0")

    # Evidence linkage: field_name -> list of extraction IDs
    evidence: dict[str, list[uuid.UUID]] = field(default_factory=dict)


class EbitdaBridgeCalculator:
    """Parameterized financial model for EBITDA bridge scenarios."""

    def calculate_fee_compression(
        self, inputs: BridgeInputs, multiplier: Decimal
    ) -> Decimal:
        """Calculates annual savings from fee rate reduction.

        Args:
            inputs: Bridge calculation inputs.
            multiplier: Scenario multiplier (1.0 for base case).

        Returns:
            Annual fee compression savings as a Decimal.
        """
        fee_diff = inputs.current_fee_rate - inputs.target_fee_rate
        if fee_diff <= 0:
            return Decimal("0")
        return (fee_diff * inputs.monthly_volume * 12 * multiplier).quantize(
            Decimal("0.01")
        )

    def calculate_settlement_reduction(
        self, inputs: BridgeInputs, multiplier: Decimal
    ) -> Decimal:
        """Calculates savings from reducing settlement float.

        Args:
            inputs: Bridge calculation inputs.
            multiplier: Scenario multiplier.

        Returns:
            Settlement reduction savings as a Decimal.
        """
        return (
            inputs.daily_settlement_float
            * inputs.settlement_days_saved
            * (inputs.capital_rate / 365)
            * multiplier
        ).quantize(Decimal("0.01"))

    def calculate_fx_spread_savings(
        self, inputs: BridgeInputs, multiplier: Decimal
    ) -> Decimal:
        """Calculates annual savings from FX spread reduction.

        Args:
            inputs: Bridge calculation inputs.
            multiplier: Scenario multiplier.

        Returns:
            FX spread savings as a Decimal.
        """
        spread_diff = inputs.current_fx_spread - inputs.target_fx_spread
        if spread_diff <= 0:
            return Decimal("0")
        return (
            spread_diff * inputs.monthly_cross_border_volume * 12 * multiplier
        ).quantize(Decimal("0.01"))

    def calculate_manual_close_reduction(
        self, inputs: BridgeInputs, multiplier: Decimal
    ) -> Decimal:
        """Calculates savings from automating manual reconciliation.

        Args:
            inputs: Bridge calculation inputs.
            multiplier: Scenario multiplier.

        Returns:
            Manual close reduction savings as a Decimal.
        """
        return (
            inputs.reconciliation_fte
            * inputs.fte_annual_cost
            * inputs.automation_percentage
            * multiplier
        ).quantize(Decimal("0.01"))

    def calculate_working_capital_release(
        self, inputs: BridgeInputs, multiplier: Decimal
    ) -> Decimal:
        """Calculates one-time working capital released from faster settlement.

        Args:
            inputs: Bridge calculation inputs.
            multiplier: Scenario multiplier.

        Returns:
            Working capital release as a Decimal.
        """
        return (
            inputs.daily_settlement_float * inputs.settlement_days_saved * multiplier
        ).quantize(Decimal("0.01"))

    def compute_scenario(
        self,
        session: Session,
        company_id: uuid.UUID,
        scenario_name: str,
        inputs: BridgeInputs,
    ) -> BridgeScenario:
        """Computes and persists a full bridge scenario with evidence links.

        Runs all five bridge calculations, sums recurring and total impacts,
        and creates evidence links from extraction IDs.

        Args:
            session: Sync database session.
            company_id: UUID of the company.
            scenario_name: Name of the scenario (base, downside, etc.).
            inputs: Bridge calculation inputs with evidence mappings.

        Returns:
            The persisted bridge scenario record.
        """
        multiplier = SCENARIO_MULTIPLIERS.get(scenario_name)
        if multiplier is None:
            raise ValueError(
                f"Unknown scenario: {scenario_name}. "
                f"Valid: {list(SCENARIO_MULTIPLIERS.keys())}"
            )

        fee = self.calculate_fee_compression(inputs, multiplier)
        settlement = self.calculate_settlement_reduction(inputs, multiplier)
        fx = self.calculate_fx_spread_savings(inputs, multiplier)
        manual = self.calculate_manual_close_reduction(inputs, multiplier)
        working_capital = self.calculate_working_capital_release(inputs, multiplier)

        recurring = fee + settlement + fx + manual
        total = recurring + working_capital

        scenario = BridgeScenario(
            company_id=company_id,
            scenario_name=scenario_name,
            assumptions=self._inputs_to_dict(inputs),
            fee_compression=fee,
            settlement_reduction=settlement,
            fx_spread_savings=fx,
            manual_close_reduction=manual,
            working_capital_release=working_capital,
            recurring_ebitda_impact=recurring,
            total_ebitda_impact=total,
            review_status=BridgeReviewStatus.DRAFT,
        )
        session.add(scenario)
        session.flush()

        # Create evidence links
        for field_name, extraction_ids in inputs.evidence.items():
            for eid in extraction_ids:
                ev = BridgeScenarioEvidence(
                    bridge_scenario_id=scenario.id,
                    extraction_id=eid,
                    assumption_field=field_name,
                )
                session.add(ev)

        session.flush()
        logger.info(
            "Bridge scenario computed",
            company_id=str(company_id),
            scenario=scenario_name,
            total_ebitda_impact=str(total),
        )
        return scenario

    @staticmethod
    def _inputs_to_dict(inputs: BridgeInputs) -> dict:
        """Serialize bridge inputs for storage."""
        return {
            "current_fee_rate": str(inputs.current_fee_rate),
            "target_fee_rate": str(inputs.target_fee_rate),
            "monthly_volume": str(inputs.monthly_volume),
            "daily_settlement_float": str(inputs.daily_settlement_float),
            "settlement_days_saved": str(inputs.settlement_days_saved),
            "capital_rate": str(inputs.capital_rate),
            "current_fx_spread": str(inputs.current_fx_spread),
            "target_fx_spread": str(inputs.target_fx_spread),
            "monthly_cross_border_volume": str(inputs.monthly_cross_border_volume),
            "reconciliation_fte": str(inputs.reconciliation_fte),
            "fte_annual_cost": str(inputs.fte_annual_cost),
            "automation_percentage": str(inputs.automation_percentage),
        }
