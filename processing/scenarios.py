"""Discrete price scenarios with explicit assumptions and hard cost constraints."""
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR

from processing.optimization import evaluate_scenario


WEIGHTS = {
    "rentabilidad": (Decimal("0.7"), Decimal("0.2"), Decimal("0.1")),
    "competitividad": (Decimal("0.2"), Decimal("0.7"), Decimal("0.1")),
    "equilibrado": (Decimal("0.4"), Decimal("0.4"), Decimal("0.2")),
}
CENT = Decimal("0.01")


def _decimal(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("Valor decimal inválido") from None
    if not number.is_finite():
        raise ValueError("Valor decimal inválido")
    return number


def generate_scenarios(direct, indirect, contingency_rate, budget, min_margin, cash,
                       *, strategy="equilibrado", count=20, risk=None, price_competitiveness=False):
    if strategy not in WEIGHTS or isinstance(count, bool) or not isinstance(count, int) or not 2 <= count <= 100:
        raise ValueError("Estrategia o número de escenarios inválido")
    direct, indirect, rate, budget, margin = map(_decimal, (direct, indirect, contingency_rate, budget, min_margin))
    if budget <= 0 or not 0 <= margin < 1:
        raise ValueError("Presupuesto o margen inválido")
    # This validation also rejects invalid costs, cash and contingency.
    baseline = evaluate_scenario(direct, indirect, rate, budget, margin, cash)
    cost = _decimal(baseline["costCop"])
    lower = (cost / (1 - margin)).quantize(CENT, rounding=ROUND_CEILING)
    upper = budget.quantize(CENT, rounding=ROUND_FLOOR)
    if lower <= 0:
        lower = CENT
    if lower > upper:
        return {"scenarios": [], "ranked": False, "reason": "No hay precios que cumplan el margen y el presupuesto"}
    risk_value = _decimal(risk) if risk is not None else None
    if risk_value is not None and not 0 <= risk_value <= 1:
        raise ValueError("El riesgo debe estar entre 0 y 1")
    prices = sorted({(lower + (upper - lower) * Decimal(i) / Decimal(count - 1)).quantize(CENT)
                     for i in range(count)})
    records = []
    for price in prices:
        scenario = evaluate_scenario(direct, indirect, rate, price, margin, cash)
        scenario["rankingScore"] = None
        records.append(scenario)
    can_rank = price_competitiveness and risk_value is not None and any(row["financialFeasible"] for row in records)
    if can_rank:
        feasible = [row for row in records if row["financialFeasible"]]
        low = min(_decimal(row["priceCop"]) for row in feasible)
        high = max(_decimal(row["priceCop"]) for row in feasible)
        for row in feasible:
            position = Decimal("0.5") if high == low else (_decimal(row["priceCop"]) - low) / (high - low)
            utility, competition, safety = WEIGHTS[strategy]
            row["rankingScore"] = str(utility * position + competition * (1 - position) + safety * (1 - risk_value))
        records.sort(key=lambda row: (not row["financialFeasible"], -_decimal(row["rankingScore"]) if row["rankingScore"] is not None else Decimal(0), _decimal(row["priceCop"])))
    return {"strategy": strategy, "scenarios": records, "ranked": can_rank,
            "reason": None if can_rank else "Falta un criterio de competitividad por precio, riesgo o liquidez comprobada",
            "assumptions": ["Comparación discreta de precios, no optimización global",
                            "Caja comparada con el desembolso total supuesto",
                            "La factibilidad calculada es financiera; plazos y habilitación están por verificar"]}
