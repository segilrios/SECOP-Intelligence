"""Build chart-ready views solely from structured evidence returned by n8n."""
import math
import re


def _finite_float(value):
    """Parse value into a finite float, returning None on invalid or non-finite inputs."""
    if value in (None, "") or isinstance(value, bool):
        return None
    try:
        number = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _format_compact_cop(value: float) -> str:
    """Format COP amounts compactly for chart axis tick labels."""
    return "$" + f"{round(value):,}".replace(",", ".")


def _format_cop_display(value) -> str:
    """Format a COP amount in Colombian thousands separators for display tables."""
    num = _finite_float(value)
    if num is None:
        return "No informado"
    return f"${num:,.0f} COP".replace(",", ".")


def estimate_project_cost_baseline(
    budget_cop,
    *,
    direct_share: float = 0.72,
    indirect_share: float = 0.10,
    contingency_rate: float = 0.05,
):
    """Build an editable project-scaled cost baseline derived strictly from the official budget."""
    budget = _finite_float(budget_cop)
    if budget is None or budget < 1:
        return None
    budget_int = int(round(budget))
    if budget_int < 1:
        return None
    direct_int = max(int(round(budget_int * direct_share)), 0)
    indirect_int = max(int(round(budget_int * indirect_share)), 0)
    direct_pct = round(direct_share * 100, 1)
    indirect_pct = round(indirect_share * 100, 1)
    cont_pct = round(contingency_rate * 100, 1)
    return {
        "budgetCop": budget_int,
        "priceCop": budget_int,
        "directCop": direct_int,
        "indirectCop": indirect_int,
        "contingencyRate": float(contingency_rate),
        "directSharePct": direct_pct,
        "indirectSharePct": indirect_pct,
        "note": (
            f"Base editable calculada proporcionalmente sobre el presupuesto oficial "
            f"({direct_pct:g}% directos · {indirect_pct:g}% indirectos · {cont_pct:g}% contingencia); "
            "ajústala con tus costos reales del pliego antes de decidir."
        ),
    }


def format_comparables_suppliers_rows(rows):
    """Normalize top awarded suppliers rows into explicit Spanish table columns."""
    if not isinstance(rows, list):
        return []
    formatted = []
    for row in rows[:50]:
        if not isinstance(row, dict):
            continue
        name = str(row.get("supplierName") or "").strip()
        if not name:
            continue
        raw_count = _finite_float(row.get("contractCount"))
        count = max(int(round(raw_count)), 0) if raw_count is not None else 0
        formatted.append(
            {
                "Proveedor adjudicado": name,
                "Contratos ganados": count,
                "Valor mediano por contrato (COP)": _format_cop_display(row.get("medianCop")),
                "Monto total adjudicado (COP)": _format_cop_display(row.get("totalCop")),
            }
        )
    return formatted


def format_comparables_monthly_rows(rows):
    """Normalize monthly contract series into clear axes and Spanish table columns."""
    if not isinstance(rows, list):
        return []
    parsed = []
    for row in rows[:100]:
        if not isinstance(row, dict):
            continue
        raw_month = str(row.get("month") or "").strip()
        if not raw_month:
            continue
        period = raw_month[:7] if len(raw_month) >= 7 else raw_month
        raw_count = _finite_float(row.get("contractCount"))
        if raw_count is None or raw_count < 0:
            continue
        count = int(round(raw_count))
        median_num = _finite_float(row.get("medianCop"))
        total_num = _finite_float(row.get("totalCop"))
        parsed.append(
            (
                period,
                {
                    "Periodo": period,
                    "Mes": period,
                    "Contratos firmados": count,
                    "Valor mediano (COP)": round(median_num, 2) if median_num is not None else None,
                    "Monto total mensual (COP)": round(total_num, 2) if total_num is not None else None,
                    "Valor mediano": _format_cop_display(median_num),
                    "Monto total mensual": _format_cop_display(total_num),
                },
            )
        )
    parsed.sort(key=lambda item: item[0])
    return [item[1] for item in parsed]


