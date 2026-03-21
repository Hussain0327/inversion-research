from decimal import Decimal

from src.engine.bridge import SCENARIO_MULTIPLIERS, BridgeInputs, EbitdaBridgeCalculator
from src.models.enums import ScenarioName


class TestBridgeCalculator:
    def setup_method(self):
        self.calc = EbitdaBridgeCalculator()
        self.inputs = BridgeInputs(
            current_fee_rate=Decimal("0.029"),
            target_fee_rate=Decimal("0.020"),
            monthly_volume=Decimal("5000000"),
            daily_settlement_float=Decimal("200000"),
            settlement_days_saved=Decimal("3"),
            capital_rate=Decimal("0.05"),
            current_fx_spread=Decimal("0.015"),
            target_fx_spread=Decimal("0.008"),
            monthly_cross_border_volume=Decimal("1000000"),
            reconciliation_fte=Decimal("2"),
            fte_annual_cost=Decimal("75000"),
            automation_percentage=Decimal("0.6"),
        )

    def test_fee_compression_base(self):
        result = self.calc.calculate_fee_compression(self.inputs, Decimal("1.0"))
        # (0.029 - 0.020) * 5_000_000 * 12 * 1.0 = 540,000
        assert result == Decimal("540000.00")

    def test_fee_compression_downside(self):
        result = self.calc.calculate_fee_compression(self.inputs, Decimal("0.5"))
        assert result == Decimal("270000.00")

    def test_fee_compression_zero_when_target_higher(self):
        inputs = BridgeInputs(
            current_fee_rate=Decimal("0.020"),
            target_fee_rate=Decimal("0.029"),
            monthly_volume=Decimal("5000000"),
        )
        result = self.calc.calculate_fee_compression(inputs, Decimal("1.0"))
        assert result == Decimal("0")

    def test_settlement_reduction(self):
        result = self.calc.calculate_settlement_reduction(self.inputs, Decimal("1.0"))
        # 200_000 * 3 * (0.05 / 365) * 1.0 = 82.19 (annualized)
        assert result == Decimal("82.19")

    def test_fx_spread_savings(self):
        result = self.calc.calculate_fx_spread_savings(self.inputs, Decimal("1.0"))
        # (0.015 - 0.008) * 1_000_000 * 12 * 1.0 = 84,000
        assert result == Decimal("84000.00")

    def test_manual_close_reduction(self):
        result = self.calc.calculate_manual_close_reduction(self.inputs, Decimal("1.0"))
        # 2 * 75_000 * 0.6 * 1.0 = 90,000
        assert result == Decimal("90000.00")

    def test_working_capital_release(self):
        result = self.calc.calculate_working_capital_release(self.inputs, Decimal("1.0"))
        # 200_000 * 3 * 1.0 = 600,000
        assert result == Decimal("600000.00")

    def test_total_equals_sum_of_components(self):
        m = Decimal("1.0")
        fee = self.calc.calculate_fee_compression(self.inputs, m)
        settlement = self.calc.calculate_settlement_reduction(self.inputs, m)
        fx = self.calc.calculate_fx_spread_savings(self.inputs, m)
        manual = self.calc.calculate_manual_close_reduction(self.inputs, m)
        wc = self.calc.calculate_working_capital_release(self.inputs, m)
        total = fee + settlement + fx + manual + wc
        assert total == Decimal("1314082.19")

    def test_recurring_vs_total_split(self):
        m = Decimal("1.0")
        fee = self.calc.calculate_fee_compression(self.inputs, m)
        settlement = self.calc.calculate_settlement_reduction(self.inputs, m)
        fx = self.calc.calculate_fx_spread_savings(self.inputs, m)
        manual = self.calc.calculate_manual_close_reduction(self.inputs, m)
        wc = self.calc.calculate_working_capital_release(self.inputs, m)

        recurring = fee + settlement + fx + manual
        total = recurring + wc

        assert recurring == Decimal("714082.19")
        assert total == Decimal("1314082.19")

    def test_scenario_multipliers(self):
        assert SCENARIO_MULTIPLIERS[ScenarioName.BASE] == Decimal("1.0")
        assert SCENARIO_MULTIPLIERS[ScenarioName.DOWNSIDE] == Decimal("0.5")
        assert SCENARIO_MULTIPLIERS[ScenarioName.PARTIAL_ADOPTION] == Decimal("0.7")

    def test_partial_adoption_multiplier(self):
        result = self.calc.calculate_fee_compression(self.inputs, Decimal("0.7"))
        # 540,000 * 0.7 = 378,000
        assert result == Decimal("378000.00")

    def test_zero_inputs(self):
        inputs = BridgeInputs()
        m = Decimal("1.0")
        assert self.calc.calculate_fee_compression(inputs, m) == Decimal("0")
        assert self.calc.calculate_settlement_reduction(inputs, m) == Decimal("0.00")
        assert self.calc.calculate_fx_spread_savings(inputs, m) == Decimal("0")
        assert self.calc.calculate_manual_close_reduction(inputs, m) == Decimal("0.00")
        assert self.calc.calculate_working_capital_release(inputs, m) == Decimal("0.00")
