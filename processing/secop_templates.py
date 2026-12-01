from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from typing import Any
from xml.sax.saxutils import escape
import zipfile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from processing.documents import (
    _BORDER,
    _NAVY,
    _SLATE_DARK,
    _SLATE_MUTED,
    _SLATE_TEXT,
    _SURFACE_HEADER,
    _WARN_BG,
    _WARN_BORDER,
    _WARN_TEXT,
    _clean_text,
    _format_cop,
    _format_cop_range,
    _format_num_range,
    _proposal_sections,
    _source_label,
    _status_label,
)


_PENDING_LEGAL = "[Completar por representante legal]"
_PENDING_RUP = "[Diligenciar según RUP vigente]"
_PENDING_DOC = "[Diligenciar NIT / C.C.]"
_PENDING_TP = "[N.° Tarjeta Profesional]"

_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _xml_escape(text: Any) -> str:
    return escape(_clean_text(text) or "")


def _to_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _is_synthetic_demo(draft: dict[str, Any]) -> bool:
    company_summary = (
        draft.get("companySummary")
        if isinstance(draft.get("companySummary"), dict)
        else {}
    )
    company_assessment = (
        draft.get("companyAssessment")
        if isinstance(draft.get("companyAssessment"), dict)
        else {}
    )
    company_profile = (
        draft.get("companyProfile")
        if isinstance(draft.get("companyProfile"), dict)
        else {}
    )
    return bool(
        draft.get("syntheticDemo")
        or draft.get("syntheticCompany")
        or company_profile.get("syntheticCompany")
        or company_summary.get("syntheticCompany")
        or company_assessment.get("syntheticCompany")
    )


def _extract_draft_context(draft: dict[str, Any]) -> dict[str, Any]:
    opp = draft.get("opportunity") if isinstance(draft.get("opportunity"), dict) else {}
    official = draft.get("officialCheck") if isinstance(draft.get("officialCheck"), dict) else {}
    company_summary = (
        draft.get("companySummary")
        if isinstance(draft.get("companySummary"), dict)
        else {}
    )
    company_profile = (
        draft.get("companyProfile")
        if isinstance(draft.get("companyProfile"), dict)
        else {}
    )
    company_assessment = (
        draft.get("companyAssessment")
        if isinstance(draft.get("companyAssessment"), dict)
        else {}
    )
    dimensions = (
        company_assessment.get("dimensions")
        if isinstance(company_assessment.get("dimensions"), dict)
        else {}
    )
    exp_dim = (
        dimensions.get("experience")
        if isinstance(dimensions.get("experience"), dict)
        else {}
    )
    cap_dim = (
        dimensions.get("finances")
        if isinstance(dimensions.get("finances"), dict)
        else dimensions.get("capacity")
        if isinstance(dimensions.get("capacity"), dict)
        else {}
    )
    op_dim = (
        dimensions.get("operationalCapacity")
        if isinstance(dimensions.get("operationalCapacity"), dict)
        else {}
    )
    cert_dim = (
        dimensions.get("certifications")
        if isinstance(dimensions.get("certifications"), dict)
        else {}
    )
    geo_dim = (
        dimensions.get("geography")
        if isinstance(dimensions.get("geography"), dict)
        else {}
    )
    doc_reqs_wrap = (
        draft.get("documentRequirements")
        if isinstance(draft.get("documentRequirements"), dict)
        else {}
    )
    requirements = (
        list(draft.get("requirements"))
        if isinstance(draft.get("requirements"), list)
        else []
    )
    if not requirements and isinstance(doc_reqs_wrap.get("documents"), list):
        for doc_item in doc_reqs_wrap["documents"]:
            if isinstance(doc_item, dict):
                for req in doc_item.get("requirements") or []:
                    if isinstance(req, dict):
                        requirements.append(
                            {
                                "category": "Pliego oficial",
                                "description": req.get("fragment") or "",
                                "matchStatus": req.get("status") or "por_verificar",
                                "source": f"Pág. {req.get('page')}" if req.get("page") else "pliego",
                            }
                        )

    raw_budget = draft.get("budgetCop") if draft.get("budgetCop") is not None else opp.get("budget")
    company_name = (
        _clean_text(company_profile.get("razon_social"))
        or _clean_text(company_summary.get("companyName"))
        or "[Razón social del proponente]"
    )
    unspsc = (
        _clean_text(opp.get("unspscCode"))
        or _clean_text(exp_dim.get("opportunityUnspsc"))
        or _clean_text(draft.get("unspscCode"))
        or "Por verificar"
    )
    regions = (
        company_summary.get("regions")
        or ([company_profile.get("region")] if company_profile.get("region") else [])
        or ([opp.get("department")] if opp.get("department") else [])
    )
    sectors = (
        company_summary.get("sectors")
        or ([company_profile.get("sector")] if company_profile.get("sector") else [])
    )
    certs = company_summary.get("certifications") or company_profile.get("certifications") or []

    return {
        "process_id": _clean_text(draft.get("processId"))
        or _clean_text(opp.get("processId"))
        or "[Diligenciar número de proceso SECOP II]",
        "entity": _clean_text(draft.get("entity"))
        or _clean_text(opp.get("entity"))
        or "[Diligenciar entidad contratante]",
        "object_text": _clean_text(draft.get("title"))
        or _clean_text(opp.get("objectText"))
        or "[Diligenciar objeto contractual del pliego]",
        "modality": _clean_text(opp.get("modality"))
        or _clean_text(official.get("phase"))
        or "Por verificar en pliego",
        "budget": raw_budget,
        "budget_text": _format_cop(raw_budget, fallback="Por verificar en pliego"),
        "deadline": _clean_text(official.get("deadlineAt"))
        or _clean_text(opp.get("deadline"))
        or "[Diligenciar fecha de cierre]",
        "unspsc": unspsc,
        "department": _clean_text(opp.get("department")) or _clean_text(company_profile.get("region")) or "Por verificar",
        "municipality": _clean_text(opp.get("municipality")) or _clean_text(opp.get("department")) or "Bogotá D.C.",
        "source_url": _clean_text(opp.get("sourceUrl")) or "No informada",
        "company_name": company_name,
        "rep_legal": _PENDING_LEGAL,
        "rep_doc": _PENDING_DOC,
        "nit": _clean_text(company_profile.get("nit")) or _PENDING_DOC,
        "experience_range": _format_num_range(
            company_summary.get("experienceYearsRange"),
            unit=" años",
            fallback="Por verificar",
        ),
        "contract_value_range": _format_cop_range(
            company_summary.get("contractValueCopRange") or cap_dim.get("projectLimitCopRange"),
            fallback="Por verificar",
        ),
        "certifications": certs,
        "regions": regions,
        "sectors": sectors,
        "matching_examples": exp_dim.get("matchingExamples") or [],
        "capacity_dim": cap_dim or op_dim,
        "cert_dim": cert_dim,
        "geo_dim": geo_dim,
        "requirements": requirements,
        "synthetic_demo": _is_synthetic_demo(draft),
        "sections": _proposal_sections(draft),
        "generated_at": _clean_text(draft.get("generatedAt"))
        or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }


