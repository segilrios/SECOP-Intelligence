"""Create a partial review draft directly from retrieved source records."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from uuid import uuid4


def partial_draft(opportunity, company_snapshot, source_result):
    process_id = opportunity.get("processId")
    if not process_id:
        raise ValueError("El proceso no tiene identificador")
    raw = opportunity.get("raw") or {}
    fingerprint = sha256(json.dumps(raw, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")).encode("utf-8")).hexdigest()
    missing = ["Pliegos, requisitos y adendas",
               "Verificación de habilitación, experiencia y certificaciones",
               "Costos completos, condiciones de pago y capacidad de ejecución",
               "Revisión y aprobación humana"]
    if not company_snapshot.get("inventory"):
        missing.append("Inventario empresarial verificable")
    vigency = opportunity.get("vigency", "indeterminada")
    if vigency == "no_publicado":
        missing.insert(0, "SECOP registra el proceso como Borrador; no presentar una oferta")
    elif vigency == "indeterminada":
        missing.insert(0, "Vigencia y fecha de cierre oficiales")
    elif vigency != "vigente":
        missing.insert(0, "El proceso figura cerrado o vencido en SECOP; no presentar una oferta")
    assessment = opportunity.get("companyAssessment")
    comparables = opportunity.get("historicalComparables")
    official_check = opportunity.get("officialCheck") or {
        "status": vigency, "sourceStatus": opportunity.get("sourceStatus"),
        "officialPhase": opportunity.get("officialPhase"), "deadlineAt": opportunity.get("deadlineAt"),
        "publishedAt": opportunity.get("publishedAt"), "source": source_result.get("source"),
        "checkedAt": source_result.get("retrievedAt"),
    }
    prediction = (comparables or {}).get("prediction") if isinstance(comparables, dict) else None
    perfil_rows = (company_snapshot.get("companyData") or {}).get("perfil") or []
    first_profile = (perfil_rows[0].get("data") or {}) if perfil_rows and isinstance(perfil_rows[0], dict) else {}
    company_profile = {
        key: first_profile[key]
        for key in (
            "razon_social",
            "objeto_social",
            "codigos_unspsc",
            "departamentos_admitidos",
            "certificaciones",
            "servicios_principales",
        )
        if first_profile.get(key) not in (None, "")
    }
    return {"draftId": str(uuid4()), "status": "partial", "processId": process_id,
            "title": opportunity.get("title"), "entity": opportunity.get("entity"),
            "budgetCop": opportunity.get("budgetCop"), "sourceStatus": opportunity.get("sourceStatus"),
            "sourceUrl": opportunity.get("sourceUrl"), "eligibility": "por_verificar",
            "vigency": vigency, "deadlineAt": opportunity.get("deadlineAt"),
            "officialCheck": official_check,
            "companyProfile": company_profile,
            "companyAssessment": assessment,
            "historicalComparables": comparables,
            "submissionAllowed": False,
            "prediction": prediction or {"probability": None,
                                         "reason": "No hay un modelo validado para estimar la probabilidad de adjudicación a la empresa."},
            "missingFields": missing, "companyVersion": company_snapshot["sha256"],
            "companyMappingHash": company_snapshot.get("mappingHash"),
            "syntheticCompany": company_snapshot.get("synthetic", False),
            "evidence": {"source": source_result["source"], "retrievedAt": source_result["retrievedAt"],
                         "filters": source_result["filters"], "recordId": process_id,
                         "rawSha256": fingerprint, "raw": raw},
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "limitations": ["Paquete interno de preparación; no se presenta una oferta ni se afirma habilitación",
                            "Los datos empresariales sintéticos no acreditan la capacidad real de la empresa",
                            "No hay acceso a pliegos o adendas publicados para este proceso"]}
