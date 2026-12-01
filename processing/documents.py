"""Local PDF extraction and explicit, non-LLM report generation."""
from hashlib import sha256
from io import BytesIO
import json
from xml.sax.saxutils import escape

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_PAGES = 100
NARRATIVE_SECTION_TEMPLATE = (
    ("executive_summary", "Resumen ejecutivo"),
    ("technical_approach", "Enfoque técnico"),
    ("operational_plan", "Plan operativo"),
    ("relevant_experience", "Experiencia relevante"),
    ("commercial_conditions", "Condiciones comerciales"),
)

_NAVY = colors.HexColor("#0F4C81")
_SLATE_DARK = colors.HexColor("#0F172A")
_SLATE_TEXT = colors.HexColor("#334155")
_SLATE_MUTED = colors.HexColor("#64748B")
_BORDER = colors.HexColor("#CBD5E1")
_SURFACE_HEADER = colors.HexColor("#F1F5F9")
_WARN_BG = colors.HexColor("#FEF3C7")
_WARN_BORDER = colors.HexColor("#F59E0B")
_WARN_TEXT = colors.HexColor("#78350F")


class DocumentError(ValueError):
    pass


def _clean_text(value):
    text = str(value)
    return "".join(character for character in text if character in "\t\n\r"
                   or 0x20 <= ord(character) <= 0xD7FF
                   or 0xE000 <= ord(character) <= 0xFFFD
                   or 0x10000 <= ord(character) <= 0x10FFFF)


def _format_cop(value, fallback="No informado"):
    if value in (None, ""):
        return fallback
    try:
        amount = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return str(value)
    return f"${amount:,.0f} COP".replace(",", ".")


def _format_cop_range(rng, fallback="No informado"):
    if not isinstance(rng, dict):
        return fallback
    low = rng.get("min")
    high = rng.get("max")
    if low in (None, "") and high in (None, ""):
        return fallback
    if low == high:
        return _format_cop(low, fallback)
    return f"{_format_cop(low, fallback)} a {_format_cop(high, fallback)}"


def _format_num_range(rng, unit="", fallback="No informado"):
    if not isinstance(rng, dict):
        return fallback
    low = rng.get("min")
    high = rng.get("max")
    if low in (None, "") and high in (None, ""):
        return fallback
    suffix = f" {unit}" if unit else ""
    if str(low) == str(high):
        return f"{low}{suffix}"
    return f"{low} a {high}{suffix}"


def _status_label(value, fallback="Por verificar"):
    mapping = {
        "vigente": "Vigente",
        "no_publicado": "Borrador (no publicado)",
        "plazo_vencido": "Plazo vencido",
        "cerrado": "Cerrado",
        "indeterminada": "Indeterminada",
        "demo_only": "Demostración con datos ficticios",
        "synthetic_unverified": "Datos sintéticos (requiere verificación)",
        "preliminary_unverified": "Datos declarados (requiere validación)",
        "real_company": "Datos empresariales declarados",
        "borrador_para_revision_humana": "Borrador para revisión humana",
        "ready_for_review": "Lista para revisión",
        "empty_needs_review": "Pendiente de completar manualmente",
        "blocked": "Bloqueada",
        "available": "Pliegos cargados y versionados",
        "missing": "Sin pliegos cargados",
    }
    key = str(value or "").strip()
    if not key:
        return fallback
    return mapping.get(key.casefold(), mapping.get(key, key))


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


_PENDING = "[Completar por representante legal]"


def build_secop_presentation_letter(draft: dict) -> str:
    """Formato 1 (modelo Colombia Compra Eficiente). Only verified fields are prefilled."""
    synthetic = bool(draft.get("syntheticCompany") or draft.get("syntheticDemo"))
    profile = draft.get("companyProfile") or {}
    company_name = profile.get("razon_social") or _PENDING
    if synthetic and profile.get("razon_social"):
        company_name += " (DATOS FICTICIOS DE DEMOSTRACIÓN)"
    lines = [
        "BORRADOR INTERNO DE PREPARACIÓN — NO FIRMADO NI PRESENTADO EN SECOP",
        "",
        "FORMATO 1 – CARTA DE PRESENTACIÓN DE LA OFERTA",
        "(Modelo Colombia Compra Eficiente · SECOP II)",
        "",
        f"Ciudad y fecha: {_PENDING}",
        "",
        "Señores",
        str(draft.get("entity") or "[Nombre de la Entidad Estatal]"),
        f"Dirección: {_PENDING}",
        "",
        f"Referencia: Proceso de Contratación No. {draft.get('processId') or '[Número del proceso]'}",
        f"Objeto: {draft.get('title') or '[Objeto del contrato]'}",
        f"Presupuesto oficial publicado: {_format_cop(draft.get('budgetCop'))}",
        "",
        "Respetados señores:",
        "",
        f"El suscrito {_PENDING}, identificado con cédula de ciudadanía No. {_PENDING}, obrando en calidad "
        f"de Representante Legal de {company_name}, presenta propuesta seria, formal e irrevocable para participar "
        "en el proceso de la referencia, de conformidad con el Pliego de Condiciones, las Adendas y los demás "
        "documentos del proceso.",
        "",
        "Declaro bajo la gravedad del juramento:",
        "1. Que conozco y acepto el Pliego de Condiciones, los Estudios Previos, la Matriz de Riesgos, las Adendas y demás documentos del Proceso.",
        "2. Que estoy facultado para suscribir y presentar la oferta y, en caso de adjudicación, firmar el contrato.",
        "3. Que la Oferta Técnica y la Oferta Económica se adjuntan o diligencian conforme a la plataforma SECOP II y hacen parte integral de esta propuesta.",
        "4. Que ni el proponente ni sus integrantes o administradores están incursos en inhabilidades, incompatibilidades o conflictos de interés (Ley 80 de 1993, Ley 1150 de 2007 y normas concordantes).",
        "5. Que la información y los documentos aportados para acreditar requisitos habilitantes y factores de evaluación son veraces.",
        "6. Que el proponente está al día en aportes al Sistema de Seguridad Social Integral y parafiscales (art. 50 Ley 789 de 2002 y Ley 828 de 2003).",
        "7. Que la oferta económica se formula de manera independiente en el Sobre 2, no es artificialmente baja y cubre los costos directos e indirectos de la ejecución.",
        "8. Que conozco y asumo los riesgos previsibles asignados al contratista en la Matriz de Riesgos, y reconozco las consecuencias legales por inexactitud conforme al art. 442 del Código Penal.",
        "9. Que los recursos de ejecución provienen de actividades lícitas, suscribo el compromiso anticorrupción y otorgo a la oferta vigencia mínima de noventa (90) días calendario.",
        "10. Que me someto a la Constitución y leyes de la República de Colombia y acepto notificaciones electrónicas a través de SECOP II.",
        "",
        "Atentamente,",
        "",
        "_______________________________________",
        "Firma del Representante Legal / Proponente",
        f"Nombre: {_PENDING}",
        f"Cédula de ciudadanía: {_PENDING}",
        f"NIT / RUT: {_PENDING}",
        f"Correo electrónico de notificación: {_PENDING}",
        f"Teléfono: {_PENDING}",
    ]
    if synthetic:
        lines.insert(1, "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS. No acredita elegibilidad.")
    return "\n".join(lines)


