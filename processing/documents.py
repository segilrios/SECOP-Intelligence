"""Local PDF extraction and explicit, non-LLM report generation."""
from hashlib import sha256
from io import BytesIO
import json
from xml.sax.saxutils import escape

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_PAGES = 100
NARRATIVE_SECTION_TEMPLATE = (
    ("executive_summary", "Resumen ejecutivo"),
    ("technical_approach", "Enfoque técnico"),
    ("operational_plan", "Plan operativo"),
    ("relevant_experience", "Experiencia relevante"),
    ("commercial_conditions", "Condiciones comerciales"),
)


class DocumentError(ValueError):
    pass


def _clean_text(value):
    text = str(value)
    return "".join(character for character in text if character in "\t\n\r"
                   or 0x20 <= ord(character) <= 0xD7FF
                   or 0xE000 <= ord(character) <= 0xFFFD
                   or 0x10000 <= ord(character) <= 0x10FFFF)


def _proposal_sections(draft):
    """Return only supplied narrative sections, preserving blocked reasons and citations."""
    sections = draft.get("proposalSections")
    if not isinstance(sections, list):
        return []
    normalized = []
    for item in sections[:20]:
        if not isinstance(item, dict):
            continue
        normalized.append({
            "id": str(item.get("id") or "section")[:80],
            "title": str(item.get("title") or item.get("id") or "Sección")[:160],
            "status": str(item.get("status") or "por_revisar")[:40],
            "content": str(item.get("content") or "")[:12000],
            "reason": str(item.get("reason") or "")[:1000],
            "sources": [source for source in item.get("sources", [])[:30] if isinstance(source, dict)],
            "humanReviewRequired": item.get("humanReviewRequired") is not False,
        })
    return normalized