def _cce_formato1_clauses(ctx: dict[str, Any]) -> list[tuple[str, str]]:
    budget_note = (
        f" hasta por el valor que se registra exclusivamente en el Sobre 2 (Oferta Económica), dentro del presupuesto oficial estimado de {ctx['budget_text']}"
        if ctx["budget"] is not None
        else " hasta por el valor indicado exclusivamente en el Sobre 2 (Oferta Económica)"
    )
    return [
        (
            "1. Personería, capacidad y compromiso de suscripción",
            f"Que cuento con las facultades legales vigentes para suscribir y presentar la oferta en nombre del proponente {ctx['company_name']}, identificado con {_PENDING_DOC}, y que me obligo a suscribir el contrato dentro del término establecido en el cronograma oficial de SECOP II.",
        ),
        (
            "2. Conocimiento y aceptación de los Documentos del Proceso",
            "Que conozco, acepto y me someto integralmente al Pliego de Condiciones Electrónico, los Estudios Previos, el Anexo Técnico, la Matriz de Riesgos, las Adendas publicadas y las respuestas a observaciones emitidas por la entidad contratante.",
        ),
        (
            "3. Secreto del Sobre 2 y consistencia técnica-económica",
            f"Que la presente carta corresponde al Sobre 1 (Componente Jurídico y Habilitante) y NO contiene precios unitarios ni valor total de la oferta. La propuesta económica se presenta de manera separada en el módulo económico (Sobre 2) de SECOP II{budget_note}, garantizando concordancia absoluta con los ítems técnicos ofertados.",
        ),
        (
            "4. Ausencia de inhabilidades, incompatibilidades y conflictos de interés",
            "Que ni el proponente ni su representante legal, socios o integrantes se encuentran incursos en causal alguna de inhabilidad, incompatibilidad, prohibición constitucional o legal, ni conflicto de interés conforme a la Ley 80 de 1993, la Ley 1150 de 2007, la Ley 1474 de 2011 y demás normas concordantes.",
        ),
        (
            "5. Aceptación y asunción de riesgos previsibles",
            "Que he analizado la tipificación, estimación y asignación de riesgos contenida en la Matriz de Riesgos del proceso y asumo los riesgos previsibles asignados al contratista sin reservas ni condicionamientos.",
        ),
        (
            "6. Veracidad documental y responsabilidad penal (Art. 442 C.P.)",
            "Que toda la información y los documentos aportados en la oferta son veraces, auténticos y verificables; reconozco las consecuencias administrativas y penales derivadas de aportar información inexacta o falsa conforme al artículo 442 del Código Penal Colombiano.",
        ),
        (
            "7. Cumplimiento de Seguridad Social y Parafiscales (Art. 50 Ley 789 de 2002)",
            "Que el proponente se encuentra al día en el pago de los aportes a los sistemas de salud, riesgos laborales, pensiones y aportes parafiscales (Cajas de Compensación Familiar, ICBF y SENA) respecto de sus empleados, durante los últimos seis (6) meses anteriores al cierre del proceso.",
        ),
        (
            "8. Origen lícito de recursos y compromiso anticorrupción",
            "Que los recursos utilizados para la ejecución del contrato provienen de actividades lícitas; que no se han ofrecido ni ofrecieron dádivas o beneficios indebidos a servidores públicos ni a terceros, y que suscribo el pacto de transparencia y anticorrupción exigido por la entidad.",
        ),
        (
            "9. Vigencia de la oferta y no precio artificialmente bajo",
            "Que la presente oferta tendrá una vigencia mínima de noventa (90) días calendario contados a partir de la fecha de cierre del proceso (o la mayor vigencia exigida en el pliego), y que el valor ofertado no constituye precio artificialmente bajo conforme a los lineamientos de Colombia Compra Eficiente.",
        ),
        (
            "10. Sujeción a la ley colombiana y notificaciones electrónicas",
            "Que para todos los efectos legales me someto a la Constitución Política y a las leyes de la República de Colombia, y autorizo recibir notificaciones electrónicas exclusivamente a través de la plataforma SECOP II y del correo institucional registrado por el proponente.",
        ),
    ]