def build_secop_checklist_rows(draft: dict) -> list:
    """Map the internal packet to the SECOP II submission blocks (Formato 1, A1–A4, B, C)."""
    dims = (draft.get("companyAssessment") or {}).get("dimensions", {}) or {}
    finance = dims.get("finances", {}) or {}
    experience = dims.get("experience", {}) or {}
    docs = draft.get("documentRequirements") or {}
    sections = _proposal_sections(draft)
    ready = sum(1 for s in sections if s["content"].strip())
    unspsc = experience.get("opportunityUnspsc") or "No identificado"

    def amount(value):
        try:
            return float(str(value).replace(",", ""))
        except (TypeError, ValueError):
            return None

    budget = amount(draft.get("budgetCop"))
    limit_max = amount((finance.get("projectLimitCopRange") or {}).get("max"))
    if budget is not None and limit_max is not None:
        fin_state = "Límite declarado cubre el presupuesto" if limit_max >= budget else "Límite declarado inferior al presupuesto"
    else:
        fin_state = "Sin datos suficientes"
    exact = experience.get("declaredRecordsWithExactUnspsc") or 0
    return [
        {"Bloque": "Formato 1", "Componente SECOP II": "Carta de Presentación de la Oferta (CCE)",
         "Estado actual": "Borrador generado con campos por completar",
         "Evidencia disponible": "Proceso, entidad, objeto y presupuesto desde SECOP",
         "Acción requerida": "Diligenciar datos del representante legal y firmar"},
        {"Bloque": "Bloque A1", "Componente SECOP II": "Habilitantes · Capacidad jurídica y parafiscales",
         "Estado actual": "Por verificar",
         "Evidencia disponible": "No se cargan documentos legales en el sistema",
         "Acción requerida": "Cámara de Comercio, cédula, RUT, Formato 6 CCE y garantía de seriedad si aplica"},
        {"Bloque": "Bloque A2", "Componente SECOP II": "Habilitantes · RUP y clasificación UNSPSC",
         "Estado actual": "Código en perfil declarado" if experience.get("profileDeclaresExactUnspsc") else "Código no declarado en perfil",
         "Evidencia disponible": f"UNSPSC del proceso: {unspsc}",
         "Acción requerida": "Confirmar RUP vigente y en firme con la clasificación exigida"},
        {"Bloque": "Bloque A3", "Componente SECOP II": "Habilitantes · Capacidad financiera y organizacional",
         "Estado actual": fin_state,
         "Evidencia disponible": f"Liquidez {_format_cop_range(finance.get('liquidityCopRange'))}; límite {_format_cop_range(finance.get('projectLimitCopRange'))}",
         "Acción requerida": "Verificar indicadores del RUP (liquidez, endeudamiento, cobertura, rentabilidad) contra el pliego"},
        {"Bloque": "Bloque A4", "Componente SECOP II": "Habilitantes · Experiencia",
         "Estado actual": f"{exact} contratos declarados con UNSPSC exacto",
         "Evidencia disponible": f"{experience.get('declaredRecordsTotal') or 0} experiencias declaradas en total",
         "Acción requerida": "Reunir certificaciones/actas y validar valor en SMMLV y fechas exigidas"},
        {"Bloque": "Bloque B", "Componente SECOP II": "Oferta técnica (sin valores económicos)",
         "Estado actual": f"{ready}/{len(sections) or 5} secciones redactadas para revisión",
         "Evidencia disponible": str(docs.get("warning") or "Sin pliegos oficiales cargados"),
         "Acción requerida": "Ajustar al anexo técnico; no incluir precios para respetar la reserva de la oferta económica"},
        {"Bloque": "Bloque C", "Componente SECOP II": "Oferta económica (cuestionario electrónico SECOP II)",
         "Estado actual": "Sin precio definido",
         "Evidencia disponible": f"Presupuesto oficial: {_format_cop(draft.get('budgetCop'))}",
         "Acción requerida": "Costear con el simulador y asegurar que el valor del cuestionario coincida exactamente con el soporte"},
    ]


def _source_label(source):
    src = str(source.get("source") or "fuente no indicada")
    if src.startswith("empresa:"):
        src = "Empresa (" + src.split(":", 1)[1] + ")"
    elif src == "pliego_versionado":
        src = "Pliego oficial"
    parts = [src]
    if source.get("page") is not None:
        parts.append(f"pág. {source['page']}")
    if source.get("recordId"):
        parts.append(f"reg. {source['recordId']}")
    if source.get("sha256"):
        parts.append(f"SHA-256 {str(source['sha256'])[:16]}…")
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
    from openpyxl.styles import Alignment, Font, PatternFill

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Escenario interno"
    sheet.append(["Simulación interna", "Valores en COP salvo margen"])
    for col in ("A1", "B1"):
        sheet[col].font = Font(bold=True, color="FFFFFF")
        sheet[col].fill = PatternFill("solid", fgColor="0F4C81")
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
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet.column_dimensions["A"].width = 24
    sheet.column_dimensions["B"].width = 78
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _pdf_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("SecopTitle", parent=base["Title"], fontSize=17, leading=21,
                                textColor=_NAVY, alignment=0, spaceAfter=4),
        "subtitle": ParagraphStyle("SecopSub", parent=base["Normal"], fontSize=9.5, leading=13,
                                   textColor=_SLATE_MUTED, spaceAfter=8),
        "h2": ParagraphStyle("SecopH2", parent=base["Heading2"], fontSize=12, leading=15,
                             textColor=_NAVY, spaceBefore=10, spaceAfter=5),
        "h3": ParagraphStyle("SecopH3", parent=base["Heading3"], fontSize=10.5, leading=14,
                             textColor=_SLATE_DARK, spaceBefore=7, spaceAfter=3),
        "body": ParagraphStyle("SecopBody", parent=base["BodyText"], fontSize=9.5, leading=13.5,
                               textColor=_SLATE_TEXT, spaceAfter=3),
        "cell_bold": ParagraphStyle("SecopCellBold", parent=base["BodyText"], fontSize=9, leading=12,
                                    textColor=_SLATE_DARK),
        "cell": ParagraphStyle("SecopCell", parent=base["BodyText"], fontSize=9, leading=12,
                               textColor=_SLATE_TEXT),
        "muted": ParagraphStyle("SecopMuted", parent=base["Normal"], fontSize=8.2, leading=11,
                                textColor=_SLATE_MUTED, spaceAfter=3),
        "callout": ParagraphStyle("SecopCallout", parent=base["Normal"], fontSize=9.2, leading=13,
                                  textColor=_WARN_TEXT),
    }


