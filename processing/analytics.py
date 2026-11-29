"""Statistics for explicitly supplied, traceable and prefiltered cohorts."""
from datetime import date
from decimal import Decimal, InvalidOperation


def _percentile(sorted_values, fraction):
    position = Decimal(len(sorted_values) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (position - low)


def summarize_comparables(records, *, modality, category, scope, start_date, end_date):
    if not all(isinstance(value, str) and value.strip() for value in (modality, category, scope)):
        raise ValueError("Modalidad, categoría y alcance son obligatorios")
    try:
        start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    except (ValueError, TypeError):
        raise ValueError("Periodo inválido") from None
    if start > end:
        raise ValueError("El periodo inicial supera el final")
    seen = set()
    selected = []
    excluded = {"differentCohortOrDate": 0, "missingData": 0, "nonpositiveAmount": 0}
    for record in records:
        identifier = record.get("contractId")
        if not identifier:
            excluded["missingData"] += 1
            continue
        if identifier in seen:
            raise ValueError("La cohorte contiene un contrato duplicado")
        seen.add(identifier)
        if not all(record.get(key) for key in ("modality", "category", "scope", "signedAt")) or record.get("amountCop") in (None, ""):
            excluded["missingData"] += 1
            continue
        try:
            signed = date.fromisoformat(record["signedAt"])
            amount = Decimal(str(record["amountCop"]))
        except (ValueError, TypeError, InvalidOperation):
            excluded["missingData"] += 1
            continue
        if not amount.is_finite():
            excluded["missingData"] += 1
            continue
        if (record["modality"], record["category"], record["scope"]) != (modality, category, scope) or not start <= signed <= end:
            excluded["differentCohortOrDate"] += 1
            continue
        if amount <= 0:
            excluded["nonpositiveAmount"] += 1
            continue
        selected.append((identifier, amount))
    amounts = sorted(amount for _, amount in selected)
    metrics = None
    if amounts:
        metrics = {"medianCop": str(_percentile(amounts, Decimal("0.5"))),
                   "p25Cop": str(_percentile(amounts, Decimal("0.25"))),
                   "p75Cop": str(_percentile(amounts, Decimal("0.75"))),
                   "minimumCop": str(amounts[0]), "maximumCop": str(amounts[-1])}
    return {"n": len(selected), "recordIds": [identifier for identifier, _ in selected], "metrics": metrics,
            "criteria": {"modality": modality, "category": category, "scope": scope,
                         "startDate": start.isoformat(), "endDate": end.isoformat()},
            "excluded": excluded, "method": "percentiles lineales sobre valores positivos, v1"}
