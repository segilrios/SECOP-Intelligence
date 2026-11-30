"""Visual data must be traceable to structured n8n evidence."""
from processing.dashboard_visualizations import chart_from_evidence


def test_chart_uses_only_evidence_rows_and_source():
    evidence = [{"source": "SECOP fixture", "retrievedAt": "2026-01-01", "raw": {"items": [
        {"processId": "P1", "budgetCop": "100"},
        {"processId": "P2", "budgetCop": "not-a-number"},
        {"processId": "P3", "budgetCop": -20},
    ]}}]
    chart = chart_from_evidence("Grafica los presupuestos de las oportunidades", evidence)
    assert chart == {"title": "Presupuesto de oportunidades consultadas",
                     "rows": [{"Proceso": "P1", "Presupuesto COP": 100.0}],
                     "source": "SECOP fixture", "retrievedAt": "2026-01-01"}


def test_no_chart_without_requested_visualization_or_structured_evidence():
    assert chart_from_evidence("Cuéntame qué opinas", [{"source": "x", "raw": {"items": [{"processId": "A", "budgetCop": 3}]}}]) is None
    assert chart_from_evidence("Genera una gráfica", [{"raw": {"items": [{"processId": "A", "budgetCop": 3}]}}]) is None
    assert chart_from_evidence("Genera una gráfica", [{"source": "x", "raw": {"items": [{"budgetCop": "inf"}]}}]) is None
    evidence = [{"source": "SECOP fixture", "raw": {"items": [{"processId": "A", "budgetCop": 300}]}}]
    assert chart_from_evidence("Compara los valores de adjudicaciones", evidence) is None
    assert chart_from_evidence("Grafica el presupuesto de la empresa", evidence) is None
    assert chart_from_evidence("Compara el valor de las licitaciones", evidence)["rows"][0]["Presupuesto COP"] == 300