def _pdf_table(rows, col_widths, has_header=False):
    table = Table(rows, colWidths=col_widths, repeatRows=1 if has_header else 0)
    commands = [
        ("BOX", (0, 0), (-1, -1), 0.6, _BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, _BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]
    if has_header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), _SURFACE_HEADER))
        for r_idx in range(1, len(rows)):
            if r_idx % 2 == 0:
                commands.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.HexColor("#F8FAFC")))
    else:
        commands.append(("BACKGROUND", (0, 0), (0, -1), _SURFACE_HEADER))
    table.setStyle(TableStyle(commands))
    return table


def render_partial_draft_pdf(draft: dict) -> bytes:
    output = BytesIO()
    styles = _pdf_styles()

    def safe(value):
        return escape(_clean_text(value if value not in (None, "") else "No informado"))

    def p(text, key="body"):
        return Paragraph(text, styles[key])

    story = [
        p("SECOP Intelligence · Expediente de Propuesta", "title"),
        p("Documento interno de preparación y análisis. No es una oferta pública ni se presenta en SECOP.", "subtitle"),
    ]
    if draft.get("syntheticDemo") or draft.get("syntheticCompany"):
        banner = Table(
            [[p("<b>DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS.</b> No acredita elegibilidad ni reemplaza la revisión jurídica o financiera.", "callout")]],
            colWidths=[511],
        )
        banner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _WARN_BG),
            ("BOX", (0, 0), (-1, -1), 0.8, _WARN_BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ]))
        story.extend([banner, Spacer(1, 8)])

    official = draft.get("officialCheck") or {}
    story.append(p("1. Ficha oficial del proceso", "h2"))
    process_rows = [
        [p("<b>Proceso</b>", "cell_bold"), p(safe(draft.get("processId")), "cell")],
        [p("<b>Título</b>", "cell_bold"), p(safe(draft.get("title")), "cell")],
        [p("<b>Entidad</b>", "cell_bold"), p(safe(draft.get("entity")), "cell")],
        [p("<b>Presupuesto oficial</b>", "cell_bold"), p(safe(_format_cop(draft.get("budgetCop"))), "cell")],
        [p("<b>Estado en la fuente</b>", "cell_bold"), p(safe(draft.get("sourceStatus")), "cell")],
        [p("<b>Vigencia oficial</b>", "cell_bold"), p(safe(_status_label(official.get("status") or draft.get("vigency"), "Indeterminada")), "cell")],
        [p("<b>Fase / Publicado</b>", "cell_bold"), p(f"{safe(official.get('phase'))} · {safe(official.get('publishedAt'))}", "cell")],
        [p("<b>Fecha de recepción</b>", "cell_bold"), p(safe(official.get("deadlineAt")), "cell")],
        [p("<b>Consultado</b>", "cell_bold"), p(safe(official.get("checkedAt")), "cell")],
    ]
    story.append(_pdf_table(process_rows, [145, 366]))
    if not draft.get("submissionAllowed"):
        story.append(Spacer(1, 5))
        story.append(p("<b>Control de envío:</b> No hay autorización para presentar una oferta.", "muted"))

    assessment = draft.get("companyAssessment") or {}
    dimensions = assessment.get("dimensions", {}) if isinstance(assessment, dict) else {}
    finance = dimensions.get("finances", {})
    capacity = dimensions.get("operationalCapacity", {})
    experience = dimensions.get("experience", {})
    story.append(p("2. Evaluación empresarial declarada", "h2"))
    assess_rows = [
        [p("<b>Dimensión</b>", "cell_bold"), p("<b>Detalle declarado</b>", "cell_bold")],
        [p("Origen de datos", "cell_bold"), p(safe(_status_label(assessment.get("status"), "Por verificar")), "cell")],
        [p("Finanzas", "cell_bold"), p(
            f"Corte {safe(finance.get('latestPeriod'))} ({safe(finance.get('latestRecordCount', 0))} registros) · "
            f"Liquidez: {safe(_format_cop_range(finance.get('liquidityCopRange')))} · "
            f"Límite por proyecto: {safe(_format_cop_range(finance.get('projectLimitCopRange')))}",
            "cell",
        )],
        [p("Capacidad operativa", "cell_bold"), p(
            f"Corte {safe(capacity.get('latestPeriod'))} · Personal declarado: {safe(capacity.get('declaredPeopleAcrossRows', 0))} personas · "
            f"Inicio mínimo: {safe(_format_num_range(capacity.get('earliestStartDaysRange'), 'días'))}",
            "cell",
        )],
        [p("Experiencia UNSPSC", "cell_bold"), p(
            f"Código {safe(experience.get('opportunityUnspsc'))} · "
            f"Registros exactos: {safe(experience.get('declaredRecordsWithExactUnspsc', 0))} de {safe(experience.get('declaredRecordsTotal', 0))}",
            "cell",
        )],
    ]
    story.append(_pdf_table(assess_rows, [145, 366], has_header=True))
    for warning in assessment.get("missingEvidence", []) if isinstance(assessment, dict) else []:
        story.append(p("• " + safe(warning), "body"))

    sections = _proposal_sections(draft)
    if sections:
        story.append(p("3. Propuesta narrativa estructurada (borrador interno)", "h2"))
        story.append(p("Revisión humana obligatoria. No acredita habilitación ni envía una oferta.", "muted"))
        for section in sections:
            story.append(p(f"{safe(section['title'])} — <font color='#64748B'>{safe(_status_label(section['status']))}</font>", "h3"))
            if section["content"].strip():
                story.append(p(safe(section["content"]).replace("\n", "<br/>"), "body"))
            else:
                story.append(p("Plantilla vacía; no se generó contenido.", "body"))
            if section["reason"]:
                story.append(p("<b>Nota:</b> " + safe(section["reason"]), "muted"))
            if section["sources"]:
                story.append(p("<b>Fuentes:</b> " + safe("; ".join(_source_label(source) for source in section["sources"])), "muted"))
            if section["humanReviewRequired"]:
                story.append(p("Requiere revisión humana antes de usar en documentos finales.", "muted"))

    story.append(p("Estructura de presentación SECOP II (Colombia Compra Eficiente)", "h2"))
    checklist = [[p("<b>Bloque</b>", "cell_bold"), p("<b>Componente</b>", "cell_bold"),
                  p("<b>Estado</b>", "cell_bold"), p("<b>Acción requerida</b>", "cell_bold")]]
    for row in build_secop_checklist_rows(draft):
        checklist.append([p(safe(row["Bloque"]), "cell"), p(safe(row["Componente SECOP II"]), "cell"),
                          p(safe(row["Estado actual"]), "cell"), p(safe(row["Acción requerida"]), "cell")])
    story.append(_pdf_table(checklist, [62, 140, 130, 179], has_header=True))
    story.append(p("Formato 1 · Carta de presentación de la oferta (borrador)", "h3"))
    for line in build_secop_presentation_letter(draft).splitlines():
        story.append(p(safe(line) if line.strip() else "&nbsp;", "body"))

    comparables = draft.get("historicalComparables") or {}
    story.append(p("4. Contratos comparables SECOP (resumen descriptivo)", "h2"))
    filters = comparables.get("filters", {}) if isinstance(comparables, dict) else {}
    period = comparables.get("period", {}) if isinstance(comparables, dict) else {}
    process_stats = comparables.get("processes", {}) if isinstance(comparables, dict) else {}
    story.append(p(
        f"<b>UNSPSC / tipo:</b> {safe(filters.get('unspsc'))} / {safe(filters.get('contractType'))} · "
        f"<b>Período:</b> {safe(period.get('startInclusive'))} a {safe(period.get('endExclusive'))} (fin exclusivo)",
        "body",
    ))
    story.append(p(
        f"<b>Procesos etiquetados:</b> {safe(process_stats.get('uniqueProcessesWithLabel'))} · "
        f"<b>Proporción descriptiva adjudicada:</b> {safe(process_stats.get('descriptiveAdjudicationShare'))}",
        "body",
    ))
    agg_rows = comparables.get("contracts", {}).get("aggregateRows", [])[:10] if isinstance(comparables, dict) else []
    if agg_rows:
        comp_table = [[p("<b>Tipo contractual</b>", "cell_bold"), p("<b>Cant.</b>", "cell_bold"),
                       p("<b>Mediana COP</b>", "cell_bold"), p("<b>Rango COP</b>", "cell_bold")]]
        for row in agg_rows:
            comp_table.append([
                p(safe(row.get("contractType")), "cell"),
                p(safe(row.get("count")), "cell"),
                p(safe(_format_cop(row.get("medianCop"))), "cell"),
                p(f"{safe(_format_cop(row.get('minCop')))} – {safe(_format_cop(row.get('maxCop')))}", "cell"),
            ])
        story.append(_pdf_table(comp_table, [170, 55, 130, 156], has_header=True))

    suppliers = comparables.get("contracts", {}).get("topAwardedSuppliers", {}) if isinstance(comparables, dict) else {}
    supplier_period = suppliers.get("period", {})
    story.append(p("Adjudicatarios previos · agregado descriptivo", "h3"))
    story.append(p(
        f"Fuente: {safe(suppliers.get('source'))} · Período: {safe(supplier_period.get('startInclusive'))} a {safe(supplier_period.get('endExclusive'))}",
        "muted",
    ))
    sup_rows = suppliers.get("aggregateRows", [])[:10]
    if sup_rows:
        sup_table = [[p("<b>Adjudicatario</b>", "cell_bold"), p("<b>Contratos</b>", "cell_bold"),
                      p("<b>Mediana COP</b>", "cell_bold"), p("<b>Total COP</b>", "cell_bold")]]
        for row in sup_rows:
            sup_table.append([
                p(safe(row.get("supplierName")), "cell"),
                p(safe(row.get("contractCount")), "cell"),
                p(safe(_format_cop(row.get("medianCop"))), "cell"),
                p(safe(_format_cop(row.get("totalCop"))), "cell"),
            ])
        story.append(_pdf_table(sup_table, [205, 66, 120, 120], has_header=True))

    monthly = comparables.get("contracts", {}).get("monthlyAwards", {}) if isinstance(comparables, dict) else {}
    monthly_period = monthly.get("period", {})
    story.append(p("Serie mensual por fecha de firma", "h3"))
    story.append(p(
        f"Fuente: {safe(monthly.get('source'))} · Período: {safe(monthly_period.get('startInclusive'))} a {safe(monthly_period.get('endExclusive'))}",
        "muted",
    ))
    for row in monthly.get("aggregateRows", [])[:36]:
        story.append(p(
            f"• {safe(row.get('month'))}: {safe(row.get('contractCount'))} contratos · "
            f"mediana {safe(_format_cop(row.get('medianCop')))} · total {safe(_format_cop(row.get('totalCop')))}",
            "body",
        ))
    story.append(p(
        "Estos adjudicatarios y valores son descriptivos; no son recomendaciones ni predicciones. "
        "La proporción de procesos adjudicados tampoco es probabilidad de ganar para esta empresa.",
        "muted",
    ))

    docs = draft.get("documentRequirements") or {}
    story.append(p("5. Pliegos, pendientes y trazabilidad", "h2"))
    story.append(p(safe(docs.get("warning") or "No hay pliegos oficiales cargados."), "body"))
    for document in docs.get("documents", [])[:5]:
        story.append(p(f"Documento v{safe(document.get('version'))} · SHA-256 {safe(document.get('sha256'))}", "body"))
        for requirement in document.get("requirements", [])[:20]:
            story.append(p(f"• Pág. {safe(requirement.get('page'))}: {safe(requirement.get('fragment'))}", "body"))

    story.append(p("Información pendiente por verificar", "h3"))
    for item in draft.get("missingFields", []):
        story.append(p("• " + safe(item), "body"))

    evidence = draft.get("evidence", {})
    story.append(p("Fuente y trazabilidad", "h3"))
    for label, key in [("Fuente", "source"), ("Consultado", "retrievedAt"), ("SHA-256 de registro", "rawSha256")]:
        story.append(p(f"<b>{label}:</b> {safe(evidence.get(key))}", "body"))
    for limitation in draft.get("limitations", []):
        story.append(p("• " + safe(limitation), "body"))
    if draft.get("syntheticCompany"):
        story.append(p("La información empresarial utilizada es ficticia.", "body"))

    def _draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setStrokeColor(_BORDER)
        canvas.setLineWidth(0.45)
        canvas.line(42, 34, A4[0] - 42, 34)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(_SLATE_MUTED)
        canvas.drawString(42, 22, "SECOP Intelligence · Expediente interno de preparación · No presentado en SECOP")
        canvas.drawRightString(A4[0] - 42, 22, f"Página {doc_obj.page}")
        canvas.restoreState()

    SimpleDocTemplate(output, pagesize=A4, leftMargin=42, rightMargin=42, topMargin=42, bottomMargin=48).build(
        story, onFirstPage=_draw_footer, onLaterPages=_draw_footer
    )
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


