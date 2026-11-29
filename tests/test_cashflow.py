import pytest
from processing.cashflow import cash_calendar


EVENTS = [
    {"date": "2026-01-02", "kind": "real", "amountCop": "-100"},
    {"date": "2026-01-02", "kind": "real", "amountCop": "50"},
    {"date": "2026-01-03", "kind": "proyectado", "amountCop": "200"},
]


def test_projected_events_are_an_explicit_scenario():
    actual = cash_calendar("60", "2026-01-01", EVENTS)
    projected = cash_calendar("60", "2026-01-01", EVENTS, include_projected=True)
    assert actual["minimumCop"] == "10"
    assert len(actual["entries"]) == 1
    assert projected["entries"][-1]["balanceCop"] == "210"
    assert projected["entries"][-1]["projectedCop"] == "200"


def test_unknown_opening_is_not_inferred():
    assert cash_calendar(None, None, EVENTS)["minimumCop"] is None


def test_old_event_rejected():
    with pytest.raises(ValueError):
        cash_calendar("100", "2026-02-01", EVENTS)