class _SecopDocxBuilder:
    """Builds styled OOXML (.docx) documents ready for Word, LibreOffice, and SECOP II."""

    def __init__(
        self,
        *,
        header_code: str,
        doc_title: str,
        process_id: str,
        entity: str,
        synthetic_demo: bool,
    ) -> None:
        self.header_code = _clean_text(header_code) or "PLANTILLA SECOP II"
        self.doc_title = _clean_text(doc_title) or "Documento SECOP II"
        self.process_id = _clean_text(process_id) or "N/D"
        self.entity = _clean_text(entity) or "Entidad por verificar"
        self.synthetic_demo = synthetic_demo
        self._blocks: list[str] = []

    def add_banner(self, envelope_label: str, subtitle: str) -> None:
        env = _xml_escape(envelope_label)
        title = _xml_escape(self.doc_title)
        sub = _xml_escape(subtitle)
        proc = _xml_escape(self.process_id)
        ent = _xml_escape(self.entity)
        self._blocks.append(
            f"""
            <w:tbl>
              <w:tblPr>
                <w:tblW w:w="9972" w:type="dxa"/>
                <w:tblBorders>
                  <w:top w:val="single" w:sz="8" w:space="0" w:color="0F4C81"/>
                  <w:bottom w:val="single" w:sz="16" w:space="0" w:color="0D9488"/>
                  <w:left w:val="single" w:sz="8" w:space="0" w:color="0F4C81"/>
                  <w:right w:val="single" w:sz="8" w:space="0" w:color="0F4C81"/>
                </w:tblBorders>
                <w:tblCellMar>
                  <w:top w:w="140" w:type="dxa"/>
                  <w:bottom w:w="140" w:type="dxa"/>
                  <w:left w:w="180" w:type="dxa"/>
                  <w:right w:w="180" w:type="dxa"/>
                </w:tblCellMar>
              </w:tblPr>
              <w:tr>
                <w:trPr><w:cantSplit/></w:trPr>
                <w:tc>
                  <w:tcPr>
                    <w:tcW w:w="9972" w:type="dxa"/>
                    <w:shd w:val="clear" w:color="auto" w:fill="0F4C81"/>
                  </w:tcPr>
                  <w:p>
                    <w:pPr><w:spacing w:before="0" w:after="40"/></w:pPr>
                    <w:r><w:rPr><w:b/><w:color w:val="99F6E4"/><w:sz w:val="18"/></w:rPr><w:t>{env} · {_xml_escape(self.header_code)}</w:t></w:r>
                  </w:p>
                  <w:p>
                    <w:pPr><w:spacing w:before="0" w:after="60"/></w:pPr>
                    <w:r><w:rPr><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="28"/></w:rPr><w:t>{title}</w:t></w:r>
                  </w:p>
                  <w:p>
                    <w:pPr><w:spacing w:before="0" w:after="20"/></w:pPr>
                    <w:r><w:rPr><w:color w:val="E2E8F0"/><w:sz w:val="19"/></w:rPr><w:t>{sub}</w:t></w:r>
                  </w:p>
                  <w:p>
                    <w:pPr><w:spacing w:before="40" w:after="0"/></w:pPr>
                    <w:r><w:rPr><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="18"/></w:rPr><w:t>Proceso: {proc}   |   Entidad: {ent}</w:t></w:r>
                  </w:p>
                </w:tc>
              </w:tr>
            </w:tbl>
            <w:p><w:pPr><w:spacing w:before="0" w:after="100"/></w:pPr></w:p>
            """
        )

    def add_callout(self, title: str, body: str, *, warn: bool = True) -> None:
        fill = "FEF3C7" if warn else "F0FDFA"
        border_color = "D97706" if warn else "0D9488"
        text_color = "78350F" if warn else "134E4A"
        self._blocks.append(
            f"""
            <w:tbl>
              <w:tblPr>
                <w:tblW w:w="9972" w:type="dxa"/>
                <w:tblBorders>
                  <w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>
                  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>
                  <w:left w:val="single" w:sz="24" w:space="0" w:color="{border_color}"/>
                  <w:right w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>
                </w:tblBorders>
                <w:tblCellMar>
                  <w:top w:w="100" w:type="dxa"/>
                  <w:bottom w:w="100" w:type="dxa"/>
                  <w:left w:w="160" w:type="dxa"/>
                  <w:right w:w="140" w:type="dxa"/>
                </w:tblCellMar>
              </w:tblPr>
              <w:tr>
                <w:trPr><w:cantSplit/></w:trPr>
                <w:tc>
                  <w:tcPr>
                    <w:tcW w:w="9972" w:type="dxa"/>
                    <w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>
                  </w:tcPr>
                  <w:p>
                    <w:pPr><w:spacing w:before="0" w:after="40"/></w:pPr>
                    <w:r><w:rPr><w:b/><w:color w:val="{text_color}"/><w:sz w:val="20"/></w:rPr><w:t>{_xml_escape(title)}</w:t></w:r>
                  </w:p>
                  <w:p>
                    <w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>
                    <w:r><w:rPr><w:color w:val="{text_color}"/><w:sz w:val="19"/></w:rPr><w:t>{_xml_escape(body)}</w:t></w:r>
                  </w:p>
                </w:tc>
              </w:tr>
            </w:tbl>
            <w:p><w:pPr><w:spacing w:before="0" w:after="100"/></w:pPr></w:p>
            """
        )

    def add_section_heading(self, text: str) -> None:
        self._blocks.append(
            f"""
            <w:p>
              <w:pPr>
                <w:keepNext/>
                <w:spacing w:before="160" w:after="80"/>
                <w:pBdr>
                  <w:bottom w:val="single" w:sz="8" w:space="4" w:color="0F4C81"/>
                </w:pBdr>
              </w:pPr>
              <w:r><w:rPr><w:b/><w:color w:val="0F4C81"/><w:sz w:val="23"/></w:rPr><w:t>{_xml_escape(text)}</w:t></w:r>
            </w:p>
            """
        )

    def add_paragraph(self, text: str, *, bold_prefix: str = "", muted: bool = False) -> None:
        color = "64748B" if muted else "1E293B"
        size = "19" if muted else "20"
        runs = ""
        if bold_prefix:
            runs += (
                f'<w:r><w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="{size}"/></w:rPr>'
                f'<w:t xml:space="preserve">{_xml_escape(bold_prefix)} </w:t></w:r>'
            )
        runs += (
            f'<w:r><w:rPr><w:color w:val="{color}"/><w:sz w:val="{size}"/></w:rPr>'
            f'<w:t xml:space="preserve">{_xml_escape(text)}</w:t></w:r>'
        )
        self._blocks.append(
            f'<w:p><w:pPr><w:spacing w:before="40" w:after="80" w:line="276" w:lineRule="auto"/></w:pPr>{runs}</w:p>'
        )

    def add_table(
        self,
        headers: list[str],
        rows: list[list[str]],
        *,
        col_widths: list[int] | None = None,
    ) -> None:
        total_w = 9972
        widths = col_widths or [total_w // max(len(headers), 1)] * len(headers)
        if sum(widths) != total_w and widths:
            widths[-1] += total_w - sum(widths)

        header_cells = "".join(
            f"""
            <w:tc>
              <w:tcPr>
                <w:tcW w:w="{widths[idx]}" w:type="dxa"/>
                <w:shd w:val="clear" w:color="auto" w:fill="0F4C81"/>
              </w:tcPr>
              <w:p>
                <w:pPr><w:spacing w:before="20" w:after="20"/></w:pPr>
                <w:r><w:rPr><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="18"/></w:rPr><w:t>{_xml_escape(h)}</w:t></w:r>
              </w:p>
            </w:tc>
            """
            for idx, h in enumerate(headers)
        )
        body_rows = []
        for row_idx, row in enumerate(rows):
            fill = "F8FAFC" if row_idx % 2 == 1 else "FFFFFF"
            cells = "".join(
                f"""
                <w:tc>
                  <w:tcPr>
                    <w:tcW w:w="{widths[col_idx]}" w:type="dxa"/>
                    <w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>
                  </w:tcPr>
                  <w:p>
                    <w:pPr><w:spacing w:before="20" w:after="20" w:line="252" w:lineRule="auto"/></w:pPr>
                    <w:r><w:rPr><w:color w:val="1E293B"/><w:sz w:val="18"/></w:rPr><w:t>{_xml_escape(cell)}</w:t></w:r>
                  </w:p>
                </w:tc>
                """
                for col_idx, cell in enumerate(row)
            )
            body_rows.append(f"<w:tr><w:trPr><w:cantSplit/></w:trPr>{cells}</w:tr>")

        self._blocks.append(
            f"""
            <w:tbl>
              <w:tblPr>
                <w:tblW w:w="{total_w}" w:type="dxa"/>
                <w:tblBorders>
                  <w:top w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
                  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
                  <w:left w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
                  <w:right w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
                  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>
                  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>
                </w:tblBorders>
                <w:tblCellMar>
                  <w:top w:w="80" w:type="dxa"/>
                  <w:bottom w:w="80" w:type="dxa"/>
                  <w:left w:w="110" w:type="dxa"/>
                  <w:right w:w="110" w:type="dxa"/>
                </w:tblCellMar>
              </w:tblPr>
              <w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>{header_cells}</w:tr>
              {''.join(body_rows)}
            </w:tbl>
            <w:p><w:pPr><w:spacing w:before="0" w:after="100"/></w:pPr></w:p>
            """
        )

    def add_signature_block(self, roles: list[tuple[str, list[str]]]) -> None:
        self.add_section_heading("Firmas y validación previa a carga en SECOP II")
        headers = [role for role, _ in roles]
        col_w = 9972 // max(len(roles), 1)
        widths = [col_w] * len(roles)
        widths[-1] += 9972 - sum(widths)
        row_cells = []
        for idx, (_, lines) in enumerate(roles):
            paragraphs = "".join(
                f'<w:p><w:pPr><w:spacing w:before="20" w:after="20"/></w:pPr>'
                f'<w:r><w:rPr><w:color w:val="334155"/><w:sz w:val="18"/></w:rPr><w:t>{_xml_escape(line)}</w:t></w:r></w:p>'
                for line in lines
            )
            row_cells.append(
                f"""
                <w:tc>
                  <w:tcPr><w:tcW w:w="{widths[idx]}" w:type="dxa"/></w:tcPr>
                  <w:p><w:pPr><w:spacing w:before="240" w:after="40"/></w:pPr>
                    <w:r><w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="18"/></w:rPr><w:t>______________________________________</w:t></w:r>
                  </w:p>
                  {paragraphs}
                </w:tc>
                """
            )
        header_cells = "".join(
            f"""
            <w:tc>
              <w:tcPr>
                <w:tcW w:w="{widths[idx]}" w:type="dxa"/>
                <w:shd w:val="clear" w:color="auto" w:fill="F1F5F9"/>
              </w:tcPr>
              <w:p><w:pPr><w:spacing w:before="20" w:after="20"/></w:pPr>
                <w:r><w:rPr><w:b/><w:color w:val="0F4C81"/><w:sz w:val="18"/></w:rPr><w:t>{_xml_escape(h)}</w:t></w:r>
              </w:p>
            </w:tc>
            """
            for idx, h in enumerate(headers)
        )
        self._blocks.append(
            f"""
            <w:tbl>
              <w:tblPr>
                <w:tblW w:w="9972" w:type="dxa"/>
                <w:tblBorders>
                  <w:top w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
                  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
                  <w:left w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
                  <w:right w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
                  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>
                  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>
                </w:tblBorders>
                <w:tblCellMar>
                  <w:top w:w="80" w:type="dxa"/>
                  <w:bottom w:w="80" w:type="dxa"/>
                  <w:left w:w="120" w:type="dxa"/>
                  <w:right w:w="120" w:type="dxa"/>
                </w:tblCellMar>
              </w:tblPr>
              <w:tr><w:trPr><w:cantSplit/></w:trPr>{header_cells}</w:tr>
              <w:tr><w:trPr><w:cantSplit/></w:trPr>{''.join(row_cells)}</w:tr>
            </w:tbl>
            """
        )

    def build_bytes(self) -> bytes:
        demo_note = (
            " · DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS"
            if self.synthetic_demo
            else ""
        )
        header_xml = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:hdr xmlns:w="{_W_NS}" xmlns:r="{_R_NS}">'
            f'<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="4" w:space="2" w:color="CBD5E1"/></w:pBdr></w:pPr>'
            f'<w:r><w:rPr><w:b/><w:color w:val="0F4C81"/><w:sz w:val="16"/></w:rPr>'
            f'<w:t>{_xml_escape(self.header_code)} | Proceso: {_xml_escape(self.process_id)} | Plantilla SECOP II</w:t>'
            f"</w:r></w:p></w:hdr>"
        )
        footer_xml = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:ftr xmlns:w="{_W_NS}" xmlns:r="{_R_NS}">'
            f'<w:p><w:pPr><w:pBdr><w:top w:val="single" w:sz="4" w:space="2" w:color="CBD5E1"/></w:pBdr></w:pPr>'
            f'<w:r><w:rPr><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr>'
            f'<w:t xml:space="preserve">BORRADOR DE PREPARACIÓN · NO FIRMADO NI PRESENTADO EN SECOP II{demo_note}   |   Página </w:t></w:r>'
            f'<w:fldSimple w:instr="PAGE"/>'
            f'<w:r><w:rPr><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve"> de </w:t></w:r>'
            f'<w:fldSimple w:instr="NUMPAGES"/>'
            f"</w:p></w:ftr>"
        )
        document_xml = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:document xmlns:w="{_W_NS}" xmlns:r="{_R_NS}">'
            f"<w:body>"
            f"{''.join(self._blocks)}"
            f'<w:sectPr>'
            f'<w:headerReference w:type="default" r:id="rId2"/>'
            f'<w:footerReference w:type="default" r:id="rId3"/>'
            f'<w:pgSz w:w="12240" w:h="15840"/>'
            f'<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/>'
            f"</w:sectPr>"
            f"</w:body>"
            f"</w:document>"
        )
        styles_xml = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:styles xmlns:w="{_W_NS}">'
            f'<w:docDefaults><w:rPrDefault><w:rPr>'
            f'<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
            f'<w:sz w:val="20"/><w:color w:val="1E293B"/>'
            f"</w:rPr></w:rPrDefault></w:docDefaults>"
            f'</w:styles>'
        )
        content_types_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
            '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
            "</Types>"
        )
        root_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>"
        )
        doc_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
            "</Relationships>"
        )

        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types_xml)
            zf.writestr("_rels/.rels", root_rels_xml)
            zf.writestr("word/_rels/document.xml.rels", doc_rels_xml)
            zf.writestr("word/styles.xml", styles_xml)
            zf.writestr("word/header1.xml", header_xml)
            zf.writestr("word/footer1.xml", footer_xml)
            zf.writestr("word/document.xml", document_xml)
        return buffer.getvalue()


def _pdf_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle(
            "SecopKicker",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#99F6E4"),
            spaceAfter=2,
        ),
        "title": ParagraphStyle(
            "SecopTitle",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=18,
            textColor=colors.white,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "SecopSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.2,
            leading=12.5,
            textColor=colors.HexColor("#E2E8F0"),
        ),
        "section": ParagraphStyle(
            "SecopSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=_NAVY,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "SecopBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.2,
            leading=13,
            textColor=_SLATE_TEXT,
            spaceAfter=4,
        ),
        "warn": ParagraphStyle(
            "SecopWarn",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.8,
            leading=12,
            textColor=_WARN_TEXT,
        ),
        "th": ParagraphStyle(
            "SecopTH",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.4,
            leading=11,
            textColor=colors.white,
        ),
        "td": ParagraphStyle(
            "SecopTD",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.3,
            leading=11.5,
            textColor=_SLATE_DARK,
        ),
    }