def match_requirements_against_company(candidates: list[dict], company_snapshot: dict) -> dict:
    """Cross-check extracted requirement candidates against declared company records."""
    import re
    import unicodedata

    def norm(value) -> str:
        raw = unicodedata.normalize("NFKD", str(value or "").lower())
        return "".join(ch for ch in raw if not unicodedata.combining(ch))

    def tokenize(value) -> set[str]:
        stop = {"para", "con", "los", "las", "del", "una", "uno", "unos", "unas", "sobre", "debe",
                "deben", "debera", "deberan", "como", "entre", "hasta", "segun", "mediante", "cual",
                "todo", "toda", "todos", "todas", "requisito", "obligatorio", "obligatoria", "proceso"}
        return {tok for tok in re.findall(r"[a-z0-9]{4,}", norm(value)) if tok not in stop}

    company_data = company_snapshot.get("companyData") or {}
    perfil_rows = [r.get("data", {}) for r in (company_data.get("perfil") or []) if isinstance(r, dict)]
    finance_rows = [r.get("data", {}) for r in (company_data.get("finanzas") or []) if isinstance(r, dict)]
    exec_rows = [r.get("data", {}) for r in (company_data.get("ejecucion") or []) if isinstance(r, dict)]
    exp_rows = [r.get("data", {}) for r in (company_data.get("experiencia") or []) if isinstance(r, dict)]
    inv_items = [item for item in (company_snapshot.get("inventory") or []) if isinstance(item, dict)]

    profile_text = " ".join(
        str(r.get(k) or "") for r in perfil_rows
        for k in ("razon_social", "servicios_principales", "objeto_social", "codigos_unspsc", "certificaciones")
    )
    profile_tokens = tokenize(profile_text)

    inv_entries = []
    for item in inv_items:
        label = str(item.get("name") or item.get("nombre") or item.get("sku") or "Ítem inventario")
        text = " ".join(str(v) for v in item.values() if v is not None)
        inv_entries.append((label, tokenize(text)))

    legal_markers = ("camara de comercio", "rup", "rut", "parafiscal", "seguridad social", "poliza",
                     "garantia de seriedad", "inhabilidad", "representante legal", "existencia", "firma")
    fin_markers = ("liquidez", "endeudamiento", "capital de trabajo", "patrimonio", "financiera",
                   "financiero", "cobertura de intereses", "rentabilidad")
    exp_markers = ("experiencia", "contrato", "certificacion", "acta", "unspsc", "smmlv", "smlmv")
    op_markers = ("plazo", "entrega", "dias", "cronograma", "personal", "equipo", "ans", "sla", "garantia", "mantenimiento")

    rows = []
    for cand in (candidates or [])[:100]:
        if not isinstance(cand, dict):
            continue
        fragment = str(cand.get("fragment") or "").strip()
        if not fragment:
            continue
        page = cand.get("page")
        frag_norm = norm(fragment)
        frag_tokens = tokenize(fragment)

        inv_hits = [label for label, toks in inv_entries if len(frag_tokens & toks) >= 1][:3]
        profile_hits = sorted(frag_tokens & profile_tokens)[:4]
        code_hits = [c for c in re.findall(r"\b\d{6,8}\b", frag_norm) if c in norm(profile_text) or any(c in norm(e.get("codigo_unspsc")) for e in exp_rows)]
        exp_hits = [
            str(e.get("servicio_ejecutado") or "Contrato")
            for e in exp_rows
            if (code_hits and any(c in norm(e.get("codigo_unspsc")) for c in code_hits))
            or len(frag_tokens & tokenize(e.get("servicio_ejecutado"))) >= 2
        ][:2]

        if any(m in frag_norm for m in legal_markers):
            category = "Jurídico"
            coverage = "requiere_soporte_externo"
            evidence = "Soporte jurídico externo requerido para SECOP II (no almacenado en CSV)."
        elif any(m in frag_norm for m in fin_markers):
            category = "Financiero"
            if finance_rows:
                coverage = "respaldo_parcial_declarado"
                latest = finance_rows[0]
                evidence = (
                    f"{len(finance_rows)} cortes financieros declarados (último: {latest.get('periodo_mes') or 'sin corte'}); "
                    "validar indicadores contra RUP."
                )
            else:
                coverage = "por_verificar"
                evidence = "Sin registros financieros declarados para contrastar."
        elif any(m in frag_norm for m in exp_markers) or exp_hits:
            category = "Experiencia / UNSPSC"
            if exp_hits or code_hits:
                coverage = "respaldo_parcial_declarado"
                evidence = f"Coincidencias declaradas: {', '.join(exp_hits or code_hits)} ({len(exp_rows)} contratos en historial)."
            elif exp_rows:
                coverage = "por_verificar"
                evidence = f"Hay {len(exp_rows)} experiencias declaradas; confirmar actas/SMMLV frente al pliego."
            else:
                coverage = "por_verificar"
                evidence = "Sin experiencia coincidente registrada en el CSV."
        elif inv_hits or profile_hits:
            category = "Técnico / Inventario"
            coverage = "respaldo_parcial_declarado"
            parts = []
            if inv_hits:
                parts.append("Inventario: " + ", ".join(inv_hits))
            if profile_hits:
                parts.append("Perfil/cert.: " + ", ".join(profile_hits))
            evidence = " · ".join(parts)
        elif any(m in frag_norm for m in op_markers):
            category = "Operativo / Plazo"
            if exec_rows:
                coverage = "respaldo_parcial_declarado"
                roles = [str(r.get("rol_competencia") or "") for r in exec_rows if r.get("rol_competencia")][:3]
                evidence = f"{len(exec_rows)} registros operativos declarados" + (f" ({', '.join(roles)})" if roles else "") + "; validar ANS del pliego."
            else:
                coverage = "por_verificar"
                evidence = "Validar cronograma, equipo y garantías frente al anexo técnico."
        else:
            category = "General"
            coverage = "por_verificar"
            evidence = "Requiere revisión humana contra el pliego completo."

        rows.append({
            "page": page,
            "category": category,
            "coverage": coverage,
            "companyEvidence": evidence,
            "fragment": fragment,
        })

    return {
        "rows": rows,
        "summary": {
            "total": len(rows),
            "withDeclaredSupport": sum(1 for r in rows if r["coverage"] == "respaldo_parcial_declarado"),
            "externalDocumentRequired": sum(1 for r in rows if r["coverage"] == "requiere_soporte_externo"),
            "toVerify": sum(1 for r in rows if r["coverage"] == "por_verificar"),
            "syntheticCompany": bool(company_snapshot.get("synthetic")),
            "companySha256": company_snapshot.get("sha256"),
        },
        "warning": "Cruce orientativo entre requisitos extraídos y registros empresariales declarados; no acredita habilitación ni sustituye revisión jurídica.",
    }


