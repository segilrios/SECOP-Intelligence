"""Assemble user supplied submission files and report outstanding checks."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import PurePosixPath
import re
from zipfile import ZIP_DEFLATED, ZipFile


MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_BYTES = 40 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".csv"}
REQUIRED_SECTIONS = {"executive_summary", "technical_approach", "operational_plan",
                     "relevant_experience", "commercial_conditions"}


def _timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return result if result.tzinfo else None


def submission_checks(draft, files, reviewed, now=None):
    """Return explicit, conservative checks; user attestations do not prove compliance."""
    now = now or datetime.now(timezone.utc)
    official = draft.get("officialCheck") or {}
    checked, deadline = _timestamp(official.get("checkedAt")), _timestamp(official.get("deadlineAt"))
    docs = draft.get("documentRequirements") or {}
    sections = draft.get("proposalSections") or []
    source_status = str(official.get("sourceStatus") or "")
    published = (bool(re.search(r"publicad[oa]|presentaci[oó]n|evaluaci[oó]n", source_status, re.I))
                 and not re.search(r"borrador|cancelad[oa]|cerrad[oa]|desiert[oa]", source_status, re.I))
    documents = docs.get("documents") if isinstance(docs.get("documents"), list) else []
    traceable_docs = any(isinstance(d, dict) and re.fullmatch(r"[a-f0-9]{64}", str(d.get("sha256") or ""), re.I)
                         and bool(d.get("requirements")) for d in documents)
    complete_sections = isinstance(sections, list) and REQUIRED_SECTIONS.issubset({
        s.get("id") for s in sections if isinstance(s, dict) and str(s.get("content") or "").strip()
        and isinstance(s.get("sources"), list) and s["sources"]})
    return [
        ("Fuente y plazo", official.get("status") == "vigente" and published and bool(official.get("publishedAt"))
         and checked is not None
         and timedelta(0) <= now - checked <= timedelta(hours=24) and deadline is not None and deadline > now,
         "Consultar de nuevo SECOP y confirmar que el proceso esté publicado y con plazo vigente."),
        ("Pliegos oficiales", docs.get("status") == "available" and traceable_docs,
         "Cargar los pliegos y adendas oficiales de este proceso."),
        ("Empresa real", draft.get("syntheticCompany") is False and draft.get("syntheticDemo") is not True,
         "Usar información empresarial real y verificable; la empresa configurada es ficticia o no está identificada."),
        ("Contenido", complete_sections, "Generar y revisar las cinco secciones con sus fuentes."),
        ("Archivos", bool(files), "Adjuntar los archivos finales que se presentarán."),
        ("Revisión", reviewed is True,
         "Confirmar que una persona revisó requisitos, anexos, cifras, formatos y firmas."),
    ]


def build_submission_bundle(draft, files, reviewed=False, now=None):
    """Create an indexed archive of supplied bytes, never submit to SECOP."""
    if not isinstance(draft.get("processId"), str) or not draft["processId"].strip():
        raise ValueError("Primero verifica un proceso con ID válido.")
    if not files or len(files) > 30:
        raise ValueError("Adjunta entre 1 y 30 archivos.")
    normalized, total, seen = [], 0, set()
    for filename, content in files:
        if not isinstance(filename, str) or not isinstance(content, bytes):
            raise ValueError("Archivo o nombre inválido.")
        if filename != PurePosixPath(filename).name or "\\" in filename:
            raise ValueError("Los nombres de archivo no pueden contener rutas.")
        name = re.sub(r"[^\w. -]", "_", filename, flags=re.UNICODE).strip(" .")
        suffix = PurePosixPath(name).suffix.lower()
        if not name or suffix not in ALLOWED_EXTENSIONS or name.casefold() in seen:
            raise ValueError("Usa nombres únicos y archivos PDF, DOCX, XLSX o CSV.")
        if not content or len(content) > MAX_FILE_BYTES:
            raise ValueError("Cada archivo debe tener contenido y pesar hasta 10 MB.")
        total += len(content)
        if total > MAX_TOTAL_BYTES:
            raise ValueError("El conjunto de archivos supera 40 MB.")
        seen.add(name.casefold())
        normalized.append((name, content))
    checks = submission_checks(draft, normalized, reviewed, now)
    ready = all(ok for _, ok, _ in checks)
    # A local checklist cannot certify SECOP's current state or the validity of documents.
    manifest = {"processId": draft["processId"], "synthetic": draft.get("syntheticCompany"),
                "status": "declaracion_y_controles_registrados" if ready else "pendiente",
                "reviewIsUserDeclaration": True, "attachmentsIndependentlyVerified": False,
                "submissionAllowed": False, "requiresFinalSecopVerification": True,
                "checks": [{"name": name, "passed": ok, "action": None if ok else action}
                           for name, ok, action in checks],
                "files": [{"name": name, "sha256": sha256(content).hexdigest(), "bytes": len(content)}
                          for name, content in normalized]}
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for name, content in normalized:
            archive.writestr("archivos/" + name, content)
        archive.writestr("indice_y_verificaciones.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return buffer.getvalue(), manifest
