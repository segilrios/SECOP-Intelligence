"""Local PDF extraction and explicit, non-LLM report generation."""
from hashlib import sha256
from io import BytesIO
from xml.sax.saxutils import escape

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_PAGES = 100


class DocumentError(ValueError):
    pass


def extract_pdf(content: bytes) -> dict:
    if not content or len(content) > MAX_PDF_BYTES:
        raise DocumentError("El PDF está vacío o supera 10 MB")
    try:
        reader = PdfReader(BytesIO(content), strict=True)
        if reader.is_encrypted:
            raise DocumentError("El PDF está protegido con contraseña")
        if len(reader.pages) > MAX_PAGES:
            raise DocumentError("El PDF supera 100 páginas")
        pages = [{"page": index, "text": page.extract_text() or ""}
                 for index, page in enumerate(reader.pages, 1)]
    except (PdfReadError, OSError, ValueError) as exc:
        if isinstance(exc, DocumentError):
            raise
        raise DocumentError("El archivo no es un PDF legible") from None
    text_found = any(page["text"].strip() for page in pages)
    return {"sha256": sha256(content).hexdigest(), "pages": pages, "textFound": text_found,
            "warning": None if text_found else "No se detectó texto. El documento puede ser escaneado y requiere OCR."}


def render_extraction_report(extraction: dict) -> bytes:
    output = BytesIO()
    styles = getSampleStyleSheet()
    story = [Paragraph("SECOP Intelligence · informe de extracción", styles["Title"]),
             Paragraph("El contenido procede del documento cargado y requiere revisión humana.", styles["Normal"]),
             Spacer(1, 12), Paragraph("SHA-256: " + escape(extraction["sha256"]), styles["Normal"])]
    for page in extraction["pages"]:
        story.append(Spacer(1, 12))
        story.append(Paragraph(f"Página {page['page']}", styles["Heading2"]))
        story.append(Paragraph(escape(page["text"] or "Sin texto extraíble").replace("\n", "<br/>"), styles["BodyText"]))
    SimpleDocTemplate(output, pagesize=A4).build(story)
    return output.getvalue()


def render_internal_scenario_xlsx(scenario: dict) -> bytes:
    """Create an explicitly internal workbook from an already evaluated scenario."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Escenario interno"
    sheet.append(["Simulación interna", "Valores en COP salvo margen"])
    sheet["A1"].font = Font(bold=True)
    for label, key in [("Costo", "costCop"), ("Contingencia", "contingencyCop"),
                       ("Precio", "priceCop"), ("Utilidad", "profitCop"), ("Margen", "margin")]:
        sheet.append([label, str(scenario[key])])
    sheet.append(["Factible financiero", "Sí" if scenario["financialFeasible"] else "No"])
    sheet.append(["Habilitación", "Por verificar"])
    for reason in scenario.get("reasons", []):
        sheet.append(["Observación", reason])
    for assumption in scenario.get("assumptions", []):
        sheet.append(["Supuesto", assumption])
    sheet.append(["Predicción", scenario.get("predictionReason", "No disponible")])
    sheet.column_dimensions["A"].width = 22
    sheet.column_dimensions["B"].width = 75
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def render_partial_draft_pdf(draft: dict) -> bytes:
    output = BytesIO()
    styles = getSampleStyleSheet()
    def safe(value):
        return escape(str(value if value is not None else "No informado"))

    story = [Paragraph("SECOP Intelligence · borrador parcial interno", styles["Title"]),
             Paragraph("Requiere revisión humana. La habilitación y la viabilidad están por verificar.", styles["Normal"]),
             Spacer(1, 12)]
    for label, key in [("Proceso", "processId"), ("Título", "title"), ("Entidad", "entity"),
                       ("Presupuesto COP", "budgetCop"), ("Estado en la fuente", "sourceStatus")]:
        story.append(Paragraph(f"<b>{label}:</b> {safe(draft.get(key))}", styles["BodyText"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph("Información pendiente", styles["Heading2"]))
    for item in draft.get("missingFields", []):
        story.append(Paragraph("• " + safe(item), styles["BodyText"]))
    evidence = draft.get("evidence", {})
    story.append(Spacer(1, 12))
    story.append(Paragraph("Fuente y trazabilidad", styles["Heading2"]))
    for label, key in [("Fuente", "source"), ("Consultado", "retrievedAt"), ("SHA-256 de registro", "rawSha256")]:
        story.append(Paragraph(f"<b>{label}:</b> {safe(evidence.get(key))}", styles["BodyText"]))
    if draft.get("syntheticCompany"):
        story.append(Paragraph("La información empresarial utilizada es ficticia.", styles["BodyText"]))
    SimpleDocTemplate(output, pagesize=A4).build(story)
    return output.getvalue()


def identify_candidate_requirements(extraction: dict) -> dict:
    """Find review candidates with page citations using conservative text rules."""
    import re
    import unicodedata

    markers = re.compile(r"\b(debera|deberan|debe|deben|obligatorio|obligatoria|requisito|garantia|plazo)\b")
    candidates = []
    for page in extraction.get("pages", []):
        for fragment in re.split(r"(?<=[.!?])\s+|\n+", page.get("text", "")):
            fragment = " ".join(fragment.split())
            normalized = unicodedata.normalize("NFKD", fragment.lower())
            normalized = "".join(char for char in normalized if not unicodedata.combining(char))
            if markers.search(normalized):
                candidates.append({"page": page["page"], "fragment": fragment[:600], "status": "por_revisar"})
                if len(candidates) >= 100:
                    return {"candidates": candidates, "truncated": True,
                            "warning": "Coincidencias orientativas; revisar el documento completo."}
    return {"candidates": candidates, "truncated": False,
            "warning": "Coincidencias orientativas; revisar el documento completo."}
