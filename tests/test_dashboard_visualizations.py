"""Visual data must be traceable to structured n8n evidence."""
from processing.dashboard_visualizations import (
    chart_from_evidence,
    estimate_project_cost_baseline,
    format_comparables_monthly_rows,
    format_comparables_suppliers_rows,
    proposal_margin_breakdown,
    scenarios_margin_chart_rows,
)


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


def test_proposal_margin_breakdown_computes_exact_shares_and_threshold():
    scenario = {
        "costCop": "1155000",
        "contingencyCop": "55000",
        "priceCop": "1400000",
        "profitCop": "245000",
        "margin": "0.175",
        "financialFeasible": True,
        "reasons": [],
    }
    res = proposal_margin_breakdown(
        scenario,
        min_margin="0.1",
        direct="1000000",
        indirect="100000",
        budget_cop="1600000",
        process_id="CO1.REQ.77",
    )
    assert res["processId"] == "CO1.REQ.77"
    assert res["marginPct"] == 17.5
    assert res["minMarginPct"] == 10.0
    assert res["marginDeltaPp"] == 7.5
    assert res["meetsMinMargin"] is True
    assert res["budgetUtilizationPct"] == 87.5
    assert [r["Concepto"] for r in res["costBreakdownRows"]] == [
        "Costos directos",
        "Costos indirectos",
        "Contingencia",
        "Utilidad (Margen)",
    ]
    assert res["marginComparisonRows"][0]["Estado"] == "Cumple"

    below = proposal_margin_breakdown({**scenario, "margin": "0.08", "profitCop": "112000"}, min_margin=0.10)
    assert below["meetsMinMargin"] is False
    assert below["marginDeltaPp"] == -2.0
    assert below["marginComparisonRows"][0]["Estado"] == "Bajo mínimo"
    assert proposal_margin_breakdown({"priceCop": "0", "costCop": "10", "profitCop": "-10", "margin": "0"}) is None


def test_scenarios_margin_chart_rows_orders_by_price_and_marks_best_strategy():
    scenarios = [
        {"priceCop": "1400000", "costCop": "1155000", "profitCop": "245000", "margin": "0.175", "financialFeasible": True, "rankingScore": "0.62"},
        {"priceCop": "1200000", "costCop": "1155000", "profitCop": "45000", "margin": "0.0375", "financialFeasible": False, "rankingScore": None},
        {"priceCop": "1550000", "costCop": "1155000", "profitCop": "395000", "margin": "0.2548", "financialFeasible": True, "rankingScore": "0.51"},
        {"priceCop": "nan", "costCop": "100", "profitCop": "10", "margin": "0.1"},
    ]
    rows = scenarios_margin_chart_rows(scenarios, min_margin=0.10, ranked=True)
    assert [r["Precio COP"] for r in rows] == [1200000.0, 1400000.0, 1550000.0]
    assert [r["Orden"] for r in rows] == [1, 2, 3]
    assert [r["Estado"] for r in rows] == ["Revisar", "Mejor estrategia", "Factible"]
    assert rows[1]["Puntaje"] == 0.62
    assert scenarios_margin_chart_rows(None) == []


def test_estimate_project_cost_baseline_scales_costs_to_budget():
    baseline = estimate_project_cost_baseline("125538258")
    assert baseline["budgetCop"] == 125538258
    assert baseline["priceCop"] == 125538258
    assert baseline["directCop"] == 90387546
    assert baseline["indirectCop"] == 12553826
    assert baseline["contingencyRate"] == 0.05
    assert "presupuesto oficial" in baseline["note"]
    assert estimate_project_cost_baseline(None) is None
    assert estimate_project_cost_baseline("0") is None


def test_format_comparables_suppliers_and_monthly_rows():
    suppliers = format_comparables_suppliers_rows([
        {"supplierName": "INMOTICA S.A.S.", "contractCount": 5, "medianCop": "96053279", "totalCop": "681253279"},
        {"supplierName": "", "contractCount": 1},
    ])
    assert suppliers == [{
        "Proveedor adjudicado": "INMOTICA S.A.S.",
        "Contratos ganados": 5,
        "Valor mediano por contrato (COP)": "$96.053.279 COP",
        "Monto total adjudicado (COP)": "$681.253.279 COP",
    }]

    monthly = format_comparables_monthly_rows([
        {"month": "2026-01-01", "contractCount": 32, "medianCop": "50000000", "totalCop": "1600000000"},
        {"month": "2025-12-01", "contractCount": 6, "medianCop": None, "totalCop": "300000000"},
    ])
    assert [row["Mes"] for row in monthly] == ["2025-12", "2026-01"]
    assert [row["Contratos firmados"] for row in monthly] == [6, 32]
    assert monthly[0]["Valor mediano"] == "No informado"
    assert monthly[1]["Monto total mensual"] == "$1.600.000.000 COP"