def _source_label(source):
    parts = [str(source.get("source") or "fuente no indicada")]
    if source.get("page") is not None:
        parts.append(f"pág. {source['page']}")
    if source.get("recordId"):
        parts.append(f"registro {source['recordId']}")
    if source.get("sha256"):
        parts.append(f"SHA-256 {source['sha256']}")
    return " · ".join(parts)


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
        story.append(Paragraph(escape(_clean_text(page["text"] or "Sin texto extraíble")).replace("\n", "<br/>"), styles["BodyText"]))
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
        return escape(_clean_text(value if value is not None else "No informado"))

    story = [Paragraph("SECOP Intelligence · borrador parcial interno", styles["Title"]),
             Paragraph("Expediente interno de preparación. No es una oferta y no se presenta en SECOP.", styles["Normal"]),
             Spacer(1, 12)]
    if draft.get("syntheticDemo"):
        story.append(Paragraph("<b>DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS. No acredita elegibilidad.</b>", styles["Normal"]))
    for label, key in [("Proceso", "processId"), ("Título", "title"), ("Entidad", "entity"),
                       ("Presupuesto COP", "budgetCop"), ("Estado en la fuente", "sourceStatus")]:
        story.append(Paragraph(f"<b>{label}:</b> {safe(draft.get(key))}", styles["BodyText"]))
    official = draft.get("officialCheck") or {}
    story.append(Spacer(1, 10))
    story.append(Paragraph("Verificación oficial SECOP", styles["Heading2"]))
    for label, key in [("Vigencia", "status"), ("Fase", "phase"), ("Publicado", "publishedAt"),
                       ("Fecha de recepción", "deadlineAt"), ("Consultado", "checkedAt")]:
        story.append(Paragraph(f"<b>{label}:</b> {safe(official.get(key))}", styles["BodyText"]))
    if not draft.get("submissionAllowed"):
        story.append(Paragraph("<b>Bloqueo:</b> no hay autorización para presentar una oferta.", styles["BodyText"]))
    assessment = draft.get("companyAssessment") or {}
    dimensions = assessment.get("dimensions", {}) if isinstance(assessment, dict) else {}
    story.append(Spacer(1, 10))
    story.append(Paragraph("Evaluación empresarial declarada", styles["Heading2"]))
    finance = dimensions.get("finances", {})
    capacity = dimensions.get("operationalCapacity", {})
    experience = dimensions.get("experience", {})
    for label, value in [
        ("Origen de datos", assessment.get("status")),
        ("Finanzas · período y registros", str(finance.get("latestPeriod")) + " · " + str(finance.get("latestRecordCount"))),
        ("Finanzas · liquidez declarada COP", finance.get("liquidityCopRange")),
        ("Finanzas · límite de proyecto COP", finance.get("projectLimitCopRange")),
        ("Capacidad · período/personas declaradas", str(capacity.get("latestPeriod")) + " · " + str(capacity.get("declaredPeopleAcrossRows"))),
        ("Capacidad · roles con términos de seguridad", ", ".join(capacity.get("rolesWithSecurityTerms", []))),
        ("Experiencia · código UNSPSC", experience.get("opportunityUnspsc")),
        ("Experiencia · registros exactos declarados", experience.get("declaredRecordsWithExactUnspsc")),
    ]:
        story.append(Paragraph(f"<b>{safe(label)}:</b> {safe(value)}", styles["BodyText"]))
    for warning in assessment.get("missingEvidence", []) if isinstance(assessment, dict) else []:
        story.append(Paragraph("• " + safe(warning), styles["BodyText"]))
    comparables = draft.get("historicalComparables") or {}
    story.append(Spacer(1, 10))
    story.append(Paragraph("Contratos comparables · resumen agregado", styles["Heading2"]))
    filters = comparables.get("filters", {}) if isinstance(comparables, dict) else {}
    period = comparables.get("period", {}) if isinstance(comparables, dict) else {}
    story.append(Paragraph(f"<b>UNSPSC / tipo:</b> {safe(filters.get('unspsc'))} / {safe(filters.get('contractType'))}", styles["BodyText"]))
    story.append(Paragraph(f"<b>Período:</b> {safe(period.get('startInclusive'))} a {safe(period.get('endExclusive'))} (fin exclusivo)", styles["BodyText"]))
    process_stats = comparables.get("processes", {}) if isinstance(comparables, dict) else {}
    story.append(Paragraph(f"<b>Procesos etiquetados:</b> {safe(process_stats.get('uniqueProcessesWithLabel'))} · <b>participación descriptiva adjudicada:</b> {safe(process_stats.get('descriptiveAdjudicationShare'))}", styles["BodyText"]))
    for row in comparables.get("contracts", {}).get("aggregateRows", [])[:10] if isinstance(comparables, dict) else []:
        story.append(Paragraph("• " + safe(row.get("contractType")) + ": " + safe(row.get("count")) +
            " contratos; mediana COP " + safe(row.get("medianCop")) + "; rango " + safe(row.get("minCop")) + "–" + safe(row.get("maxCop")), styles["BodyText"]))
    suppliers = comparables.get("contracts", {}).get("topAwardedSuppliers", {}) if isinstance(comparables, dict) else {}
    supplier_period = suppliers.get("period", {})
    story.append(Spacer(1, 8))
    story.append(Paragraph("Adjudicatarios previos · agregado descriptivo", styles["Heading3"]))
    story.append(Paragraph("Fuente: " + safe(suppliers.get("source")) + " · Período: " +
        safe(supplier_period.get("startInclusive")) + " a " + safe(supplier_period.get("endExclusive")), styles["BodyText"]))
    for row in suppliers.get("aggregateRows", [])[:10]:
        story.append(Paragraph("• " + safe(row.get("supplierName")) + ": " + safe(row.get("contractCount")) +
            " contratos; mediana COP " + safe(row.get("medianCop")) + "; total COP " + safe(row.get("totalCop")), styles["BodyText"]))
    monthly = comparables.get("contracts", {}).get("monthlyAwards", {}) if isinstance(comparables, dict) else {}
    monthly_period = monthly.get("period", {})
    story.append(Paragraph("Serie mensual por fecha de firma · Fuente: " + safe(monthly.get("source")) +
        " · Período: " + safe(monthly_period.get("startInclusive")) + " a " + safe(monthly_period.get("endExclusive")), styles["Heading3"]))
    for row in monthly.get("aggregateRows", [])[:36]:
        story.append(Paragraph("• " + safe(row.get("month")) + ": " + safe(row.get("contractCount")) +
            " contratos; mediana COP " + safe(row.get("medianCop")) + "; total COP " + safe(row.get("totalCop")), styles["BodyText"]))
    story.append(Paragraph("Estos adjudicatarios y valores son descriptivos; no son recomendaciones ni predicciones. La proporción de procesos adjudicados tampoco es probabilidad de ganar para esta empresa.", styles["BodyText"]))
    docs = draft.get("documentRequirements") or {}
    story.append(Spacer(1, 10))
    story.append(Paragraph("Pliegos y requisitos", styles["Heading2"]))
    story.append(Paragraph(safe(docs.get("warning") or "No hay pliegos oficiales cargados."), styles["BodyText"]))
    for document in docs.get("documents", [])[:5]:
        story.append(Paragraph("Documento v" + safe(document.get("version")) + " · SHA-256 " + safe(document.get("sha256")), styles["BodyText"]))
        for requirement in document.get("requirements", [])[:20]:
            story.append(Paragraph("• Pág. " + safe(requirement.get("page")) + ": " + safe(requirement.get("fragment")), styles["BodyText"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph("Información pendiente", styles["Heading2"]))
    for item in draft.get("missingFields", []):
        story.append(Paragraph("• " + safe(item), styles["BodyText"]))
    evidence = draft.get("evidence", {})
    story.append(Spacer(1, 12))
    story.append(Paragraph("Fuente y trazabilidad", styles["Heading2"]))
    for label, key in [("Fuente", "source"), ("Consultado", "retrievedAt"), ("SHA-256 de registro", "rawSha256")]:
        story.append(Paragraph(f"<b>{label}:</b> {safe(evidence.get(key))}", styles["BodyText"]))
    for limitation in draft.get("limitations", []):
        story.append(Paragraph("• " + safe(limitation), styles["BodyText"]))
    if draft.get("syntheticCompany"):
        story.append(Paragraph("La información empresarial utilizada es ficticia.", styles["BodyText"]))
    sections = _proposal_sections(draft)
    if sections:
        story.append(Spacer(1, 12))
        story.append(Paragraph("Secciones narrativas de postulación · borrador interno", styles["Heading2"]))
        story.append(Paragraph("Revisión humana obligatoria. No habilita ni envía una oferta.", styles["BodyText"]))
        for section in sections:
            story.append(Spacer(1, 7))
            story.append(Paragraph(safe(section["title"]), styles["Heading3"]))
            story.append(Paragraph("<b>Estado:</b> " + safe(section["status"]), styles["BodyText"]))
            if section["content"].strip():
                story.append(Paragraph(safe(section["content"]).replace("\n", "<br/>"), styles["BodyText"]))
            else:
                story.append(Paragraph("Plantilla vacía; no se generó contenido.", styles["BodyText"]))
            if section["reason"]:
                story.append(Paragraph("<b>Motivo:</b> " + safe(section["reason"]), styles["BodyText"]))
            for source in section["sources"]:
                story.append(Paragraph("<b>Fuente:</b> " + safe(_source_label(source)), styles["BodyText"]))
            if section["humanReviewRequired"]:
                story.append(Paragraph("Requiere revisión humana.", styles["BodyText"]))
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


def render_partial_draft_docx(draft: dict) -> bytes:
    """Create a minimal editable DOCX containing only the internal partial draft."""
    import xml.etree.ElementTree as ET
    from zipfile import ZIP_DEFLATED, ZipFile

    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    ET.register_namespace("w", namespace)
    document = ET.Element(f"{{{namespace}}}document")
    body = ET.SubElement(document, f"{{{namespace}}}body")
    budget = draft.get("budgetCop")
    lines = ["SECOP Intelligence — expediente interno de preparación",
             "No es una oferta y no se presenta en SECOP.",
             "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS. No acredita elegibilidad." if draft.get("syntheticDemo") else "Revisión humana requerida.",
             f"Proceso: {draft.get('processId') or 'No informado'}",
             f"Título: {draft.get('title') or 'No informado'}",
             f"Entidad: {draft.get('entity') or 'No informada'}",
             f"Presupuesto COP: {budget if budget is not None else 'No informado'}",
             "Verificación oficial",
             f"Vigencia: {draft.get('officialCheck', {}).get('status') or 'Indeterminada'}",
             f"Fase: {draft.get('officialCheck', {}).get('phase') or 'No informada'}",
             f"Fecha de recepción: {draft.get('officialCheck', {}).get('deadlineAt') or 'No informada'}",
             "Información pendiente"]
    lines.extend(draft.get("missingFields", []))
    assessment = draft.get("companyAssessment") or {}
    dimensions = assessment.get("dimensions", {}) if isinstance(assessment, dict) else {}
    finance = dimensions.get("finances", {})
    capacity = dimensions.get("operationalCapacity", {})
    experience = dimensions.get("experience", {})
    lines.extend(["Evaluación empresarial declarada",
                  f"Finanzas · período/registros: {finance.get('latestPeriod') or 'No informado'} · {finance.get('latestRecordCount', 0)}",
                  f"Liquidez COP declarada: {finance.get('liquidityCopRange') or 'No informada'}",
                  f"Capacidad · período/personas declaradas: {capacity.get('latestPeriod') or 'No informado'} · {capacity.get('declaredPeopleAcrossRows', 0)}",
                  f"Experiencia UNSPSC {experience.get('opportunityUnspsc') or 'No informado'} · registros exactos: {experience.get('declaredRecordsWithExactUnspsc')}"])
    comparables = draft.get("historicalComparables") or {}
    period = comparables.get("period", {}) if isinstance(comparables, dict) else {}
    filters = comparables.get("filters", {}) if isinstance(comparables, dict) else {}
    lines.extend(["Comparables agregados SECOP",
                  f"Código/tipo: {filters.get('unspsc') or 'No informado'} · {filters.get('contractType') or 'Todos'}",
                  f"Período: {period.get('startInclusive') or 'No informado'} a {period.get('endExclusive') or 'No informado'}",
                  f"No es probabilidad de adjudicación a la empresa: {comparables.get('prediction', {}).get('reason') if isinstance(comparables, dict) else 'No disponible'}"])
    for row in comparables.get("contracts", {}).get("aggregateRows", [])[:10] if isinstance(comparables, dict) else []:
        lines.append(f"Contrato {row.get('contractType') or 'No clasificado'} · n={row.get('count')} · mediana COP={row.get('medianCop')}")
    suppliers = comparables.get("contracts", {}).get("topAwardedSuppliers", {}) if isinstance(comparables, dict) else {}
    supplier_period = suppliers.get("period", {})
    lines.extend(["Adjudicatarios previos · agregado descriptivo",
                  f"Fuente: {suppliers.get('source') or 'No informada'} · Período: {supplier_period.get('startInclusive')} a {supplier_period.get('endExclusive')}"])
    for row in suppliers.get("aggregateRows", [])[:10]:
        lines.append(f"{row.get('supplierName')}: {row.get('contractCount')} contratos · mediana COP={row.get('medianCop')} · total COP={row.get('totalCop')}")
    monthly = comparables.get("contracts", {}).get("monthlyAwards", {}) if isinstance(comparables, dict) else {}
    monthly_period = monthly.get("period", {})
    lines.append(f"Serie mensual por fecha de firma · Fuente: {monthly.get('source') or 'No informada'} · Período: {monthly_period.get('startInclusive')} a {monthly_period.get('endExclusive')}")
    for row in monthly.get("aggregateRows", [])[:36]:
        lines.append(f"{row.get('month')}: {row.get('contractCount')} contratos · mediana COP={row.get('medianCop')} · total COP={row.get('totalCop')}")
    lines.append("Adjudicatarios e importes son descriptivos; no son recomendaciones ni predicciones.")
    docs = draft.get("documentRequirements") or {}
    lines.append("Pliegos: " + str(docs.get("warning") or "No hay pliegos oficiales cargados."))
    for document in docs.get("documents", [])[:5]:
        lines.append(f"Documento v{document.get('version')} SHA-256 {document.get('sha256')}")
        for requirement in document.get("requirements", [])[:20]:
            lines.append(f"Página {requirement.get('page')}: {requirement.get('fragment')}")
    evidence = draft.get("evidence", {})
    lines.extend([f"Fuente: {evidence.get('source') or 'No informada'}",
                  f"Consultado: {evidence.get('retrievedAt') or 'No informado'}",
                  f"SHA-256 del registro: {evidence.get('rawSha256') or 'No informado'}"])
    if draft.get("syntheticCompany"):
        lines.append("La información empresarial utilizada es ficticia.")
    lines.extend(draft.get("limitations", []))
    sections = _proposal_sections(draft)
    if sections:
        lines.extend(["Secciones narrativas de postulación · borrador interno",
                      "Revisión humana obligatoria. No habilita ni envía una oferta."])
        for section in sections:
            lines.extend([section["title"], "Estado: " + section["status"],
                          section["content"] or "Plantilla vacía; no se generó contenido."])
            if section["reason"]:
                lines.append("Motivo: " + section["reason"])
            lines.extend("Fuente: " + _source_label(source) for source in section["sources"])
            if section["humanReviewRequired"]:
                lines.append("Requiere revisión humana.")
    for line in lines:
        paragraph = ET.SubElement(body, f"{{{namespace}}}p")
        run = ET.SubElement(paragraph, f"{{{namespace}}}r")
        text = ET.SubElement(run, f"{{{namespace}}}t")
        text.text = _clean_text(line)
    ET.SubElement(body, f"{{{namespace}}}sectPr")
    content_types = ('<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>')
    relationships = ('<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>')
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr("word/document.xml", ET.tostring(document, encoding="utf-8", xml_declaration=True))
    return output.getvalue()


def render_proposal_packet_xlsx(draft: dict) -> bytes:
    """Create an internal workbook with official, company and market evidence."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    def cell(value):
        value = _clean_text("" if value is None else value)
        return "'" + value if value.startswith(("=", "+", "-", "@")) else value

    workbook = Workbook()
    summary = workbook.active
    summary.title = "Resumen"
    summary.append(["Expediente interno de preparación", "No es oferta para presentar"])
    if draft.get("syntheticDemo"):
        summary.append(["DEMOSTRACIÓN CON DATOS FICTICIOS", "No acredita elegibilidad"])
    summary["A1"].font = Font(bold=True)
    official = draft.get("officialCheck", {})
    for label, value in [
        ("Proceso", draft.get("processId")), ("Título", draft.get("title")),
        ("Entidad", draft.get("entity")), ("Presupuesto COP", draft.get("budgetCop")),
        ("Estado oficial", official.get("sourceStatus")), ("Vigencia", official.get("status")),
        ("Fase", official.get("phase")), ("Publicado", official.get("publishedAt")),
        ("Fecha de recepción", official.get("deadlineAt")), ("Verificado en", official.get("checkedAt")),
        ("Presentación permitida", "No"), ("Datos empresariales sintéticos", "Sí" if draft.get("syntheticCompany") else "No"),
    ]:
        summary.append([cell(label), cell(value)])
    summary.column_dimensions["A"].width = 34
    summary.column_dimensions["B"].width = 80

    assessment = draft.get("companyAssessment") or {}
    dimensions = assessment.get("dimensions", {}) if isinstance(assessment, dict) else {}
    for name, rows in [
        ("Finanzas", [["Período", dimensions.get("finances", {}).get("latestPeriod")],
                      ["Registros", dimensions.get("finances", {}).get("latestRecordCount")],
                      ["Rango liquidez COP", json.dumps(dimensions.get("finances", {}).get("liquidityCopRange"), ensure_ascii=False)],
                      ["Rango límite proyecto COP", json.dumps(dimensions.get("finances", {}).get("projectLimitCopRange"), ensure_ascii=False)],
                      ["Registros con liquidez >= presupuesto", dimensions.get("finances", {}).get("recordsWithLiquidityAtLeastBudget")],
                      ["Saldo de caja conocido", "Sí" if dimensions.get("finances", {}).get("cashBalanceIsKnown") else "No"],
                      ["Interpretación", dimensions.get("finances", {}).get("interpretation")]]),
        ("Capacidad", [["Período", dimensions.get("operationalCapacity", {}).get("latestPeriod")],
                       ["Filas de capacidad vigente", dimensions.get("operationalCapacity", {}).get("currentCapacityRecords")],
                       ["Personas declaradas (suma de filas)", dimensions.get("operationalCapacity", {}).get("declaredPeopleAcrossRows")],
                       ["Roles declarados", "; ".join(dimensions.get("operationalCapacity", {}).get("declaredRoles", []))],
                       ["Roles con términos de seguridad", "; ".join(dimensions.get("operationalCapacity", {}).get("rolesWithSecurityTerms", []))],
                       ["Inicio mínimo (rango días)", json.dumps(dimensions.get("operationalCapacity", {}).get("earliestStartDaysRange"), ensure_ascii=False)],
                       ["Interpretación", dimensions.get("operationalCapacity", {}).get("interpretation")]]),
        ("Experiencia", [["UNSPSC oportunidad", dimensions.get("experience", {}).get("opportunityUnspsc")],
                         ["Perfil declara código exacto", dimensions.get("experience", {}).get("profileDeclaresExactUnspsc")],
                         ["Experiencias exactas declaradas", dimensions.get("experience", {}).get("declaredRecordsWithExactUnspsc")],
                         ["Experiencias declaradas total", dimensions.get("experience", {}).get("declaredRecordsTotal")],
                         ["Advertencia", dimensions.get("experience", {}).get("interpretation")]]),
    ]:
        sheet = workbook.create_sheet(name)
        sheet.append(["Dato", "Valor"])
        sheet["A1"].font = Font(bold=True)
        for row in rows:
            sheet.append([cell(row[0]), cell(row[1])])
        sheet.column_dimensions["A"].width = 42
        sheet.column_dimensions["B"].width = 95

    comparables = draft.get("historicalComparables") or {}
    market = workbook.create_sheet("Comparables")
    market.append(["Resumen agregado SECOP", "Valor"])
    market["A1"].font = Font(bold=True)
    period = comparables.get("period", {}) if isinstance(comparables, dict) else {}
    filters = comparables.get("filters", {}) if isinstance(comparables, dict) else {}
    process = comparables.get("processes", {}) if isinstance(comparables, dict) else {}
    for label, value in [("Estado de consulta", comparables.get("status")),
                         ("Fecha inicial inclusiva", period.get("startInclusive")),
                         ("Fecha final exclusiva", period.get("endExclusive")),
                         ("UNSPSC", filters.get("unspsc")), ("Tipo contractual", filters.get("contractType")),
                         ("Procesos etiquetados únicos", process.get("uniqueProcessesWithLabel")),
                         ("Adjudicación descriptiva", process.get("descriptiveAdjudicationShare")),
                         ("No es probabilidad de ganar", comparables.get("prediction", {}).get("reason") if isinstance(comparables, dict) else None),
                         ("Fuente de procesos", process.get("source"))]:
        market.append([cell(label), cell(value)])
    market.append(["Tipo de contrato", "Cantidad", "Media COP", "Mediana COP", "Mínimo COP", "Máximo COP", "Fuente"])
    for row in comparables.get("contracts", {}).get("aggregateRows", [])[:50] if isinstance(comparables, dict) else []:
        market.append([cell(row.get("contractType")), cell(row.get("count")), cell(row.get("meanCop")),
                       cell(row.get("medianCop")), cell(row.get("minCop")), cell(row.get("maxCop")),
                       cell(comparables.get("contracts", {}).get("source"))])
    suppliers = comparables.get("contracts", {}).get("topAwardedSuppliers", {}) if isinstance(comparables, dict) else {}
    supplier_period = suppliers.get("period", {})
    market.append([])
    market.append(["Adjudicatarios previos · agregado descriptivo", "Contratos", "Mediana COP", "Total COP", "Fuente", "Período"])
    for row in suppliers.get("aggregateRows", [])[:10]:
        market.append([cell(row.get("supplierName")), cell(row.get("contractCount")),
                       cell(row.get("medianCop")), cell(row.get("totalCop")), cell(suppliers.get("source")),
                       cell(str(supplier_period.get("startInclusive")) + " a " + str(supplier_period.get("endExclusive")))])
    monthly = comparables.get("contracts", {}).get("monthlyAwards", {}) if isinstance(comparables, dict) else {}
    monthly_period = monthly.get("period", {})
    market.append([])
    market.append(["Serie mensual por fecha de firma", "Contratos", "Mediana COP", "Total COP", "Fuente", "Período"])
    for row in monthly.get("aggregateRows", [])[:36]:
        market.append([cell(row.get("month")), cell(row.get("contractCount")),
                       cell(row.get("medianCop")), cell(row.get("totalCop")), cell(monthly.get("source")),
                       cell(str(monthly_period.get("startInclusive")) + " a " + str(monthly_period.get("endExclusive")))])
    market.append(["Nota", "Estos adjudicatarios y valores son descriptivos, no recomendaciones ni predicciones."])
    market.column_dimensions["A"].width = 48
    for column in "BCDEFG":
        market.column_dimensions[column].width = 30

    pending = workbook.create_sheet("Pendientes")
    pending.append(["Pendiente o requisito", "Estado"])
    pending["A1"].font = Font(bold=True)
    for value in draft.get("missingFields", []):
        pending.append([cell(value), "Por verificar"])
    docs = draft.get("documentRequirements") or {}
    for document in docs.get("documents", []):
        for requirement in document.get("requirements", []):
            pending.append([cell(requirement.get("fragment")), "Pág. %s · candidato por revisar" % requirement.get("page")])
    pending.column_dimensions["A"].width = 100
    pending.column_dimensions["B"].width = 40

    sections = _proposal_sections(draft)
    if sections:
        narrative = workbook.create_sheet("Propuesta narrativa")
        narrative.append(["Secciones narrativas · borrador interno", "Estado", "Contenido", "Motivo", "Fuentes", "Revisión humana"])
        narrative["A1"].font = Font(bold=True)
        for section in sections:
            narrative.append([cell(section["title"]), cell(section["status"]),
                              cell(section["content"] or "Plantilla vacía; no se generó contenido."),
                              cell(section["reason"]),
                              cell("\n".join(_source_label(source) for source in section["sources"])),
                              "Sí" if section["humanReviewRequired"] else "No"])
        narrative.column_dimensions["A"].width = 32
        narrative.column_dimensions["B"].width = 20
        narrative.column_dimensions["C"].width = 100
        narrative.column_dimensions["D"].width = 60
        narrative.column_dimensions["E"].width = 80
        narrative.column_dimensions["F"].width = 20

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def render_internal_draft_zip(draft: dict) -> bytes:
    """Package internal-only partial artifacts with a checksum manifest."""
    import json
    from zipfile import ZIP_DEFLATED, ZipFile

    files = {"interno/borrador_parcial.pdf": render_partial_draft_pdf(draft),
             "interno/borrador_parcial.docx": render_partial_draft_docx(draft),
             "interno/evaluacion.xlsx": render_proposal_packet_xlsx(draft),
             "interno/evidencia.json": json.dumps(draft.get("evidence", {}), ensure_ascii=False,
                                                   sort_keys=True, indent=2).encode("utf-8")}
    if "proposalSections" in draft:
        files["interno/secciones_propuesta.json"] = json.dumps({
            "status": draft.get("narrativeStatus"),
            "syntheticDemo": bool(draft.get("syntheticDemo")),
            "modelInvoked": draft.get("modelInvoked", False),
            "submissionAllowed": False,
            "sections": _proposal_sections(draft),
        }, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    manifest = {"status": "expediente_interno_de_preparacion", "submissionAllowed": False,
                "syntheticDemo": bool(draft.get("syntheticDemo")),
                "processId": draft.get("processId"),
                "files": [{"path": name, "sha256": sha256(content).hexdigest()} for name, content in files.items()]}
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    return output.getvalue()
