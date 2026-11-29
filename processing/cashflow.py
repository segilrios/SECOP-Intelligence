"""Cash calendars preserve actual and projected events as separate scenarios."""
from datetime import date
from decimal import Decimal, InvalidOperation


def _amount(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("Monto inválido") from None
    if not number.is_finite():
        raise ValueError("Monto inválido")
    return number


def cash_calendar(opening_balance, opening_date, events, *, include_projected=False):
    if opening_balance is None or opening_date is None:
        return {"balanceKnown": False, "entries": [], "minimumCop": None,
                "reason": "Falta saldo inicial o su fecha"}
    opening = _amount(opening_balance)
    try:
        start = date.fromisoformat(opening_date)
    except (ValueError, TypeError):
        raise ValueError("Fecha inicial inválida") from None
    normalized = []
    for event in events:
        if event.get("kind") not in {"real", "proyectado"}:
            raise ValueError("Tipo de movimiento inválido")
        try:
            day = date.fromisoformat(event.get("date", ""))
        except (ValueError, TypeError):
            raise ValueError("Fecha de movimiento inválida") from None
        if day < start:
            raise ValueError("Hay un movimiento anterior al saldo inicial")
        amount = _amount(event.get("amountCop"))
        if event["kind"] == "real" or include_projected:
            normalized.append((day, amount, event["kind"]))
    normalized.sort(key=lambda item: item[0])
    # Aggregate by date so same-day event ordering cannot fabricate a deficit.
    by_day = {}
    for day, amount, kind in normalized:
        day_events = by_day.setdefault(day, {"real": Decimal(0), "proyectado": Decimal(0)})
        day_events[kind] += amount
    balance = opening
    minimum = opening
    entries = []
    for day, amounts in by_day.items():
        balance += amounts["real"] + amounts["proyectado"]
        minimum = min(minimum, balance)
        entries.append({"date": day.isoformat(), "actualCop": str(amounts["real"]),
                        "projectedCop": str(amounts["proyectado"]), "balanceCop": str(balance)})
    return {"balanceKnown": True, "openingBalanceCop": str(opening), "openingDate": start.isoformat(),
            "projectedIncluded": include_projected, "entries": entries, "minimumCop": str(minimum)}