def _build_secop_pdf(
    *,
    header_code: str,
    process_id: str,
    synthetic_demo: bool,
    story: list[Any],
) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=1.9 * cm,
        title=f"{header_code} - {process_id}",
    )
    demo_note = (
        " · DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS" if synthetic_demo else ""
    )

    def _draw_chrome(canvas: Any, doc_obj: Any) -> None:
        canvas.saveState()
        width, height = letter
        canvas.setStrokeColor(_BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(1.8 * cm, height - 1.45 * cm, width - 1.8 * cm, height - 1.45 * cm)
        canvas.setFont("Helvetica-Bold", 7.5)
        canvas.setFillColor(_NAVY)
        canvas.drawString(
            1.8 * cm,
            height - 1.3 * cm,
            f"{header_code} | Proceso: {process_id} | Plantilla SECOP II",
        )
        canvas.line(1.8 * cm, 1.35 * cm, width - 1.8 * cm, 1.35 * cm)
        canvas.setFont("Helvetica", 7.3)
        canvas.setFillColor(_SLATE_MUTED)
        canvas.drawString(
            1.8 * cm,
            1.0 * cm,
            f"BORRADOR DE PREPARACIÓN · NO FIRMADO NI PRESENTADO EN SECOP II{demo_note}",
        )
        canvas.drawRightString(width - 1.8 * cm, 1.0 * cm, f"Página {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)
    return buffer.getvalue()


def _pdf_banner_table(
    styles: dict[str, ParagraphStyle],
    *,
    kicker: str,
    title: str,
    subtitle: str,
    process_id: str,
    entity: str,
) -> Table:
    content = [
        [Paragraph(_xml_escape(kicker), styles["kicker"])],
        [Paragraph(_xml_escape(title), styles["title"])],
        [Paragraph(_xml_escape(subtitle), styles["subtitle"])],
        [
            Paragraph(
                f"<b>Proceso:</b> {_xml_escape(process_id)} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Entidad:</b> {_xml_escape(entity)}",
                styles["subtitle"],
            )
        ],
    ]
    tbl = Table(content, colWidths=[17.9 * cm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _NAVY),
                ("LINEBELOW", (0, -1), (-1, -1), 2.0, colors.HexColor("#0D9488")),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 10),
                ("TOPPADDING", (0, 1), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
            ]
        )
    )
    return tbl


