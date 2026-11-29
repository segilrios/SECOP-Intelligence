"""Reproducible cost calculations, without probabilistic claims."""
from decimal import Decimal, InvalidOperation


def evaluate_scenario(direct, indirect, contingency_rate, price, min_margin, cash=None):
    try:
        values = [Decimal(str(value)) for value in (direct, indirect, contingency_rate, price, min_margin)]
        direct, indirect, contingency_rate, price, min_margin = values
        cash = Decimal(str(cash)) if cash is not None else None
    except InvalidOperation:
        raise ValueError("Los importes deben ser decimales válidos") from None
    if any(not value.is_finite() for value in values) or (cash is not None and not cash.is_finite()):
        raise ValueError("Los importes deben ser finitos")
    monetary = [direct, indirect, price] + ([cash] if cash is not None else [])
    if any(amount >= Decimal("1e18") for amount in monetary):
        raise ValueError("Los importes deben ser inferiores a 10^18 COP")
    if direct < 0 or indirect < 0 or not 0 <= contingency_rate <= 1 or price <= 0 or not 0 <= min_margin < 1 or (cash is not None and cash < 0):
        raise ValueError("Los importes o tasas están fuera de rango")
    contingency = (direct + indirect) * contingency_rate
    cost = direct + indirect + contingency
    profit = price - cost
    margin = profit / price
    reasons = []
    if margin < min_margin:
        reasons.append("Margen inferior al mínimo")
    if cash is None:
        reasons.append("Liquidez no comprobada")
    elif cash < cost:
        reasons.append("Liquidez insuficiente para el desembolso supuesto")
    return {"costCop": str(cost), "contingencyCop": str(contingency), "priceCop": str(price),
            "profitCop": str(profit), "margin": str(margin), "financialFeasible": not reasons, "feasible": None,
            "eligibility": "por_verificar", "reasons": reasons, "probability": None,
            "assumptions": ["El costo total se compara con el saldo disponible como desembolso inmediato",
                            "No se evalúan impuestos, plazos, requisitos ni financiación"],
            "predictionReason": "No existe un modelo validado con etiquetas suficientes"}
