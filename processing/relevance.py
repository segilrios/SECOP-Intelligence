"""Explainable, non-probabilistic opportunity matching using UNSPSC, lexical fit, region and budget."""
from collections import Counter
from decimal import Decimal, InvalidOperation
from math import log, sqrt
import re
import unicodedata


CONCEPTS = {
    "bombillo": "iluminacion", "bombillos": "iluminacion", "luminaria": "iluminacion",
    "luminarias": "iluminacion", "lampara": "iluminacion", "lamparas": "iluminacion",
    "led": "iluminacion", "iluminacion": "iluminacion",
    "interruptor": "proteccion-electrica", "breaker": "proteccion-electrica",
    "disyuntor": "proteccion-electrica",
    "cable": "cableado", "cables": "cableado", "conductor": "cableado", "cableado": "cableado",
    "computador": "computo", "computadores": "computo", "computo": "computo",
    "portatil": "computo", "portatiles": "computo", "laptop": "computo",
    "escritorio": "computo", "monitor": "computo", "monitores": "computo",
    "servidor": "computo", "servidores": "computo", "hardware": "computo",
    "tecnologico": "computo", "tecnologicos": "computo", "informatico": "computo",
    "informaticos": "computo", "tecnologia": "computo",
    "switch": "redes", "router": "redes", "firewall": "redes", "wifi": "redes",
    "wireless": "redes", "access": "redes", "conectividad": "redes", "red": "redes",
    "redes": "redes", "utp": "redes", "fibra": "redes",
    "ups": "energia-ups", "bateria": "energia-ups", "baterias": "energia-ups",
    "regulador": "energia-ups", "respaldo": "energia-ups", "energia": "energia-ups",
    "electrico": "energia-ups", "electrica": "energia-ups", "electricos": "energia-ups",
    "impresora": "impresion", "impresoras": "impresion", "escaner": "impresion",
    "multifuncional": "impresion", "toner": "impresion", "tinta": "impresion",
    "fusor": "impresion",
    "mantenimiento": "soporte-ti", "soporte": "soporte-ti", "mesa": "soporte-ti",
    "ayuda": "soporte-ti", "preventivo": "soporte-ti", "correctivo": "soporte-ti",
    "instalacion": "soporte-ti",
    "software": "software", "licencia": "software", "licencias": "software",
    "ofimatica": "software", "antivirus": "software", "antimalware": "software",
    "itsm": "software", "sistema": "software", "sistemas": "software",
    "videoconferencia": "audiovisual", "proyector": "audiovisual",
    "videoproyector": "audiovisual", "pantalla": "audiovisual", "camara": "audiovisual",
}

# Generic procurement wording is not evidence of a product or service match.
STOPWORDS = {"para", "con", "del", "los", "las", "una", "por", "sus", "que", "y/o",
             "servicio", "servicios", "suministro", "adquisicion", "compra", "contrato",
             "contratacion", "entidad", "empresa", "proceso", "objeto", "incluye"}

_UNSPSC_CODE = re.compile(r"(?<!\d)(\d{8})(?!\d)")


def _normalize_text(text: str | None) -> str:
    normalized = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(char for char in normalized if not unicodedata.combining(char)).casefold().strip()


def _tokens(text):
    normalized = _normalize_text(text)
    words = [word for word in re.findall(r"[a-z0-9]{3,}", normalized) if word not in STOPWORDS]
    return words + ["concepto:" + CONCEPTS[word] for word in words if word in CONCEPTS]


def _decimal(value):
    if value in (None, ""):
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return number if number.is_finite() else None


def _company_rows(company_data: dict, section: str) -> list[dict]:
    rows = company_data.get(section, []) if isinstance(company_data, dict) else []
    return [row["data"] for row in rows if isinstance(row, dict) and isinstance(row.get("data"), dict)]


def _split_places(value) -> set[str]:
    if not value:
        return set()
    return {item for part in re.split(r"[;,]", str(value)) if (item := _normalize_text(part))}