def _pdf_warning_box(styles: dict[str, ParagraphStyle], message: str) -> Table:
    tbl = Table([[Paragraph(_xml_escape(message), styles["warn"])]], colWidths=[17.9 * cm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _WARN_BG),
                ("BOX", (0, 0), (-1, -1), 0.7, _WARN_BORDER),
                ("LINEBEFORE", (0, 0), (0, -1), 3.0, _WARN_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return tbl


def _pdf_data_table(
    styles: dict[str, ParagraphStyle],
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
) -> Table:
    data = [[Paragraph(_xml_escape(h), styles["th"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(_xml_escape(cell), styles["td"]) for cell in row])
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    style_cmds: list[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), _NAVY),
        ("GRID", (0, 0), (-1, -1), 0.45, _BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    for idx in range(1, len(data)):
        if idx % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, idx), (-1, idx), colors.HexColor("#F8FAFC")))
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def render_secop_formato1_docx(draft: dict[str, Any]) -> bytes:
    """Render CCE Formato 1 (Carta de Presentación de la Oferta) as editable DOCX."""
    ctx = _extract_draft_context(draft)
    doc = _SecopDocxBuilder(
        header_code="FORMATO 1 CCE · SOBRE 1 JURÍDICO",
        doc_title="FORMATO 1 – CARTA DE PRESENTACIÓN DE LA OFERTA",
        process_id=ctx["process_id"],
        entity=ctx["entity"],
        synthetic_demo=ctx["synthetic_demo"],
    )
    doc.add_banner(
        "SOBRE 1 · DOCUMENTO JURÍDICO HABILITANTE",
        "Modelo ajustado a la regla de inalterabilidad de Colombia Compra Eficiente (CCE) · Pre-diligenciado sin precios del Sobre 2",
    )
    if ctx["synthetic_demo"]:
        doc.add_callout(
            "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS",
            "Este formato contiene datos de demostración o campos por completar entre corchetes [...]. Reemplace todos los campos pendientes antes de firmar y cargar en SECOP II.",
        )
    else:
        doc.add_callout(
            "INSTRUCCIÓN DE CARGA EN SECOP II (REGLA DE INALTERABILIDAD CCE)",
            "Conserve intactas las declaraciones juramentadas. Diligencie únicamente los campos entre corchetes [...], verifique con el pliego definitivo y fírmelo antes de cargarlo en el Sobre 1.",
            warn=False,
        )

    doc.add_paragraph(
        f"Ciudad y fecha: {ctx['municipality']}, [Diligenciar fecha antes de cierre ({ctx['deadline']})]"
    )
    doc.add_paragraph(
        f"Señores {ctx['entity']} — Proceso de Selección {ctx['process_id']} ({ctx['modality']})"
    )
    doc.add_section_heading("1. Identificación del proponente y del proceso")
    doc.add_table(
        ["Campo oficial CCE", "Valor pre-diligenciado / Por completar"],
        [
            ["Razón social del proponente", ctx["company_name"]],
            ["NIT del proponente", _PENDING_DOC],
            ["Representante legal", _PENDING_LEGAL],
            ["Documento de identidad del representante legal", _PENDING_DOC],
            ["Proceso SECOP II / Entidad", f"{ctx['process_id']} — {ctx['entity']}"],
            ["Modalidad / Presupuesto oficial de referencia", f"{ctx['modality']} · {ctx['budget_text']}"],
            ["Objeto contractual", ctx["object_text"]],
            ["Correo electrónico registrado en SECOP II", "[Diligenciar correo institucional]"],
        ],
        col_widths=[3600, 6372],
    )

    doc.add_section_heading("2. Declaraciones juramentadas obligatorias (CCE)")
    for heading, clause_body in _cce_formato1_clauses(ctx):
        doc.add_paragraph(clause_body, bold_prefix=f"{heading}:")

    doc.add_signature_block(
        [
            (
                "REPRESENTANTE LEGAL DEL PROPONENTE",
                [
                    f"Nombre completo: {_PENDING_LEGAL}",
                    f"C.C. / Documento: {_PENDING_DOC}",
                    f"Razón social: {ctx['company_name']}",
                    f"NIT: {_PENDING_DOC}",
                    "Fecha de firma: [DD/MM/AAAA]",
                ],
            )
        ]
    )
    return doc.build_bytes()


def render_secop_formato1_pdf(draft: dict[str, Any]) -> bytes:
    """Render CCE Formato 1 (Carta de Presentación de la Oferta) as PDF for review/signature."""
    ctx = _extract_draft_context(draft)
    styles = _pdf_styles()
    story: list[Any] = [
        _pdf_banner_table(
            styles,
            kicker="SOBRE 1 · DOCUMENTO JURÍDICO HABILITANTE · FORMATO 1 CCE",
            title="FORMATO 1 – CARTA DE PRESENTACIÓN DE LA OFERTA",
            subtitle="Declaraciones juramentadas estándar de Colombia Compra Eficiente (sin precios del Sobre 2)",
            process_id=ctx["process_id"],
            entity=ctx["entity"],
        ),
        Spacer(1, 0.25 * cm),
    ]
    if ctx["synthetic_demo"]:
        story.append(
            _pdf_warning_box(
                styles,
                "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS — NO FIRMADO NI PRESENTADO EN SECOP II. Reemplace los campos [...] antes de la firma definitiva.",
            )
        )
    else:
        story.append(
            _pdf_warning_box(
                styles,
                "BORRADOR DE PREPARACIÓN — NO FIRMADO NI PRESENTADO EN SECOP. Verifique concordancia con adendas y complete los corchetes [...] antes de firmar.",
            )
        )
    story.append(Spacer(1, 0.25 * cm))
    story.append(Paragraph("1. Identificación del proponente y del proceso", styles["section"]))
    story.append(
        _pdf_data_table(
            styles,
            ["Campo oficial CCE", "Valor pre-diligenciado / Por completar"],
            [
                ["Razón social del proponente", ctx["company_name"]],
                ["NIT / Representante legal", f"{_PENDING_DOC} · {_PENDING_LEGAL}"],
                ["Proceso / Entidad", f"{ctx['process_id']} — {ctx['entity']}"],
                ["Modalidad / Presupuesto ref.", f"{ctx['modality']} · {ctx['budget_text']}"],
                ["Objeto contractual", ctx["object_text"]],
            ],
            [5.8 * cm, 12.1 * cm],
        )
    )
    story.append(Paragraph("2. Declaraciones juramentadas obligatorias (CCE)", styles["section"]))
    for heading, clause_body in _cce_formato1_clauses(ctx):
        story.append(
            Paragraph(
                f"<b>{_xml_escape(heading)}:</b> {_xml_escape(clause_body)}",
                styles["body"],
            )
        )
    story.append(Spacer(1, 0.25 * cm))
    story.append(
        _pdf_data_table(
            styles,
            ["Firma Representante Legal", "Validación jurídica previa"],
            [
                [
                    f"____________________________________\n{_PENDING_LEGAL}\nNIT / C.C.: {_PENDING_DOC}\nRazón social: {ctx['company_name']}",
                    f"Revisión jurídica: [Nombre abogado / revisor]\nCierre SECOP II: {ctx['deadline']}\nEstado: Pendiente firma electrónica/manuscrita",
                ]
            ],
            [9.0 * cm, 8.9 * cm],
        )
    )
    return _build_secop_pdf(
        header_code="FORMATO 1 CCE · SOBRE 1 JURÍDICO",
        process_id=ctx["process_id"],
        synthetic_demo=ctx["synthetic_demo"],
        story=story,
    )


def render_secop_formato3_experiencia_docx(draft: dict[str, Any]) -> bytes:
    """Render CCE Formato 3 (Experiencia del Proponente) with pre-mapped experiences."""
    ctx = _extract_draft_context(draft)
    doc = _SecopDocxBuilder(
        header_code="FORMATO 3 CCE · SOBRE 1 EXPERIENCIA",
        doc_title="FORMATO 3 – EXPERIENCIA ACREDITADA DEL PROPONENTE",
        process_id=ctx["process_id"],
        entity=ctx["entity"],
        synthetic_demo=ctx["synthetic_demo"],
    )
    doc.add_banner(
        "SOBRE 1 · COMPONENTE HABILITANTE DE EXPERIENCIA",
        "Relación de contratos ejecutados en RUP y certificaciones contractuales según código UNSPSC",
    )
    if ctx["synthetic_demo"]:
        doc.add_callout(
            "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS",
            "Las experiencias precargadas provienen del perfil empresarial de demostración. Contraste cada fila contra el RUP vigente y las actas de liquidación.",
        )

    doc.add_section_heading("1. Resumen del proponente y código UNSPSC objetivo")
    doc.add_table(
        ["Concepto", "Detalle"],
        [
            ["Proponente", f"{ctx['company_name']} ({_PENDING_DOC})"],
            ["Código UNSPSC del proceso", ctx["unspsc"]],
            ["Experiencia empresarial declarada", ctx["experience_range"]],
            ["Rango histórico de contratos", ctx["contract_value_range"]],
            ["Certificaciones registradas", ", ".join(str(c) for c in ctx["certifications"]) or "Por verificar"],
        ],
        col_widths=[3600, 6372],
    )

    doc.add_section_heading("2. Relación de contratos acreditados (conciliar con RUP)")
    exp_rows: list[list[str]] = []
    for idx, item in enumerate(ctx["matching_examples"], start=1):
        if not isinstance(item, dict):
            continue
        date_span = (
            f"{item.get('start')} a {item.get('end')} · {_clean_text(item.get('actStatus')) or 'Acta por adjuntar'}"
            if item.get("start") or item.get("end")
            else "[DD/MM/AAAA - DD/MM/AAAA · Acta de liquidación adjunta]"
        )
        exp_rows.append(
            [
                str(idx),
                _clean_text(item.get("contractId")) or f"[Consecutivo RUP #{idx}]",
                _clean_text(item.get("clientEntity") or item.get("client") or item.get("entity"))
                or "[Entidad contratante]",
                _clean_text(item.get("objectText") or item.get("service")) or "[Objeto ejecutado]",
                _clean_text(item.get("unspscCode")) or ctx["unspsc"],
                _format_cop_range(item.get("valueCopRange"), fallback="[Valor COP / SMMLV]"),
                date_span,
            ]
        )
    while len(exp_rows) < 3:
        next_num = len(exp_rows) + 1
        exp_rows.append(
            [
                str(next_num),
                f"[Consecutivo RUP #{next_num}]",
                "[Entidad pública o privada contratante]",
                "[Objeto contractual que acredita UNSPSC]",
                ctx["unspsc"],
                "[Valor en COP y SMMLV al cierre]",
                "[Fecha inicio - Fecha terminación / soporte]",
            ]
        )

    doc.add_table(
        ["N.°", "N.° RUP / Contrato", "Entidad contratante", "Objeto ejecutado", "UNSPSC", "Valor COP / SMMLV", "Vigencia y soporte"],
        exp_rows,
        col_widths=[550, 1250, 1550, 2350, 1050, 1522, 1700],
    )
    doc.add_paragraph(
        "Nota obligatoria SECOP II: El valor en SMMLV debe calcularse con el salario mínimo legal mensual vigente de la fecha de terminación del contrato, exactamente como figura en el certificado RUP.",
        muted=True,
    )
    doc.add_signature_block(
        [
            (
                "REPRESENTANTE LEGAL",
                [f"Nombre: {_PENDING_LEGAL}", f"Documento: {_PENDING_DOC}", "Firma: _____________________"],
            ),
            (
                "SOPORTES ADJUNTOS REQUERIDOS",
                [
                    "1. Certificado RUP vigente (expedición <= 30 días).",
                    "2. Certificaciones o actas de liquidación.",
                    "3. Cuadro de conversión a SMMLV si aplica.",
                ],
            ),
        ]
    )
    return doc.build_bytes()


def render_secop_formato4_financiero_docx(draft: dict[str, Any]) -> bytes:
    """Render CCE Formato 4 (Capacidad Financiera y Organizacional RUP)."""
    ctx = _extract_draft_context(draft)
    cap_dim = ctx["capacity_dim"]
    doc = _SecopDocxBuilder(
        header_code="FORMATO 4 CCE · SOBRE 1 CAPACIDAD FINANCIERA",
        doc_title="FORMATO 4 – CAPACIDAD FINANCIERA Y ORGANIZACIONAL (RUP)",
        process_id=ctx["process_id"],
        entity=ctx["entity"],
        synthetic_demo=ctx["synthetic_demo"],
    )
    doc.add_banner(
        "SOBRE 1 · HABILITANTE FINANCIERO Y ORGANIZACIONAL",
        "Indicadores oficiales del Registro Único de Proponentes (Decreto 1082 de 2015) · Sin cifras inventadas",
    )
    doc.add_callout(
        "REGLA DE INTEGRIDAD DE DATOS RUP",
        (
            "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS. "
            if ctx["synthetic_demo"]
            else ""
        )
        + "La plataforma no fabrica indicadores contables. Copie las cifras exactas del certificado RUP vigente al cierre del último ejercicio fiscal y obtenga firma del Contador Público o Revisor Fiscal.",
    )

    doc.add_section_heading("1. Referencia del proceso y evaluación interna de capacidad")
    doc.add_table(
        ["Parámetro", "Valor de referencia"],
        [
            ["Proponente / NIT", f"{ctx['company_name']} — {_PENDING_DOC}"],
            ["Presupuesto oficial del proceso", ctx["budget_text"]],
            ["Rango contractual histórico", ctx["contract_value_range"]],
            ["Estado preliminar capacidad interna", _status_label(cap_dim.get("status"))],
            ["Observación de análisis", _clean_text(cap_dim.get("reason")) or "Validar contra indicadores exactos del pliego."],
        ],
        col_widths=[3600, 6372],
    )

    doc.add_section_heading("2. Indicadores de Capacidad Financiera y Organizacional (Decreto 1082/2015)")
    doc.add_table(
        ["Indicador oficial CCE", "Fórmula contable", "Requisito del pliego", "Valor en RUP del proponente", "Cumple (Sí/No)"],
        [
            ["Índice de Liquidez", "Activo Corriente / Pasivo Corriente", "[Según pliego]", _PENDING_RUP, "[Sí / No]"],
            ["Índice de Endeudamiento", "Pasivo Total / Activo Total (%)", "[Según pliego]", _PENDING_RUP, "[Sí / No]"],
            ["Razón de Cobertura de Intereses", "Utilidad Operacional / Gastos de Intereses", "[Según pliego]", _PENDING_RUP, "[Sí / No]"],
            ["Capital de Trabajo (si aplica)", "Activo Corriente - Pasivo Corriente", "[Según pliego]", _PENDING_RUP, "[Sí / No]"],
            ["Rentabilidad del Patrimonio (ROE)", "Utilidad Operacional / Patrimonio", "[Según pliego]", _PENDING_RUP, "[Sí / No]"],
            ["Rentabilidad del Activo (ROA)", "Utilidad Operacional / Activo Total", "[Según pliego]", _PENDING_RUP, "[Sí / No]"],
        ],
        col_widths=[2200, 2500, 1750, 2122, 1400],
    )

    doc.add_signature_block(
        [
            (
                "REPRESENTANTE LEGAL",
                [f"Nombre: {_PENDING_LEGAL}", f"Documento: {_PENDING_DOC}", f"Empresa: {ctx['company_name']}"],
            ),
            (
                "CONTADOR PÚBLICO / REVISOR FISCAL",
                [
                    "Nombre completo: [Completar por profesional contable]",
                    f"Tarjeta Profesional: {_PENDING_TP}",
                    "Adjuntar copia T.P. y certificado vigencia JCC.",
                ],
            ),
        ]
    )
    return doc.build_bytes()


def render_secop_formato5_parafiscales_docx(draft: dict[str, Any]) -> bytes:
    """Render CCE Formato 5/6 (Certificación de Aportes Seguridad Social y Parafiscales - Art. 50 Ley 789/2002)."""
    ctx = _extract_draft_context(draft)
    doc = _SecopDocxBuilder(
        header_code="FORMATO 5 CCE · SOBRE 1 SEGURIDAD SOCIAL",
        doc_title="FORMATO 5 – CERTIFICACIÓN DE APORTES AL SISTEMA DE SEGURIDAD SOCIAL Y PARAFISCALES",
        process_id=ctx["process_id"],
        entity=ctx["entity"],
        synthetic_demo=ctx["synthetic_demo"],
    )
    doc.add_banner(
        "SOBRE 1 · CUMPLIMIENTO ARTÍCULO 50 LEY 789 DE 2002 Y LEY 828 DE 2003",
        "Certificación de pagos de los últimos seis (6) meses anteriores a la fecha de cierre del proceso",
    )
    if ctx["synthetic_demo"]:
        doc.add_callout(
            "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS",
            "Este borrador de certificación debe validarse contra las planillas PILA pagadas y ser suscrito por el Revisor Fiscal (si la sociedad está obligada) o por el Representante Legal.",
        )

    doc.add_paragraph(
        f"El suscrito [Revisor Fiscal / Representante Legal] de la sociedad {ctx['company_name']}, identificada con {_PENDING_DOC}, en cumplimiento de lo establecido en el artículo 50 de la Ley 789 de 2002, el artículo 23 de la Ley 1150 de 2007 y la Ley 828 de 2003, CERTIFICA:"
    )
    doc.add_paragraph(
        f"Que durante los últimos seis (6) meses anteriores a la fecha de cierre del proceso de selección {ctx['process_id']} convocado por {ctx['entity']}, el proponente ha realizado oportunamente el pago de los aportes de sus empleados por los conceptos relacionados a continuación:"
    )
    doc.add_table(
        ["Sistema / Aporte", "Norma aplicable", "Período verificado (6 meses)", "Estado de pago PILA"],
        [
            ["Sistema General de Seguridad Social en Salud", "Ley 100 de 1993 / Ley 789 de 2002", "[Mes -6 a Mes -1]", "[Al día / Exoneración Art. 114-1 E.T. si aplica]"],
            ["Sistema General de Pensiones", "Ley 100 de 1993", "[Mes -6 a Mes -1]", "[Al día según planillas PILA]"],
            ["Sistema General de Riesgos Laborales (ARL)", "Ley 1562 de 2012", "[Mes -6 a Mes -1]", "[Al día según planillas PILA]"],
            ["Cajas de Compensación Familiar (CCF)", "Ley 21 de 1982 / Ley 789 de 2002", "[Mes -6 a Mes -1]", "[Al día]"],
            ["ICBF y SENA (si aplica según Art. 114-1 E.T.)", "Art. 50 Ley 789 / Ley 1607 de 2012", "[Mes -6 a Mes -1]", "[Al día / Exonerado Art. 114-1 E.T.]"],
        ],
        col_widths=[2900, 2300, 2000, 2772],
    )
    doc.add_paragraph(
        "Nota jurídica: Si la persona jurídica está obligada a tener Revisor Fiscal, la certificación DEBE ser suscrita por el Revisor Fiscal anexando fotocopia de la Tarjeta Profesional y certificado de antecedentes disciplinarios vigente expedido por la Junta Central de Contadores (máximo 3 meses)."
    )
    doc.add_signature_block(
        [
            (
                "REVISOR FISCAL (SI APLICA)",
                [
                    "Nombre: [Completar por Revisor Fiscal]",
                    f"C.C. / T.P.: {_PENDING_TP}",
                    "Vigencia certificado JCC: [DD/MM/AAAA]",
                ],
            ),
            (
                "REPRESENTANTE LEGAL (SI NO TIENE REVISOR FISCAL)",
                [
                    f"Nombre: {_PENDING_LEGAL}",
                    f"Documento: {_PENDING_DOC}",
                    f"Razón social: {ctx['company_name']}",
                ],
            ),
        ]
    )
    return doc.build_bytes()


def _technical_only_sections(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    """Return Sobre 1 technical sections strictly excluding commercial_conditions (Sobre 2)."""
    return [
        sec
        for sec in ctx["sections"]
        if str(sec.get("id") or "").strip().lower() != "commercial_conditions"
    ]


def render_secop_propuesta_tecnica_docx(draft: dict[str, Any]) -> bytes:
    """Render Sobre 1 Technical Proposal DOCX strictly free of Sobre 2 prices."""
    ctx = _extract_draft_context(draft)
    doc = _SecopDocxBuilder(
        header_code="PROPUESTA TÉCNICA · SOBRE 1 SIN PRECIOS",
        doc_title="PROPUESTA TÉCNICA Y METODOLÓGICA DE EJECUCIÓN (SOBRE 1)",
        process_id=ctx["process_id"],
        entity=ctx["entity"],
        synthetic_demo=ctx["synthetic_demo"],
    )
    doc.add_banner(
        "SOBRE 1 · COMPONENTE TÉCNICO (SIN VALORES ECONÓMICOS)",
        "Documento técnico y operativo estructurado conforme al anexo técnico · Excluye precios para proteger el Sobre 2",
    )
    doc.add_callout(
        "CONTROL DE CONFIDENCIALIDAD SOBRE 1 / SOBRE 2",
        (
            "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS. "
            if ctx["synthetic_demo"]
            else ""
        )
        + "Este archivo pertenece al Sobre 1. NO incluya precios unitarios, descuentos, margen ni valor total de la oferta; esos datos se cargan únicamente en el Sobre 2.",
    )

    doc.add_section_heading("1. Ficha técnica del proceso y capacidad del proponente")
    doc.add_table(
        ["Elemento técnico", "Detalle consolidado"],
        [
            ["Entidad contratante / Proceso", f"{ctx['entity']} · {ctx['process_id']}"],
            ["Objeto contractual", ctx["object_text"]],
            ["Código UNSPSC / Ubicación", f"{ctx['unspsc']} · {ctx['municipality']}, {ctx['department']}"],
            ["Proponente", ctx["company_name"]],
            ["Regiones / Cobertura operativa", ", ".join(str(r) for r in ctx["regions"]) or "Por confirmar"],
            ["Sectores de especialidad", ", ".join(str(s) for s in ctx["sectors"]) or "Por confirmar"],
            ["Certificaciones técnicas y calidad", ", ".join(str(c) for c in ctx["certifications"]) or "Por verificar"],
        ],
        col_widths=[3400, 6572],
    )

    doc.add_section_heading("2. Matriz de cumplimiento técnico y requerimientos detectados")
    req_rows: list[list[str]] = []
    for idx, req in enumerate(ctx["requirements"][:12], start=1):
        req_rows.append(
            [
                f"REQ-{idx:02d}",
                _clean_text(req.get("category")) or "Técnico",
                _clean_text(req.get("description") or req.get("text")) or "Por verificar en anexo técnico",
                _status_label(req.get("matchStatus") or req.get("status")),
                _source_label(
                    req.get("source")
                    if isinstance(req.get("source"), dict)
                    else {"source": _clean_text(req.get("source")) or "pliego"}
                ),
            ]
        )
    if not req_rows:
        req_rows.append(
            [
                "REQ-01",
                "Técnico",
                "Cargar y extraer el Pliego de Condiciones oficial para poblar automáticamente los requerimientos del anexo técnico.",
                "Por verificar",
                "Sistema",
            ]
        )
    doc.add_table(
        ["Código", "Categoría", "Requerimiento técnico / alcance", "Estado evaluación", "Fuente"],
        req_rows,
        col_widths=[950, 1450, 4472, 1600, 1500],
    )

    doc.add_section_heading("3. Desarrollo de capítulos técnicos (sin componente económico)")
    for sec in _technical_only_sections(ctx):
        doc.add_paragraph(
            f"[{sec['status']}] {sec['content']}",
            bold_prefix=f"{sec['title']}:",
        )
        if sec.get("reason"):
            doc.add_paragraph(f"Sustento / criterio de revisión: {sec['reason']}", muted=True)

    doc.add_signature_block(
        [
            (
                "REPRESENTANTE LEGAL",
                [f"Nombre: {_PENDING_LEGAL}", f"Documento: {_PENDING_DOC}", f"Razón social: {ctx['company_name']}"],
            ),
            (
                "DIRECTOR TÉCNICO / RESPONSABLE OPERATIVO",
                ["Nombre: [Completar responsable técnico]", "Matrícula / T.P.: [Completar si aplica]", "Validación cronograma y entregables: [OK]"],
            ),
        ]
    )
    return doc.build_bytes()


def render_secop_propuesta_tecnica_pdf(draft: dict[str, Any]) -> bytes:
    """Render Sobre 1 Technical Proposal PDF strictly free of Sobre 2 prices."""
    ctx = _extract_draft_context(draft)
    styles = _pdf_styles()
    story: list[Any] = [
        _pdf_banner_table(
            styles,
            kicker="SOBRE 1 · PROPUESTA TÉCNICA (SIN PRECIOS DEL SOBRE 2)",
            title="PROPUESTA TÉCNICA Y METODOLÓGICA DE EJECUCIÓN",
            subtitle="Cumplimiento técnico, cobertura operativa y requerimientos habilitantes · Libre de valores ofertados",
            process_id=ctx["process_id"],
            entity=ctx["entity"],
        ),
        Spacer(1, 0.25 * cm),
        _pdf_warning_box(
            styles,
            (
                "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS · "
                if ctx["synthetic_demo"]
                else ""
            )
            + "DOCUMENTO DE SOBRE 1: No contiene valores de la oferta económica. Valide cada requerimiento con el anexo técnico definitivo.",
        ),
        Spacer(1, 0.2 * cm),
        Paragraph("1. Ficha técnica y perfil operativo", styles["section"]),
        _pdf_data_table(
            styles,
            ["Elemento técnico", "Detalle consolidado"],
            [
                ["Proceso / Entidad", f"{ctx['process_id']} — {ctx['entity']}"],
                ["Objeto contractual", ctx["object_text"]],
                ["UNSPSC / Ubicación", f"{ctx['unspsc']} · {ctx['municipality']}, {ctx['department']}"],
                ["Proponente", ctx["company_name"]],
                ["Cobertura / Certificaciones", f"{', '.join(str(r) for r in ctx['regions']) or 'Por verificar'} · {', '.join(str(c) for c in ctx['certifications']) or 'Por verificar'}"],
            ],
            [5.4 * cm, 12.5 * cm],
        ),
        Paragraph("2. Capítulos técnicos (Sobre 1)", styles["section"]),
    ]
    for sec in _technical_only_sections(ctx):
        story.append(
            Paragraph(
                f"<b>{_xml_escape(sec['title'])} [{_xml_escape(sec['status'])}]:</b> {_xml_escape(sec['content'])}",
                styles["body"],
            )
        )
    return _build_secop_pdf(
        header_code="PROPUESTA TÉCNICA · SOBRE 1 SIN PRECIOS",
        process_id=ctx["process_id"],
        synthetic_demo=ctx["synthetic_demo"],
        story=story,
    )


def render_secop_oferta_economica_xlsx(
    draft: dict[str, Any],
    *,
    scenario: dict[str, Any] | None = None,
) -> bytes:
    """Render Sobre 2 Economic Offer XLSX with live formulas, IVA, and SECOP II reconciliation."""
    ctx = _extract_draft_context(draft)
    wb = Workbook()
    ws = wb.active
    ws.title = "Oferta Economica"

    navy_fill = PatternFill("solid", fgColor="0F4C81")
    teal_fill = PatternFill("solid", fgColor="0D9488")
    surface_fill = PatternFill("solid", fgColor="F1F5F9")
    warn_fill = PatternFill("solid", fgColor="FEF3C7")
    total_fill = PatternFill("solid", fgColor="E0F2FE")
    white_bold = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    label_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
    body_font = Font(name="Calibri", size=10, color="1E293B")
    warn_font = Font(name="Calibri", size=10, bold=True, color="78350F")
    total_font = Font(name="Calibri", size=11, bold=True, color="0F4C81")
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    cop_fmt = '"$ "#,##0'
    pct_fmt = "0.0%"

    ws.merge_cells("A1:I1")
    ws["A1"] = f"SOBRE 2 · FORMATO OFERTA ECONÓMICA DETALLADA — PROCESO {ctx['process_id']}"
    ws["A1"].font = title_font
    ws["A1"].fill = navy_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells("A2:I2")
    banner_note = (
        "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS · CARGAR EXCLUSIVAMENTE EN EL SOBRE 2 / MÓDULO ECONÓMICO DE SECOP II"
        if ctx["synthetic_demo"]
        else "CONFIDENCIAL SOBRE 2 · CARGAR EXCLUSIVAMENTE EN EL MÓDULO ECONÓMICO DE SECOP II (NO MEZCLAR CON SOBRE 1)"
    )
    ws["A2"] = banner_note
    ws["A2"].font = warn_font
    ws["A2"].fill = warn_fill
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22

    budget_num = _to_float(ctx["budget"]) or 0.0
    scenario_rec = (
        _to_float(
            scenario.get("recommendedOffer")
            if scenario.get("recommendedOffer") is not None
            else scenario.get("priceCop")
        )
        if isinstance(scenario, dict)
        else None
    )
    scenario_cost = (
        _to_float(
            scenario.get("estimatedCost")
            if scenario.get("estimatedCost") is not None
            else scenario.get("costCop")
        )
        if isinstance(scenario, dict)
        else None
    )
    default_offer_total = float(scenario_rec) if scenario_rec is not None else (round(budget_num * 0.94, 0) if budget_num > 0 else 0.0)

    meta_rows = [
        ("Entidad contratante:", ctx["entity"], "Presupuesto Oficial (COP):", budget_num if budget_num > 0 else 0),
        ("Proponente:", ctx["company_name"], "NIT Proponente:", ctx["nit"]),
        ("Objeto del contrato:", ctx["object_text"], "Vigencia de la oferta:", "90 días calendario"),
    ]
    for offset, (l1, v1, l2, v2) in enumerate(meta_rows, start=4):
        ws.cell(row=offset, column=1, value=l1).font = label_font
        ws.merge_cells(start_row=offset, start_column=2, end_row=offset, end_column=5)
        ws.cell(row=offset, column=2, value=v1).font = body_font
        ws.cell(row=offset, column=6, value=l2).font = label_font
        ws.merge_cells(start_row=offset, start_column=7, end_row=offset, end_column=9)
        c2 = ws.cell(row=offset, column=7, value=v2)
        c2.font = body_font
        if offset == 4:
            c2.number_format = cop_fmt
        for col in range(1, 10):
            cell = ws.cell(row=offset, column=col)
            cell.fill = surface_fill
            cell.border = border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.row_dimensions[offset].height = 22

    headers = [
        "Ítem",
        "Código UNSPSC / Ref.",
        "Descripción del bien, obra o servicio (según Anexo Técnico)",
        "Unidad",
        "Cantidad",
        "Valor Unitario (COP sin IVA)",
        "Valor Parcial (COP)",
        "Tarifa IVA",
        "Valor Total con IVA (COP)",
    ]
    header_row = 8
    for idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=idx, value=title)
        cell.font = header_font
        cell.fill = teal_fill
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[header_row].height = 28

    base_total = round(default_offer_total / 1.19, 0) if default_offer_total > 0 else 0.0
    template_items = [
        ("1", ctx["unspsc"], "[Componente principal 1 — ajustar ítems al Formulario de Precios del pliego]", "Global", 1, round(base_total * 0.55, 0) if base_total > 0 else 0, 0.19),
        ("2", ctx["unspsc"], "[Componente técnico / implementación / entregas parciales]", "Global", 1, round(base_total * 0.30, 0) if base_total > 0 else 0, 0.19),
        ("3", ctx["unspsc"], "[Soporte, documentación, garantías y cierre contractual]", "Global", 1, round(base_total - round(base_total * 0.55, 0) - round(base_total * 0.30, 0), 0) if base_total > 0 else 0, 0.19),
        ("4", ctx["unspsc"], "[Ítem adicional opcional según anexo económico oficial]", "Unidad", 0, 0, 0.19),
        ("5", ctx["unspsc"], "[Ítem adicional opcional según anexo económico oficial]", "Unidad", 0, 0, 0.19),
    ]
    first_item_row = header_row + 1
    last_item_row = first_item_row + len(template_items) - 1
    for offset, (item_no, unspsc_code, desc, unit, qty, unit_price, iva_rate) in enumerate(template_items):
        row = first_item_row + offset
        ws.cell(row=row, column=1, value=item_no).alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=row, column=2, value=unspsc_code).alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=row, column=3, value=desc).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.cell(row=row, column=4, value=unit).alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=row, column=5, value=qty).alignment = Alignment(horizontal="right", vertical="center")
        c_unit = ws.cell(row=row, column=6, value=unit_price)
        c_unit.number_format = cop_fmt
        c_parcial = ws.cell(row=row, column=7, value=f"=E{row}*F{row}")
        c_parcial.number_format = cop_fmt
        c_iva = ws.cell(row=row, column=8, value=iva_rate)
        c_iva.number_format = pct_fmt
        c_tot = ws.cell(row=row, column=9, value=f"=ROUND(G{row}*(1+H{row}),0)")
        c_tot.number_format = cop_fmt
        for col in range(1, 10):
            cell = ws.cell(row=row, column=col)
            cell.font = body_font
            cell.border = border
        ws.row_dimensions[row].height = 24

    sub_row = last_item_row + 2
    ws.cell(row=sub_row, column=6, value="SUBTOTAL ANTES DE IVA (COP)").font = label_font
    ws.merge_cells(start_row=sub_row, start_column=6, end_row=sub_row, end_column=8)
    ws.cell(row=sub_row, column=9, value=f"=SUM(G{first_item_row}:G{last_item_row})").number_format = cop_fmt

    iva_row = sub_row + 1
    ws.cell(row=iva_row, column=6, value="TOTAL IVA LIQUIDADO (COP)").font = label_font
    ws.merge_cells(start_row=iva_row, start_column=6, end_row=iva_row, end_column=8)
    ws.cell(row=iva_row, column=9, value=f"=SUM(I{first_item_row}:I{last_item_row})-I{sub_row}").number_format = cop_fmt

    total_row = iva_row + 1
    ws.cell(row=total_row, column=6, value="VALOR TOTAL OFERTA ECONÓMICA (COP)").font = total_font
    ws.merge_cells(start_row=total_row, start_column=6, end_row=total_row, end_column=8)
    total_cell = ws.cell(row=total_row, column=9, value=f"=SUM(I{first_item_row}:I{last_item_row})")
    total_cell.font = total_font
    total_cell.number_format = cop_fmt

    diff_row = total_row + 1
    ws.cell(row=diff_row, column=6, value="HOLGURA VS PRESUPUESTO OFICIAL (COP)").font = label_font
    ws.merge_cells(start_row=diff_row, start_column=6, end_row=diff_row, end_column=8)
    diff_cell = ws.cell(row=diff_row, column=9, value=f'=IF(G4>0,G4-I{total_row},"Sin presupuesto")')
    diff_cell.font = label_font
    diff_cell.number_format = cop_fmt

    for r in (sub_row, iva_row, total_row, diff_row):
        for col in range(6, 10):
            c = ws.cell(row=r, column=col)
            c.border = border
            c.fill = total_fill if r == total_row else surface_fill
            c.alignment = Alignment(horizontal="right" if col == 9 else "left", vertical="center")
        ws.row_dimensions[r].height = 22

    widths = [7, 15, 44, 11, 11, 20, 20, 12, 22]
    for col_idx, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = w

    # Sheet 2: Referencia interna de costos y sensibilidad (NO cargar en SECOP II)
    ws_ref = wb.create_sheet("Referencia Costos")
    ws_ref["A1"] = "REFERENCIA INTERNA DE COSTOS Y MARGEN (NO SUBIR A SECOP II)"
    ws_ref["A1"].font = white_bold
    ws_ref["A1"].fill = navy_fill
    ws_ref.merge_cells("A1:D1")
    ref_rows = [
        ("Presupuesto oficial del proceso", budget_num if budget_num > 0 else "No informado"),
        ("Costo directo estimado (simulación)", float(scenario_cost) if scenario_cost is not None else "Ejecutar simulación en Propuestas"),
        ("Oferta recomendada interna", float(scenario_rec) if scenario_rec is not None else "Ejecutar simulación en Propuestas"),
        ("Nota de control", "Esta pestaña es exclusivamente para verificación financiera interna antes de digitar la oferta en SECOP II."),
    ]
    for r_idx, (k, v) in enumerate(ref_rows, start=3):
        ws_ref.cell(row=r_idx, column=1, value=k).font = label_font
        c_val = ws_ref.cell(row=r_idx, column=2, value=v)
        c_val.font = body_font
        if isinstance(v, float):
            c_val.number_format = cop_fmt
        ws_ref.cell(row=r_idx, column=1).border = border
        c_val.border = border
    ws_ref.column_dimensions["A"].width = 38
    ws_ref.column_dimensions["B"].width = 36

    # Sheet 3: Guía paso a paso para SECOP II
    ws_guide = wb.create_sheet("Guia Carga SECOP II")
    ws_guide["A1"] = "GUÍA OPERATIVA PARA CARGAR DOCUMENTOS EN SECOP II"
    ws_guide["A1"].font = white_bold
    ws_guide["A1"].fill = navy_fill
    ws_guide.merge_cells("A1:B1")
    steps = [
        ("Paso 1", "Verifique que el Sobre 1 (Formato 1, 3, 4, 5 y Propuesta Técnica) NO contenga precios ni márgenes."),
        ("Paso 2", "Complete todos los campos entre corchetes [...] y concilie Formato 3 y Formato 4 contra el certificado RUP vigente."),
        ("Paso 3", "Recoja firma del Representante Legal y, cuando aplique, firma + Tarjeta Profesional del Contador o Revisor Fiscal."),
        ("Paso 4", "Cargue los documentos del Sobre 1 en la sección jurídica/técnica de SECOP II y verifique los valores unitarios en el módulo económico (Sobre 2)."),
        ("Paso 5", "Envíe la oferta únicamente por un usuario autorizado dentro de la plataforma oficial SECOP II antes del cierre."),
    ]
    for idx, (step_title, step_desc) in enumerate(steps, start=3):
        ws_guide.cell(row=idx, column=1, value=step_title).font = label_font
        ws_guide.cell(row=idx, column=2, value=step_desc).font = body_font
        ws_guide.cell(row=idx, column=1).border = border
        ws_guide.cell(row=idx, column=2).border = border
    ws_guide.column_dimensions["A"].width = 16
    ws_guide.column_dimensions["B"].width = 96

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def render_secop_upload_kit_zip(
    draft: dict[str, Any],
    *,
    scenario: dict[str, Any] | None = None,
) -> bytes:
    """Bundle CCE-structured Sobre 1 and Sobre 2 templates inside an internal preparation ZIP."""
    ctx = _extract_draft_context(draft)
    guide_text = "\n".join(
        [
            "KIT DE PREPARACIÓN DOCUMENTAL SECOP II — NO CONSTITUYE PRESENTACIÓN OFICIAL",
            f"Proceso: {ctx['process_id']} | Entidad: {ctx['entity']}",
            f"Proponente: {ctx['company_name']}",
            (
                "ADVERTENCIA: DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS."
                if ctx["synthetic_demo"]
                else "ADVERTENCIA: Complete todos los campos [...] antes de firmar y cargar."
            ),
            "",
            "ESTRUCTURA POR SOBRES SECOP II:",
            "1. interno/sobre1_juridico_habilitante/",
            "   - Formato_1_Carta_Presentacion_CCE.docx y .pdf (10 declaraciones CCE)",
            "   - Formato_3_Experiencia_Proponente_CCE.docx",
            "   - Formato_4_Capacidad_Financiera_RUP_CCE.docx",
            "   - Formato_5_Certificacion_Parafiscales_Ley789_CCE.docx",
            "2. interno/sobre1_tecnico_sin_precios/",
            "   - Propuesta_Tecnica_Sobre1_Sin_Precios.docx y .pdf",
            "3. interno/sobre2_economico_separado/",
            "   - Formato_Oferta_Economica_Sobre2.xlsx (con fórmulas de IVA y comparación vs presupuesto)",
            "",
            "REGLA CRÍTICA DE SECOP II: Nunca cargue archivos de Sobre 2 dentro del Sobre 1.",
        ]
    )

    files: dict[str, bytes] = {
        "interno/00_GUIA_CARGA_SECOP_II.txt": guide_text.encode("utf-8"),
        "interno/sobre1_juridico_habilitante/Formato_1_Carta_Presentacion_CCE.docx": render_secop_formato1_docx(draft),
        "interno/sobre1_juridico_habilitante/Formato_1_Carta_Presentacion_CCE.pdf": render_secop_formato1_pdf(draft),
        "interno/sobre1_juridico_habilitante/Formato_3_Experiencia_Proponente_CCE.docx": render_secop_formato3_experiencia_docx(draft),
        "interno/sobre1_juridico_habilitante/Formato_4_Capacidad_Financiera_RUP_CCE.docx": render_secop_formato4_financiero_docx(draft),
        "interno/sobre1_juridico_habilitante/Formato_5_Certificacion_Parafiscales_Ley789_CCE.docx": render_secop_formato5_parafiscales_docx(draft),
        "interno/sobre1_tecnico_sin_precios/Propuesta_Tecnica_Sobre1_Sin_Precios.docx": render_secop_propuesta_tecnica_docx(draft),
        "interno/sobre1_tecnico_sin_precios/Propuesta_Tecnica_Sobre1_Sin_Precios.pdf": render_secop_propuesta_tecnica_pdf(draft),
        "interno/sobre2_economico_separado/Formato_Oferta_Economica_Sobre2.xlsx": render_secop_oferta_economica_xlsx(
            draft, scenario=scenario
        ),
    }

    manifest = {
        "submissionAllowed": False,
        "envelopeSeparation": True,
        "processId": ctx["process_id"],
        "entity": ctx["entity"],
        "companyName": ctx["company_name"],
        "syntheticDemo": ctx["synthetic_demo"],
        "generatedAt": ctx["generated_at"],
        "files": [
            {
                "path": path,
                "sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
            }
            for path, content in files.items()
        ],
    }
    files["interno/manifest.json"] = json.dumps(
        manifest, ensure_ascii=False, indent=2
    ).encode("utf-8")

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path, content in files.items():
            zf.writestr(path, content)
    return buffer.getvalue()