def render_partial_draft_docx(draft: dict) -> bytes:
    """Create a structured editable DOCX containing the internal proposal preparation packet."""
    import xml.etree.ElementTree as ET
    from zipfile import ZIP_DEFLATED, ZipFile

    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    ET.register_namespace("w", ns)
    w = lambda tag: f"{{{ns}}}{tag}"

    document = ET.Element(w("document"))
    body = ET.SubElement(document, w("body"))

    def add_para(runs, space_before="0", space_after="100", border_bottom=False, fill=None):
        p = ET.SubElement(body, w("p"))
        pPr = ET.SubElement(p, w("pPr"))
        ET.SubElement(pPr, w("spacing"), {w("before"): space_before, w("after"): space_after, w("line"): "276", w("lineRule"): "auto"})
        if border_bottom:
            pBdr = ET.SubElement(pPr, w("pBdr"))
            ET.SubElement(pBdr, w("bottom"), {w("val"): "single", w("sz"): "6", w("space"): "4", w("color"): "CBD5E1"})
        if fill:
            ET.SubElement(pPr, w("shd"), {w("val"): "clear", w("color"): "auto", w("fill"): fill})
        for text, opts in runs:
            r = ET.SubElement(p, w("r"))
            rPr = ET.SubElement(r, w("rPr"))
            ET.SubElement(rPr, w("rFonts"), {w("ascii"): "Calibri", w("hAnsi"): "Calibri"})
            if opts.get("bold"):
                ET.SubElement(rPr, w("b"))
            if opts.get("color"):
                ET.SubElement(rPr, w("color"), {w("val"): opts["color"]})
            if opts.get("size"):
                ET.SubElement(rPr, w("sz"), {w("val"): opts["size"]})
            t = ET.SubElement(r, w("t"), {"{http://www.w3.org/XML/1998/namespace}space": "preserve"})
            t.text = _clean_text(text)
        return p

    def add_title(text):
        add_para([(text, {"bold": True, "color": "0F4C81", "size": "32"})], space_after="60")

    def add_h2(text):
        add_para([(text, {"bold": True, "color": "0F4C81", "size": "24"})], space_before="220", space_after="80", border_bottom=True)

    def add_h3(text, status=None):
        runs = [(text, {"bold": True, "color": "0F172A", "size": "22"})]
        if status:
            runs.append((f"  ·  {status}", {"color": "64748B", "size": "18"}))
        add_para(runs, space_before="160", space_after="60")

    def add_kv(label, value):
        add_para([
            (f"{label}: ", {"bold": True, "color": "0F172A", "size": "20"}),
            (value, {"color": "334155", "size": "20"}),
        ], space_after="60")

    def add_bullet(text):
        add_para([("•  " + str(text), {"color": "334155", "size": "20"})], space_after="60")

    def add_table(headers, rows):
        tbl = ET.SubElement(body, w("tbl"))
        tblPr = ET.SubElement(tbl, w("tblPr"))
        ET.SubElement(tblPr, w("tblW"), {w("w"): "9200", w("type"): "dxa"})
        borders = ET.SubElement(tblPr, w("tblBorders"))
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            ET.SubElement(borders, w(side), {w("val"): "single", w("sz"): "4", w("space"): "0", w("color"): "CBD5E1"})
        cell_mar = ET.SubElement(tblPr, w("tblCellMar"))
        for side, val in (("top", "70"), ("bottom", "70"), ("left", "100"), ("right", "100")):
            ET.SubElement(cell_mar, w(side), {w("w"): val, w("type"): "dxa"})
        all_rows = [(headers, True, 0)] + [(row, False, idx) for idx, row in enumerate(rows, start=1)]
        for row_cells, is_header, row_idx in all_rows:
            tr = ET.SubElement(tbl, w("tr"))
            for cell_text in row_cells:
                tc = ET.SubElement(tr, w("tc"))
                if is_header:
                    tcPr = ET.SubElement(tc, w("tcPr"))
                    ET.SubElement(tcPr, w("shd"), {w("val"): "clear", w("color"): "auto", w("fill"): "F1F5F9"})
                elif row_idx % 2 == 0:
                    tcPr = ET.SubElement(tc, w("tcPr"))
                    ET.SubElement(tcPr, w("shd"), {w("val"): "clear", w("color"): "auto", w("fill"): "F8FAFC"})
                p = ET.SubElement(tc, w("p"))
                pPr = ET.SubElement(p, w("pPr"))
                ET.SubElement(pPr, w("spacing"), {w("before"): "40", w("after"): "40"})
                r = ET.SubElement(p, w("r"))
                rPr = ET.SubElement(r, w("rPr"))
                ET.SubElement(rPr, w("rFonts"), {w("ascii"): "Calibri", w("hAnsi"): "Calibri"})
                if is_header:
                    ET.SubElement(rPr, w("b"))
                    ET.SubElement(rPr, w("color"), {w("val"): "0F172A"})
                else:
                    ET.SubElement(rPr, w("color"), {w("val"): "334155"})
                ET.SubElement(rPr, w("sz"), {w("val"): "19"})
                t = ET.SubElement(r, w("t"), {"{http://www.w3.org/XML/1998/namespace}space": "preserve"})
                t.text = _clean_text(cell_text)

    add_title("SECOP Intelligence — Expediente interno de preparación")
    add_para([("No es una oferta y no se presenta en SECOP.", {"color": "475569", "size": "20"})], space_after="100")
    if draft.get("syntheticDemo") or draft.get("syntheticCompany"):
        add_para([("DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS. No acredita elegibilidad.", {"bold": True, "color": "78350F", "size": "20"})], space_after="140", fill="FEF3C7")
    else:
        add_para([("Revisión humana requerida antes de usar o confirmar registro.", {"bold": True, "color": "334155", "size": "19"})], space_after="120", fill="F1F5F9")

    official = draft.get("officialCheck") or {}
    add_h2("1. Ficha oficial del proceso")
    add_table(
        ["Campo", "Detalle"],
        [
            ["Proceso", str(draft.get("processId") or "No informado")],
            ["Título", str(draft.get("title") or "No informado")],
            ["Entidad", str(draft.get("entity") or "No informada")],
            ["Presupuesto oficial", _format_cop(draft.get("budgetCop"))],
            ["Estado en SECOP", str(draft.get("sourceStatus") or official.get("sourceStatus") or "No informado")],
            ["Vigencia verificada", _status_label(official.get("status") or draft.get("vigency"), "Indeterminada")],
            ["Fase", str(official.get("phase") or "No informada")],
            ["Fecha de recepción", str(official.get("deadlineAt") or "No informada")],
        ],
    )

    assessment = draft.get("companyAssessment") or {}
    dimensions = assessment.get("dimensions", {}) if isinstance(assessment, dict) else {}
    finance = dimensions.get("finances", {})
    capacity = dimensions.get("operationalCapacity", {})
    experience = dimensions.get("experience", {})
    add_h2("2. Evaluación empresarial declarada")
    add_table(
        ["Dimensión", "Hallazgo declarado"],
        [
            ["Finanzas", f"Período {finance.get('latestPeriod') or 'No informado'} ({finance.get('latestRecordCount', 0)} registros) · Liquidez: {_format_cop_range(finance.get('liquidityCopRange'))} · Límite proyecto: {_format_cop_range(finance.get('projectLimitCopRange'))}"],
            ["Capacidad operativa", f"Período {capacity.get('latestPeriod') or 'No informado'} · Personas declaradas: {capacity.get('declaredPeopleAcrossRows', 0)} · Inicio mínimo: {_format_num_range(capacity.get('earliestStartDaysRange'), 'días')}"],
            ["Experiencia UNSPSC", f"Código {experience.get('opportunityUnspsc') or 'No informado'} · Registros exactos: {experience.get('declaredRecordsWithExactUnspsc', 0)} de {experience.get('declaredRecordsTotal', 0)}"],
        ],
    )

    sections = _proposal_sections(draft)
    if sections:
        add_h2("3. Secciones narrativas de postulación · borrador interno")
        add_para([("Revisión humana obligatoria. No habilita ni envía una oferta.", {"color": "64748B", "size": "19"})], space_after="80")
        for section in sections:
            add_h3(section["title"], _status_label(section["status"]))
            content_text = section["content"].strip()
            if content_text:
                for block in content_text.splitlines():
                    clean_block = block.strip()
                    if not clean_block:
                        continue
                    if clean_block.startswith("- "):
                        add_bullet(clean_block[2:].strip())
                    else:
                        add_para([(clean_block, {"color": "1E293B", "size": "20"})], space_after="70")
            else:
                add_para([("Plantilla vacía; no se generó contenido.", {"color": "64748B", "size": "19"})], space_after="60")
            if section["reason"]:
                add_kv("Nota", section["reason"])
            for source in section["sources"]:
                add_para([("Fuente: " + _source_label(source), {"color": "64748B", "size": "18"})], space_after="40")
            if section["humanReviewRequired"]:
                add_para([("Requiere revisión humana.", {"color": "64748B", "size": "18"})], space_after="80")

    add_h2("Estructura de presentación SECOP II (Colombia Compra Eficiente)")
    add_table(
        ["Bloque", "Componente", "Estado", "Acción requerida"],
        [[r["Bloque"], r["Componente SECOP II"], r["Estado actual"], r["Acción requerida"]]
         for r in build_secop_checklist_rows(draft)],
    )
    add_h3("Formato 1 · Carta de presentación de la oferta (borrador editable)")
    for line in build_secop_presentation_letter(draft).splitlines():
        add_para([(line or " ", {"color": "1E293B", "size": "20"})], space_after="40")

    comparables = draft.get("historicalComparables") or {}
    period = comparables.get("period", {}) if isinstance(comparables, dict) else {}
    filters = comparables.get("filters", {}) if isinstance(comparables, dict) else {}
    add_h2("4. Comparables agregados SECOP")
    add_kv("Código/tipo", f"{filters.get('unspsc') or 'No informado'} · {filters.get('contractType') or 'Todos'}")
    add_kv("Período", f"{period.get('startInclusive') or 'No informado'} a {period.get('endExclusive') or 'No informado'}")
    add_kv("No es probabilidad de adjudicación a la empresa", str(comparables.get("prediction", {}).get("reason") if isinstance(comparables, dict) else "No disponible"))
    for row in comparables.get("contracts", {}).get("aggregateRows", [])[:10] if isinstance(comparables, dict) else []:
        add_bullet(f"Contrato {row.get('contractType') or 'No clasificado'} · n={row.get('count')} · mediana {_format_cop(row.get('medianCop'))}")

    suppliers = comparables.get("contracts", {}).get("topAwardedSuppliers", {}) if isinstance(comparables, dict) else {}
    supplier_period = suppliers.get("period", {})
    add_h3("Adjudicatarios previos · agregado descriptivo")
    add_kv("Fuente / Período", f"{suppliers.get('source') or 'No informada'} · {supplier_period.get('startInclusive')} a {supplier_period.get('endExclusive')}")
    sup_rows = suppliers.get("aggregateRows", [])[:10]
    if sup_rows:
        add_table(
            ["Adjudicatario", "Contratos", "Mediana", "Total"],
            [[str(r.get("supplierName") or ""), str(r.get("contractCount") or 0), _format_cop(r.get("medianCop")), _format_cop(r.get("totalCop"))] for r in sup_rows],
        )

    monthly = comparables.get("contracts", {}).get("monthlyAwards", {}) if isinstance(comparables, dict) else {}
    monthly_period = monthly.get("period", {})
    add_h3("Serie mensual por fecha de firma")
    add_kv("Fuente / Período", f"{monthly.get('source') or 'No informada'} · {monthly_period.get('startInclusive')} a {monthly_period.get('endExclusive')}")
    for row in monthly.get("aggregateRows", [])[:36]:
        add_bullet(f"{row.get('month')}: {row.get('contractCount')} contratos · mediana {_format_cop(row.get('medianCop'))} · total {_format_cop(row.get('totalCop'))}")
    add_para([("Adjudicatarios e importes son descriptivos; no son recomendaciones ni predicciones.", {"color": "64748B", "size": "18"})], space_after="100")

    docs = draft.get("documentRequirements") or {}
    add_h2("5. Pliegos, pendientes y trazabilidad")
    add_para([(str(docs.get("warning") or "No hay pliegos oficiales cargados."), {"color": "334155", "size": "20"})], space_after="70")
    for doc_item in docs.get("documents", [])[:5]:
        add_kv(f"Documento v{doc_item.get('version')}", f"SHA-256 {doc_item.get('sha256')}")
        for req in doc_item.get("requirements", [])[:20]:
            add_bullet(f"Página {req.get('page')}: {req.get('fragment')}")
    if draft.get("missingFields"):
        add_h3("Información pendiente")
        for missing_item in draft.get("missingFields", []):
            add_bullet(missing_item)

    evidence = draft.get("evidence", {})
    add_h3("Trazabilidad y límites")
    add_kv("Fuente", str(evidence.get("source") or "No informada"))
    add_kv("Consultado", str(evidence.get("retrievedAt") or "No informado"))
    add_kv("SHA-256 del registro", str(evidence.get("rawSha256") or "No informado"))
    if draft.get("syntheticCompany"):
        add_para([("La información empresarial utilizada es ficticia.", {"color": "78350F", "size": "19"})], space_after="60")
    for limitation in draft.get("limitations", []):
        add_bullet(limitation)

    sectPr = ET.SubElement(body, w("sectPr"))
    ET.SubElement(sectPr, w("pgSz"), {w("w"): "12240", w("h"): "15840"})
    ET.SubElement(sectPr, w("pgMar"), {
        w("top"): "1134",
        w("right"): "1134",
        w("bottom"): "1134",
        w("left"): "1134",
        w("gutter"): "0",
    })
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
    from openpyxl.styles import Alignment, Font, PatternFill

    def cell(value):
        value = _clean_text("" if value is None else value)
        return "'" + value if value.startswith(("=", "+", "-", "@")) else value

    header_fill = PatternFill("solid", fgColor="0F4C81")
    header_font = Font(bold=True, color="FFFFFF")

    def style_sheet(sheet, widths):
        for col_idx in range(1, sheet.max_column + 1):
            c = sheet.cell(row=1, column=col_idx)
            c.font = header_font
            c.fill = header_fill
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for row in sheet.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for col_letter, width in widths.items():
            sheet.column_dimensions[col_letter].width = width

    workbook = Workbook()
    summary = workbook.active
    summary.title = "Resumen"
    summary.append(["Expediente interno de preparación", "No es oferta para presentar"])
    if draft.get("syntheticDemo"):
        summary.append(["DEMOSTRACIÓN CON DATOS FICTICIOS", "No acredita elegibilidad"])
    official = draft.get("officialCheck", {})
    for label, value in [
        ("Proceso", draft.get("processId")), ("Título", draft.get("title")),
        ("Entidad", draft.get("entity")), ("Presupuesto COP", _format_cop(draft.get("budgetCop"))),
        ("Estado oficial", official.get("sourceStatus")), ("Vigencia", _status_label(official.get("status"))),
        ("Fase", official.get("phase")), ("Publicado", official.get("publishedAt")),
        ("Fecha de recepción", official.get("deadlineAt")), ("Verificado en", official.get("checkedAt")),
        ("Presentación permitida", "No"), ("Datos empresariales sintéticos", "Sí" if draft.get("syntheticCompany") else "No"),
    ]:
        summary.append([cell(label), cell(value)])
    style_sheet(summary, {"A": 34, "B": 82})

    assessment = draft.get("companyAssessment") or {}
    dimensions = assessment.get("dimensions", {}) if isinstance(assessment, dict) else {}
    for name, rows in [
        ("Finanzas", [["Período", dimensions.get("finances", {}).get("latestPeriod")],
                      ["Registros", dimensions.get("finances", {}).get("latestRecordCount")],
                      ["Rango liquidez COP", _format_cop_range(dimensions.get("finances", {}).get("liquidityCopRange"))],
                      ["Rango límite proyecto COP", _format_cop_range(dimensions.get("finances", {}).get("projectLimitCopRange"))],
                      ["Registros con liquidez >= presupuesto", dimensions.get("finances", {}).get("recordsWithLiquidityAtLeastBudget")],
                      ["Saldo de caja conocido", "Sí" if dimensions.get("finances", {}).get("cashBalanceIsKnown") else "No"],
                      ["Interpretación", dimensions.get("finances", {}).get("interpretation")]]),
        ("Capacidad", [["Período", dimensions.get("operationalCapacity", {}).get("latestPeriod")],
                       ["Filas de capacidad vigente", dimensions.get("operationalCapacity", {}).get("currentCapacityRecords")],
                       ["Personas declaradas (suma de filas)", dimensions.get("operationalCapacity", {}).get("declaredPeopleAcrossRows")],
                       ["Roles declarados", "; ".join(dimensions.get("operationalCapacity", {}).get("declaredRoles", []))],
                       ["Roles con términos de seguridad", "; ".join(dimensions.get("operationalCapacity", {}).get("rolesWithSecurityTerms", []))],
                       ["Inicio mínimo (rango días)", _format_num_range(dimensions.get("operationalCapacity", {}).get("earliestStartDaysRange"), "días")],
                       ["Interpretación", dimensions.get("operationalCapacity", {}).get("interpretation")]]),
        ("Experiencia", [["UNSPSC oportunidad", dimensions.get("experience", {}).get("opportunityUnspsc")],
                         ["Perfil declara código exacto", "Sí" if dimensions.get("experience", {}).get("profileDeclaresExactUnspsc") else "No"],
                         ["Experiencias exactas declaradas", dimensions.get("experience", {}).get("declaredRecordsWithExactUnspsc")],
                         ["Experiencias declaradas total", dimensions.get("experience", {}).get("declaredRecordsTotal")],
                         ["Advertencia", dimensions.get("experience", {}).get("interpretation")]]),
    ]:
        sheet = workbook.create_sheet(name)
        sheet.append(["Dato", "Valor"])
        for row in rows:
            sheet.append([cell(row[0]), cell(row[1])])
        style_sheet(sheet, {"A": 42, "B": 95})

    comparables = draft.get("historicalComparables") or {}
    market = workbook.create_sheet("Comparables")
    market.append(["Resumen agregado SECOP", "Valor"])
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
        market.append([cell(row.get("contractType")), cell(row.get("count")), cell(_format_cop(row.get("meanCop"), "")),
                       cell(_format_cop(row.get("medianCop"), "")), cell(_format_cop(row.get("minCop"), "")), cell(_format_cop(row.get("maxCop"), "")),
                       cell(comparables.get("contracts", {}).get("source"))])
    suppliers = comparables.get("contracts", {}).get("topAwardedSuppliers", {}) if isinstance(comparables, dict) else {}
    supplier_period = suppliers.get("period", {})
    market.append([])
    market.append(["Adjudicatarios previos · agregado descriptivo", "Contratos", "Mediana COP", "Total COP", "Fuente", "Período"])
    for row in suppliers.get("aggregateRows", [])[:10]:
        market.append([cell(row.get("supplierName")), cell(row.get("contractCount")),
                       cell(_format_cop(row.get("medianCop"), "")), cell(_format_cop(row.get("totalCop"), "")), cell(suppliers.get("source")),
                       cell(str(supplier_period.get("startInclusive")) + " a " + str(supplier_period.get("endExclusive")))])
    monthly = comparables.get("contracts", {}).get("monthlyAwards", {}) if isinstance(comparables, dict) else {}
    monthly_period = monthly.get("period", {})
    market.append([])
    market.append(["Serie mensual por fecha de firma", "Contratos", "Mediana COP", "Total COP", "Fuente", "Período"])
    for row in monthly.get("aggregateRows", [])[:36]:
        market.append([cell(row.get("month")), cell(row.get("contractCount")),
                       cell(_format_cop(row.get("medianCop"), "")), cell(_format_cop(row.get("totalCop"), "")), cell(monthly.get("source")),
                       cell(str(monthly_period.get("startInclusive")) + " a " + str(monthly_period.get("endExclusive")))])
    market.append(["Nota", "Estos adjudicatarios y valores son descriptivos, no recomendaciones ni predicciones."])
    style_sheet(market, {"A": 48, "B": 28, "C": 28, "D": 28, "E": 28, "F": 36, "G": 36})

    pending = workbook.create_sheet("Pendientes")
    pending.append(["Pendiente o requisito", "Estado"])
    for value in draft.get("missingFields", []):
        pending.append([cell(value), "Por verificar"])
    docs = draft.get("documentRequirements") or {}
    for document in docs.get("documents", []):
        for requirement in document.get("requirements", []):
            pending.append([cell(requirement.get("fragment")), "Pág. %s · candidato por revisar" % requirement.get("page")])
    style_sheet(pending, {"A": 100, "B": 40})

    sections = _proposal_sections(draft)
    if sections:
        narrative = workbook.create_sheet("Propuesta narrativa")
        narrative.append(["Secciones narrativas · borrador interno", "Estado", "Contenido", "Motivo", "Fuentes", "Revisión humana"])
        for section in sections:
            narrative.append([cell(section["title"]), cell(_status_label(section["status"])),
                              cell(section["content"] or "Plantilla vacía; no se generó contenido."),
                              cell(section["reason"]),
                              cell("\n".join(_source_label(source) for source in section["sources"])),
                              "Sí" if section["humanReviewRequired"] else "No"])
        style_sheet(narrative, {"A": 32, "B": 26, "C": 100, "D": 60, "E": 80, "F": 20})

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def render_internal_draft_zip(draft: dict) -> bytes:
    """Package internal-only partial artifacts with a checksum manifest."""
    from zipfile import ZIP_DEFLATED, ZipFile

    files = {"interno/borrador_parcial.pdf": render_partial_draft_pdf(draft),
             "interno/borrador_parcial.docx": render_partial_draft_docx(draft),
             "interno/evaluacion.xlsx": render_proposal_packet_xlsx(draft),
             "interno/formato1_carta_presentacion.txt": build_secop_presentation_letter(draft).encode("utf-8"),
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