def proposal_margin_breakdown(
    scenario,
    *,
    min_margin=None,
    direct=None,
    indirect=None,
    budget_cop=None,
    process_id=None,
):
    """Build deterministic margin comparison and cost-structure rows for one proposal scenario."""
    if not isinstance(scenario, dict):
        return None
    price = _finite_float(scenario.get("priceCop"))
    cost = _finite_float(scenario.get("costCop"))
    profit = _finite_float(scenario.get("profitCop"))
    margin = _finite_float(scenario.get("margin"))
    contingency = _finite_float(scenario.get("contingencyCop"))
    if contingency is None:
        contingency = 0.0
    if any(v is None for v in (price, cost, profit, margin)) or price <= 0 or cost < 0 or contingency < 0:
        return None

    margin_pct = round(margin * 100, 2)
    min_margin_num = _finite_float(min_margin)
    min_margin_pct = round(min_margin_num * 100, 2) if (min_margin_num is not None and 0 <= min_margin_num < 1) else None
    margin_delta_pp = round(margin_pct - min_margin_pct, 2) if min_margin_pct is not None else None
    meets_min_margin = margin_pct >= min_margin_pct if min_margin_pct is not None else margin >= 0

    budget_num = _finite_float(budget_cop)
    budget_utilization_pct = round((price / budget_num) * 100, 2) if (budget_num is not None and budget_num > 0) else None

    direct_num = _finite_float(direct)
    indirect_num = _finite_float(indirect)
    profit_category = "Utilidad" if profit >= 0 else "Déficit"
    if direct_num is not None and direct_num >= 0 and indirect_num is not None and indirect_num >= 0:
        raw_parts = [
            ("Costos directos", direct_num, "Costo"),
            ("Costos indirectos", indirect_num, "Costo"),
            ("Contingencia", contingency, "Contingencia"),
            ("Utilidad (Margen)", profit, profit_category),
        ]
    else:
        base_cost = max(cost - contingency, 0.0)
        raw_parts = [
            ("Costo base", base_cost, "Costo"),
            ("Contingencia", contingency, "Contingencia"),
            ("Utilidad (Margen)", profit, profit_category),
        ]

    cost_breakdown_rows = [
        {
            "Concepto": label,
            "Monto COP": round(amount, 2),
            "Porcentaje precio": round((amount / price) * 100, 2),
            "Categoria": category,
        }
        for label, amount, category in raw_parts
    ]

    margin_comparison_rows = [
        {
            "Indicador": "Margen propuesta",
            "Porcentaje": margin_pct,
            "Estado": "Cumple" if meets_min_margin else "Bajo mínimo",
        }
    ]
    if min_margin_pct is not None:
        margin_comparison_rows.append(
            {
                "Indicador": "Margen mínimo",
                "Porcentaje": min_margin_pct,
                "Estado": "Referencia",
            }
        )

    reasons = [str(r) for r in (scenario.get("reasons") or []) if r]
    return {
        "processId": str(process_id).strip() if process_id else None,
        "priceCop": round(price, 2),
        "costCop": round(cost, 2),
        "contingencyCop": round(contingency, 2),
        "profitCop": round(profit, 2),
        "marginPct": margin_pct,
        "minMarginPct": min_margin_pct,
        "marginDeltaPp": margin_delta_pp,
        "meetsMinMargin": meets_min_margin,
        "budgetUtilizationPct": budget_utilization_pct,
        "financialFeasible": bool(scenario.get("financialFeasible")),
        "reasons": reasons,
        "costBreakdownRows": cost_breakdown_rows,
        "marginComparisonRows": margin_comparison_rows,
    }


def scenarios_margin_chart_rows(scenarios, *, min_margin=None, ranked=False):
    """Build price-ordered margin chart rows strictly from computed scenario outputs."""
    if not isinstance(scenarios, list):
        return []
    min_margin_num = _finite_float(min_margin)
    min_margin_pct = round(min_margin_num * 100, 2) if (min_margin_num is not None and 0 <= min_margin_num < 1) else None
    best_price = _finite_float(scenarios[0].get("priceCop")) if (ranked and scenarios and isinstance(scenarios[0], dict)) else None

    parsed = []
    for item in scenarios[:100]:
        if not isinstance(item, dict):
            continue
        price = _finite_float(item.get("priceCop"))
        cost = _finite_float(item.get("costCop"))
        profit = _finite_float(item.get("profitCop"))
        margin = _finite_float(item.get("margin"))
        if any(v is None for v in (price, cost, profit, margin)) or price <= 0:
            continue
        parsed.append((price, cost, profit, margin, item))

    parsed.sort(key=lambda row: row[0])
    rows = []
    for order, (price, cost, profit, margin, item) in enumerate(parsed, start=1):
        margin_pct = round(margin * 100, 2)
        feasible = bool(item.get("financialFeasible"))
        score = _finite_float(item.get("rankingScore"))
        if ranked and best_price is not None and feasible and abs(price - best_price) < 0.005:
            status = "Mejor estrategia"
        elif feasible and (min_margin_pct is None or margin_pct >= min_margin_pct):
            status = "Factible"
        else:
            status = "Revisar"
        rows.append(
            {
                "Orden": order,
                "Precio": _format_compact_cop(price),
                "Precio COP": round(price, 2),
                "Costo COP": round(cost, 2),
                "Utilidad COP": round(profit, 2),
                "Margen (%)": margin_pct,
                "Liquidez": "Suficiente" if feasible else "Insuficiente",
                "Estado": status,
                "Puntaje": round(score, 4) if score is not None else None,
            }
        )
    return rows


def chart_from_evidence(prompt, evidence):
    """Return a bounded visualization of evidence rows, never model-created values."""
    if not isinstance(prompt, str) or not re.search(r"gr[aá]fic|visualiz|gr[aá]fica|diagrama|compar|distribuci[oó]n", prompt, re.I):
        return None
    if not (re.search(r"presupuesto|monto|valor", prompt, re.I)
            and re.search(r"oportunidad|proceso|licitaci[oó]n", prompt, re.I)):
        return None
    if not isinstance(evidence, list):
        return None
    for item in evidence[:20]:
        if not isinstance(item, dict):
            continue
        raw = item.get("raw")
        if not isinstance(raw, dict) or not item.get("source"):
            continue
        rows = raw.get("items")
        if not isinstance(rows, list):
            continue
        points = []
        for row in rows[:100]:
            if not isinstance(row, dict) or not row.get("processId"):
                continue
            value = row.get("budgetCop")
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError):
                continue
            if not math.isfinite(number) or number < 0:
                continue
            points.append({"Proceso": str(row["processId"])[:100], "Presupuesto COP": number})
        if points:
            return {"title": "Presupuesto de oportunidades consultadas", "rows": points[:20],
                    "source": str(item["source"]), "retrievedAt": str(item.get("retrievedAt") or "No informado")}
    return None
