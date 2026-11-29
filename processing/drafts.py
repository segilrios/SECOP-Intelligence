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
    missing = ["Vigencia y fecha de cierre oficiales", "Pliegos, requisitos y adendas",
               "Verificación de habilitación, experiencia y certificaciones",
               "Costos completos, condiciones de pago y capacidad de ejecución",
               "Revisión y aprobación humana"]
    if not company_snapshot.get("inventory"):
        missing.append("Inventario empresarial verificable")
    return {"draftId": str(uuid4()), "status": "partial", "processId": process_id,
            "title": opportunity.get("title"), "entity": opportunity.get("entity"),
            "budgetCop": opportunity.get("budgetCop"), "sourceStatus": opportunity.get("sourceStatus"),
            "sourceUrl": opportunity.get("sourceUrl"), "eligibility": "por_verificar",
            "prediction": {"probability": None, "reason": "No hay un modelo validado"},
            "missingFields": missing, "companyVersion": company_snapshot["sha256"],
            "companyMappingHash": company_snapshot.get("mappingHash"),
            "syntheticCompany": company_snapshot.get("synthetic", False),
            "evidence": {"source": source_result["source"], "retrievedAt": source_result["retrievedAt"],
                         "filters": source_result["filters"], "recordId": process_id,
                         "rawSha256": fingerprint, "raw": raw},
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "limitations": ["Borrador sin persistencia ni autorización de aprobación",
                            "No se ha evaluado la viabilidad técnica, legal ni financiera"]}
