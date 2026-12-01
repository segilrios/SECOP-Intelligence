"""Build an internal, source-traceable preparation packet for one SECOP process."""
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import re
import stat

from processing.company_fit import assess_company_fit
from processing.comparables import query_comparables
from processing.drafts import partial_draft
from processing.secop import process_by_id, RESOURCE


def registered_document_requirements(process_id: str, database_url: str, directory: Path) -> dict:
    """Read only verified, previously uploaded PDFs for this process."""
    if not database_url:
        return {"status": "missing", "documents": [],
                "warning": "No hay documentos oficiales cargados para este proceso."}
    try:
        import psycopg
        with psycopg.connect(database_url) as connection:
            with connection.cursor() as cursor:
                cursor.execute("""SELECT document_id, version, sha256, file_path
                    FROM secop.source_document WHERE process_id = %s AND status = 'available'
                    ORDER BY version DESC LIMIT 5""", (process_id,))
                rows = cursor.fetchall()
    except Exception:
        return {"status": "unavailable", "documents": [],
                "warning": "No se pudo consultar el registro de pliegos versionados."}
    if not rows:
        return {"status": "missing", "documents": [],
                "warning": "No hay documentos oficiales cargados para este proceso."}
    documents = []
    for document_id, version, digest, filename in rows:
        if not isinstance(filename, str) or not re.fullmatch(r"[a-f0-9]{64}\.pdf", filename):
            continue
        path = directory / filename
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(descriptor, "rb") as handle:
                info = os.fstat(handle.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size > 10 * 1024 * 1024:
                    continue
                content = handle.read()
        except OSError:
            continue
        if sha256(content).hexdigest() != digest or digest != filename[:-4]:
            continue
        try:
            from processing.documents import extract_pdf, identify_candidate_requirements
            extraction = extract_pdf(content)
            candidates = identify_candidate_requirements(extraction)
        except ValueError:
            continue
        documents.append({"documentId": str(document_id), "version": version, "sha256": digest,
                          "pages": len(extraction["pages"]), "textFound": extraction["textFound"],
                          "requirements": candidates["candidates"][:30],
                          "requirementsWarning": candidates["warning"]})
    return {"status": "available" if documents else "verification_failed", "documents": documents,
            "warning": ("Requisitos extraídos como candidatos; un revisor debe confirmar el texto y la página."
                        if documents else "Los archivos registrados no superaron la comprobación de hash y formato.")}


def build_packet_from_opportunity(opportunity: dict, company_snapshot: dict, retrieved_at: str, *,
                                  database_url: str = "", documents_dir: Path | None = None,
                                  comparable_fetch=None, document_fetch=None) -> dict:
    """Build from a freshly fetched SECOP record passed by the n8n workflow."""
    if comparable_fetch is None:
        from processing.comparables import respect_min_gap_after
        respect_min_gap_after(retrieved_at)
        comparable_fetch = query_comparables
    process_id = opportunity.get("processId")
    if not isinstance(process_id, str) or not process_id:
        raise ValueError("El registro SECOP no tiene un identificador válido")
    checked_at = retrieved_at or datetime.now(timezone.utc).isoformat()
    raw = opportunity.get("raw") if isinstance(opportunity.get("raw"), dict) else {}
    source_url = RESOURCE
    source_result = {"source": source_url, "retrievedAt": checked_at,
                     "filters": {"id_del_proceso": process_id},
                     "warning": "Consulta puntual al registro público; los pliegos deben revisarse aparte."}
    try:
        comparables = comparable_fetch(opportunity)
    except Exception:
        comparables = {"status": "source_unavailable", "prediction": {"probability": None,
                        "reason": "No se pudieron consultar los comparables públicos."}}
    document_fetch = document_fetch or registered_document_requirements
    docs = document_fetch(process_id, database_url,
                          documents_dir or Path(os.environ.get("DOCUMENTS_DIR", "/data/documents")))
    opportunity["companyAssessment"] = assess_company_fit(opportunity, company_snapshot)
    opportunity["historicalComparables"] = comparables
    opportunity["officialCheck"] = {
        "status": opportunity.get("vigency", "indeterminada"),
        "sourceStatus": opportunity.get("sourceStatus"),
        "phase": opportunity.get("officialPhase"),
        "publishedAt": opportunity.get("publishedAt"),
        "deadlineAt": opportunity.get("deadlineAt"),
        "checkedAt": checked_at,
        "source": source_url,
        "sourceUrl": opportunity.get("sourceUrl"),
        "submissionAllowed": False,
    }
    draft = partial_draft(opportunity, company_snapshot, source_result)
    draft["packageType"] = "expediente_interno_de_preparacion"
    draft["status"] = "blocked" if opportunity.get("vigency") != "vigente" else "partial"
    draft["submissionAllowed"] = False
    draft["documentRequirements"] = docs
    if docs.get("status") == "available":
        all_reqs = [req for document in docs.get("documents", []) for req in (document.get("requirements") or [])]
        if all_reqs:
            from processing.documents import match_requirements_against_company
            draft["requirementMatrix"] = match_requirements_against_company(all_reqs, company_snapshot)
    if docs.get("status") != "available":
        draft["missingFields"].append("Pliegos y adendas oficiales con hash verificado")
    elif not any(document.get("requirements") for document in docs.get("documents", [])):
        draft["missingFields"].append("Revisión manual de requisitos en los documentos oficiales cargados")
    if company_snapshot.get("synthetic"):
        draft["missingFields"].append("Reemplazar los datos empresariales ficticios por registros reales validados")
    draft["evidence"].update({"officialCheck": draft["officialCheck"],
                              "companyAssessment": draft["companyAssessment"],
                              "historicalComparables": comparables,
                              "documentRequirements": docs})
    draft["limitations"] = list(dict.fromkeys(draft.get("limitations", []) + [
        "El expediente es interno y no constituye una propuesta para presentar.",
        "Las comparaciones históricas son agregados descriptivos por UNSPSC, tipo y período; no prueban competitividad.",
        "La adjudicación descriptiva de procesos no estima la probabilidad de que esta empresa gane.",
    ]))
    return draft


def build_proposal_packet(process_id: str, company_snapshot: dict, *, database_url: str = "",
                          documents_dir: Path | None = None, process_fetch=None, comparable_fetch=None,
                          document_fetch=None, now: datetime | None = None) -> dict | None:
    """Convenience wrapper for non-n8n callers; the dashboard uses n8n orchestration."""
    process_fetch = process_fetch or process_by_id
    opportunity = process_fetch(process_id)
    if opportunity is None:
        return None
    now = now or datetime.now(timezone.utc)
    return build_packet_from_opportunity(
        opportunity, company_snapshot, now.astimezone(timezone.utc).isoformat(),
        database_url=database_url, documents_dir=documents_dir,
        comparable_fetch=comparable_fetch, document_fetch=document_fetch)
