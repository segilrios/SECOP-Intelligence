"""Evidence-based, non-eligibility screening from the company snapshot."""
from datetime import date
from decimal import Decimal, InvalidOperation
import re


_UNSPSC = re.compile(r"(?<!\d)(\d{8})(?!\d)")
_SECURITY_ROLE = re.compile(
    r"(?:\bvigil\w*\b|\bguard(?:a|ia|as|ias)\b|\bescolt\w*\b|"
    r"\bseguridad\s+(?:f[ií]sica|privada|patrimonial|personal|operativa|"
    r"de instalaciones|de edificios|y vigilancia)\b)",
    re.IGNORECASE,
)


def _records(company_data, section):
    rows = company_data.get(section, []) if isinstance(company_data, dict) else []
    return [row["data"] for row in rows if isinstance(row, dict) and isinstance(row.get("data"), dict)]


def _decimal(value):
    if value in (None, ""):
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return number if number.is_finite() else None


def _string_range(rows, field):
    values = [number for row in rows if (number := _decimal(row.get(field))) is not None]
    if not values:
        return None
    return {"min": str(min(values)), "max": str(max(values))}


def _months(rows):
    return sorted({str(row.get("periodo_mes"))[:7] for row in rows
                   if isinstance(row.get("periodo_mes"), str)
                   and re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", row["periodo_mes"])})


def _codes(values):
    if isinstance(values, (dict, list, tuple, set)):
        source = " ".join(str(value) for value in values)
    else:
        source = str(values or "")
    return set(_UNSPSC.findall(source))


def _count_people(rows):
    total = 0
    for row in rows:
        value = _decimal(row.get("cantidad_personas"))
        if value is not None and value >= 0 and value == value.to_integral_value():
            total += int(value)
    return total


def assess_company_fit(opportunity: dict, company_snapshot: dict) -> dict:
    """Summarize finance, operational capacity and declared experience.

    This deliberately reports evidence and data gaps. It never asserts legal
    eligibility, and it never treats a synthetic snapshot as real capacity.
    """
    raw = opportunity.get("raw") if isinstance(opportunity.get("raw"), dict) else {}
    company_data = company_snapshot.get("companyData") or {}
    budget = _decimal(opportunity.get("budgetCop") or raw.get("precio_base"))
    process_code = next(iter(_codes(raw.get("codigo_principal_de_categoria"))), None)

    finance = _records(company_data, "finanzas")
    finance_months = _months(finance)
    finance_latest = finance_months[-1] if finance_months else None
    current_finance = [row for row in finance if finance_latest and str(row.get("periodo_mes", ""))[:7] == finance_latest]
    if current_finance:
        current_finance = [row for row in current_finance if row.get("estado_corte") in (None, "", "Vigente")] or current_finance
    liquidity_rows = [row for row in current_finance if budget is not None
                      and (value := _decimal(row.get("liquidez_disponible_cop"))) is not None
                      and value >= budget]
    project_limit_rows = [row for row in current_finance if budget is not None
                          and (value := _decimal(row.get("cuantia_maxima_proyecto_cop"))) is not None
                          and value >= budget]
    financial = {
        "status": "synthetic_unverified" if company_snapshot.get("synthetic") else "declared_unverified",
        "latestPeriod": finance_latest,
        "latestRecordCount": len(current_finance),
        "liquidityCopRange": _string_range(current_finance, "liquidez_disponible_cop"),
        "projectLimitCopRange": _string_range(current_finance, "cuantia_maxima_proyecto_cop"),
        "recordsWithLiquidityAtLeastBudget": len(liquidity_rows) if budget is not None else None,
        "recordsWithProjectLimitAtLeastBudget": len(project_limit_rows) if budget is not None else None,
        "budgetCop": str(budget) if budget is not None else None,
        "cashBalanceCop": company_snapshot.get("cashBalanceCop"),
        "cashBalanceIsKnown": company_snapshot.get("cashBalanceCop") is not None,
        "interpretation": "Los cortes financieros no se suman ni se convierten en saldo de caja; validar con contabilidad.",
    }

    capacity = _records(company_data, "ejecucion")
    capacity_months = _months(capacity)
    capacity_latest = capacity_months[-1] if capacity_months else None
    current_capacity = [row for row in capacity if capacity_latest
                        and str(row.get("periodo_mes", ""))[:7] == capacity_latest]
    available_capacity = [row for row in current_capacity
                          if str(row.get("estado_disponibilidad") or "").strip().casefold()
                          not in {"historico", "no disponible", "indisponible", "agotado", "reservado"}]
    roles = sorted({str(row.get("rol_competencia")).strip() for row in available_capacity
                    if row.get("rol_competencia")})
    matching_roles = [role for role in roles if _SECURITY_ROLE.search(role)]
    capacity = {
        "status": "synthetic_unverified" if company_snapshot.get("synthetic") else "declared_unverified",
        "latestPeriod": capacity_latest,
        "recordsInLatestPeriod": len(current_capacity),
        "currentCapacityRecords": len(available_capacity),
        "declaredPeopleAcrossRows": _count_people(available_capacity),
        "declaredRoles": roles[:30],
        "rolesWithSecurityTerms": matching_roles,
        "earliestStartDaysRange": _string_range(available_capacity, "plazo_minimo_inicio_dias"),
        "hoursPerMonthRange": _string_range(available_capacity, "horas_disponibles_mes"),
        "simultaneousCapacityRange": _string_range(available_capacity, "capacidad_simultanea_max"),
        "activeProjectsRange": _string_range(available_capacity, "proyectos_activos"),
        "interpretation": "Las filas del período vigente describen capacidad declarada; no prueban cupos libres ni cubren turnos del pliego.",
    }

    experience = _records(company_data, "experiencia")
    matching_experience = [row for row in experience if process_code
                           and process_code in _codes(row.get("codigo_unspsc"))]
    profile_rows = _records(company_data, "perfil")
    profile_codes = set()
    for row in profile_rows:
        profile_codes.update(_codes(row.get("codigos_unspsc")))
    experience_summary = {
        "status": "synthetic_unverified" if company_snapshot.get("synthetic") else "declared_unverified",
        "opportunityUnspsc": process_code,
        "profileDeclaresExactUnspsc": process_code in profile_codes if process_code else None,
        "declaredRecordsWithExactUnspsc": len(matching_experience) if process_code else None,
        "declaredRecordsTotal": len(experience),
        "matchingExamples": [{"service": str(row.get("servicio_ejecutado") or "")[:160],
                              "start": row.get("fecha_inicio"), "end": row.get("fecha_fin"),
                              "actStatus": row.get("estado_acta")}
                             for row in matching_experience[:5]],
        "interpretation": "La coincidencia UNSPSC orienta la revisión; cada contrato y acta requiere comprobación documental.",
    }

    missing = []
    if not current_finance:
        missing.append("No hay un corte financiero vigente reconocido.")
    if not current_capacity:
        missing.append("No hay registros de capacidad operativa del período más reciente.")
    if process_code == "92121504" and not matching_roles:
        missing.append("No se declaran roles de vigilancia/seguridad en la capacidad del período vigente.")
    if process_code and not matching_experience:
        missing.append("No hay experiencia declarada con el código UNSPSC exacto de la oportunidad.")
    if company_snapshot.get("synthetic"):
        missing.append("Los datos empresariales son ficticios y no sirven como evidencia de una postulación real.")
    return {
        "status": "demo_only" if company_snapshot.get("synthetic") else "preliminary_review",
        "budgetCop": str(budget) if budget is not None else None,
        "dimensions": {"finances": financial, "operationalCapacity": capacity, "experience": experience_summary},
        "missingEvidence": missing,
        "eligibility": "por_verificar",
        "probability": None,
        "warning": "Evaluación preliminar basada en registros declarados; no equivale a habilitación ni recomendación de presentar oferta.",
    }


def attach_company_assessments(ranking: dict, company_snapshot: dict) -> dict:
    """Attach deterministic company evidence summaries to a ranked opportunity list."""
    for item in ranking.get("items", []):
        if isinstance(item, dict):
            item["companyAssessment"] = assess_company_fit(item, company_snapshot)
    return ranking