def _latest_project_limit(company_data: dict) -> Decimal | None:
    finance = _company_rows(company_data, "finanzas")
    months = sorted({str(row.get("periodo_mes"))[:7] for row in finance
                     if isinstance(row.get("periodo_mes"), str)
                     and re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", row["periodo_mes"])})
    latest = months[-1] if months else None
    current = [row for row in finance if latest and str(row.get("periodo_mes", ""))[:7] == latest] or finance
    limits = [val for row in current if (val := _decimal(row.get("cuantia_maxima_proyecto_cop"))) is not None]
    return max(limits) if limits else None


def _company_signals(inventory: list, company_data: dict) -> dict:
    texts = [str(item.get("description") or "") for item in inventory]
    unspsc_codes: set[str] = set()
    departments: set[str] = set()
    cities: set[str] = set()
    for row in _company_rows(company_data, "perfil"):
        if row.get("servicios_principales"):
            texts.append(str(row["servicios_principales"]))
        unspsc_codes.update(_UNSPSC_CODE.findall(str(row.get("codigos_unspsc") or "")))
        departments.update(_split_places(row.get("departamentos_admitidos")))
        cities.update(_split_places(row.get("ciudades_admitidas")))
    for row in _company_rows(company_data, "experiencia"):
        if row.get("servicio_ejecutado"):
            texts.append(str(row["servicio_ejecutado"]))
        unspsc_codes.update(_UNSPSC_CODE.findall(str(row.get("codigo_unspsc") or "")))
    return {
        "tokens": _tokens(" ".join(texts)),
        "unspscCodes": unspsc_codes,
        "unspscFamilies": {code[:4] for code in unspsc_codes},
        "departments": departments,
        "cities": cities,
        "maxProjectLimit": _latest_project_limit(company_data),
    }


def _fit_label(points: int | None) -> str:
    if points is None:
        return "Indeterminada"
    if points == 0:
        return "Sin coincidencia"
    if points >= 65:
        return "Alta"
    if points >= 35:
        return "Media"
    return "Baja"


def rank_opportunities(opportunities, inventory, company_data=None):
    """Rank a bounded list against inventory and optional company profile, retaining raw records."""
    if len(opportunities) > 100 or len(inventory) > 10000:
        raise ValueError("La colección supera los límites de análisis")
    profile_mode = isinstance(company_data, dict)
    signals = _company_signals(inventory, company_data) if profile_mode else None
    company_tokens = signals["tokens"] if signals else _tokens(" ".join(str(item.get("description") or "") for item in inventory))
    rows = []
    documents = [company_tokens]
    for opportunity in opportunities:
        raw = opportunity.get("raw") or {}
        text = str(opportunity.get("title") or "") + " " + str(raw.get("descripci_n_del_procedimiento") or "")
        tokens = _tokens(text)
        documents.append(tokens)
        rows.append((opportunity, tokens))
    document_count = len(documents)
    frequencies = Counter(word for tokens in documents for word in set(tokens))

    def vector(tokens):
        counts = Counter(tokens)
        return {word: count * (log((1 + document_count) / (1 + frequencies[word])) + 1)
                for word, count in counts.items()}

    company_vector = vector(company_tokens)
    company_norm = sqrt(sum(value * value for value in company_vector.values()))
    ranked = []
    for opportunity, tokens in rows:
        raw = opportunity.get("raw") or {}
        candidate = vector(tokens)
        norm = sqrt(sum(value * value for value in candidate.values()))
        shared = sorted(company_vector.keys() & candidate.keys())
        lexical_score = (sum(company_vector[word] * candidate[word] for word in shared) / (company_norm * norm)
                         if company_norm and norm else None)
        if not profile_mode:
            ranked.append({"processId": opportunity.get("processId"), "title": opportunity.get("title"),
                           "entity": opportunity.get("entity"), "budgetCop": opportunity.get("budgetCop"),
                           "sourceUrl": opportunity.get("sourceUrl"),
                           "sourceStatus": opportunity.get("sourceStatus"), "status": opportunity.get("status", "desconocido"),
                           "officialPhase": opportunity.get("officialPhase"), "deadlineAt": opportunity.get("deadlineAt"),
                           "vigency": opportunity.get("vigency", "indeterminada"),
                           "score": round(lexical_score, 4) if lexical_score is not None else None,
                           "sharedTerms": shared[:30], "raw": raw})
            continue

        department = raw.get("departamento_entidad")
        city = raw.get("ciudad_entidad")
        unspsc_match_obj = _UNSPSC_CODE.search(str(raw.get("codigo_principal_de_categoria") or ""))
        unspsc = unspsc_match_obj.group(1) if unspsc_match_obj else None
        if unspsc and unspsc in signals["unspscCodes"]:
            unspsc_match = "exact"
        elif unspsc and unspsc[:4] in signals["unspscFamilies"]:
            unspsc_match = "family"
        else:
            unspsc_match = None
        region_match = bool(
            (department and _normalize_text(department) in signals["departments"])
            or (city and _normalize_text(city) in signals["cities"])
        )
        budget_val = _decimal(opportunity.get("budgetCop") or raw.get("precio_base"))
        max_limit = signals["maxProjectLimit"]
        budget_within_limit = (budget_val <= max_limit) if (budget_val is not None and max_limit is not None) else None

        if not company_tokens and not signals["unspscCodes"]:
            score = None
            affinity_points = None
            reasons = []
        elif unspsc_match is None and (lexical_score or 0) == 0:
            score = 0.0
            affinity_points = 0
            reasons = []
        else:
            unspsc_weight = 0.45 if unspsc_match == "exact" else 0.22 if unspsc_match == "family" else 0.0
            lexical_weight = min(0.40, (lexical_score or 0.0) * 1.4)
            region_weight = 0.10 if region_match else 0.0
            budget_weight = 0.05 if budget_within_limit is True else 0.0
            score = round(min(1.0, unspsc_weight + lexical_weight + region_weight + budget_weight), 4)
            affinity_points = round(score * 100)
            reasons = []
            if unspsc_match == "exact":
                reasons.append(f"Código UNSPSC exacto ({unspsc})")
            elif unspsc_match == "family":
                reasons.append(f"Misma familia UNSPSC ({unspsc[:4]})")
            display_terms = [t for t in shared if not t.startswith("concepto:")][:5]
            if not display_terms:
                display_terms = [t.removeprefix("concepto:") for t in shared if t.startswith("concepto:")][:5]
            if display_terms:
                reasons.append("Coincide con inventario/servicios: " + ", ".join(display_terms))
            if region_match:
                reasons.append(f"Ubicado en tu zona ({department or city})")
            if budget_within_limit is True:
                reasons.append("Presupuesto dentro de cuantía máxima declarada")
            if opportunity.get("vigency") == "vigente":
                reasons.append("Proceso vigente con cierre abierto")

        ranked.append({
            "processId": opportunity.get("processId"),
            "title": opportunity.get("title"),
            "entity": opportunity.get("entity"),
            "department": department,
            "city": city,
            "budgetCop": opportunity.get("budgetCop"),
            "sourceUrl": opportunity.get("sourceUrl"),
            "sourceStatus": opportunity.get("sourceStatus"),
            "status": opportunity.get("status", "desconocido"),
            "officialPhase": opportunity.get("officialPhase"),
            "deadlineAt": opportunity.get("deadlineAt"),
            "vigency": opportunity.get("vigency", "indeterminada"),
            "unspsc": unspsc,
            "unspscMatch": unspsc_match,
            "regionMatch": region_match,
            "budgetWithinLimit": budget_within_limit,
            "score": score,
            "affinityPoints": affinity_points,
            "fitLabel": _fit_label(affinity_points),
            "sharedTerms": shared[:30],
            "matchReasons": reasons,
            "raw": raw,
        })

    if profile_mode:
        ranked.sort(key=lambda item: (
            item["score"] is None or item["score"] == 0,
            item["vigency"] != "vigente",
            -(item["score"] or 0),
            item["processId"] or "",
        ))
        method = "Afinidad multicriterio (UNSPSC, inventario/servicios TF-IDF, región y cuantía), versión 2"
    else:
        ranked.sort(key=lambda item: (item["score"] is None, -(item["score"] or 0), item["processId"] or ""))
        method = "TF-IDF léxico con vocabulario manual limitado, versión 1"
    return {
        "items": ranked,
        "method": method,
        "warning": "Afinidad orientativa, no probabilidad ni habilitación. La elegibilidad requiere estado y pliegos oficiales vigentes.",
    }
