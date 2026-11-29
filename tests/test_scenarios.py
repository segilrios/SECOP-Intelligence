from decimal import Decimal

from processing.scenarios import generate_scenarios


def test_feasible_scenarios_respect_budget_and_margin():
    result = generate_scenarios("1000000", "100000", ".05", "1600000", ".1", "2000000",
                                strategy="rentabilidad", risk=".2", price_competitiveness=True)
    assert result["ranked"]
    assert len(result["scenarios"]) == 20
    assert Decimal(result["scenarios"][0]["priceCop"]) == Decimal("1600000")
    assert all(Decimal(s["margin"]) >= Decimal(".1") for s in result["scenarios"])
    assert all(Decimal(s["priceCop"]) <= Decimal("1600000") for s in result["scenarios"])
    assert all(s["probability"] is None for s in result["scenarios"])


def test_unknown_liquidity_and_competitiveness_are_never_ranked():
    result = generate_scenarios("100", "0", "0", "200", ".1", None)
    assert not result["ranked"]
    assert all(not s["financialFeasible"] and s["rankingScore"] is None for s in result["scenarios"])


def test_low_budget_has_no_scenarios():
    result = generate_scenarios("100", "0", "0", "105", ".1", "200")
    assert result["scenarios"] == []
