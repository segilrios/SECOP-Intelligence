from io import BytesIO
import hashlib
import json
import xml.etree.ElementTree as ET
import zipfile

from openpyxl import load_workbook
from pypdf import PdfReader

from processing.secop_templates import (
    render_secop_formato1_docx,
    render_secop_formato1_pdf,
    render_secop_formato3_experiencia_docx,
    render_secop_formato4_financiero_docx,
    render_secop_formato5_parafiscales_docx,
    render_secop_oferta_economica_xlsx,
    render_secop_propuesta_tecnica_docx,
    render_secop_propuesta_tecnica_pdf,
    render_secop_upload_kit_zip,
)


def _sample_draft(*, synthetic: bool = True) -> dict:
    return {
        "processId": "LP-2026-0099",
        "title": "Modernización de plataforma analítica e infraestructura TIC",
        "entity": "Ministerio de Ciencia y Tecnología",
        "budgetCop": 450_000_000,
        "syntheticDemo": synthetic,
        "syntheticCompany": synthetic,
        "submissionAllowed": False,
        "officialCheck": {
            "phase": "Presentación de ofertas",
            "deadlineAt": "2026-12-20T17:00:00Z",
        },
        "companyProfile": {
            "razon_social": "Soluciones Andinas S.A.S.",
            "nit": "900.123.456-7",
            "region": "Bogotá D.C.",
            "sector": "Tecnología & Analítica",
            "certifications": ["ISO 9001:2015", "ISO 27001"],
        },
        "companySummary": {
            "companyName": "Soluciones Andinas S.A.S.",
            "experienceYearsRange": {"min": 6, "max": 8},
            "contractValueCopRange": {"min": 120_000_000, "max": 520_000_000},
            "certifications": ["ISO 9001:2015", "ISO 27001"],
            "regions": ["Bogotá D.C.", "Antioquia"],
            "sectors": ["Software", "Datos"],
            "syntheticCompany": synthetic,
        },
        "companyAssessment": {
            "dimensions": {
                "finances": {
                    "status": "verificado",
                    "reason": "Capacidad financiera dentro de rango histórico declarado.",
                },
                "experience": {
                    "opportunityUnspsc": "43232300",
                    "matchingExamples": [
                        {
                            "contractId": "CT-2024-018",
                            "clientEntity": "Alcaldía de Medellín",
                            "objectText": "Implementación de bodega de datos & analítica pública",
                            "unspscCode": "43232300",
                            "valueCopRange": {"min": 210_000_000, "max": 240_000_000},
                            "start": "2024-02-01",
                            "end": "2024-11-30",
                            "actStatus": "Liquidado",
                        }
                    ],
                },
            }
        },
        "requirements": [
            {
                "category": "Técnico",
                "description": "Disponibilidad SLA >= 99.5% con soporte en español.",
                "matchStatus": "cumple_preliminar",
                "source": "pliego",
            }
        ],
        "proposalSections": [
            {
                "id": "executive_summary",
                "title": "Resumen ejecutivo y comprensión del objeto",
                "status": "completo",
                "content": "Metodología ágil en 4 fases para garantizar continuidad del servicio.",
                "reason": "Respaldado en objeto del pliego y perfil.",
                "sources": ["secop"],
            },
            {
                "id": "commercial_conditions",
                "title": "Condiciones comerciales y margen Sobre 2",
                "status": "revisar",
                "content": "PRECIO SECRETO SOBRE 2: Valor total ofertado $420.000.000 COP con margen 14%.",
                "reason": "Solo Sobre 2.",
                "sources": ["empresa"],
            },
        ],
    }


def _assert_valid_docx_bytes(raw: bytes) -> dict[str, str]:
    texts: dict[str, str] = {}
    with zipfile.ZipFile(BytesIO(raw)) as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "_rels/.rels" in names
        assert "word/_rels/document.xml.rels" in names
        assert "word/document.xml" in names
        assert "word/header1.xml" in names
        assert "word/footer1.xml" in names
        assert "word/styles.xml" in names
        for name in names:
            if name.endswith(".xml") or name.endswith(".rels"):
                content = zf.read(name).decode("utf-8")
                ET.fromstring(content)
                texts[name] = content
    assert 'w:w="12240"' in texts["word/document.xml"]
    assert 'w:h="15840"' in texts["word/document.xml"]
    assert 'w:instr="PAGE"' in texts["word/footer1.xml"]
    assert 'w:instr="NUMPAGES"' in texts["word/footer1.xml"]
    return texts


def test_formato1_docx_and_pdf_include_all_cce_clauses_and_synthetic_notice():
    draft = _sample_draft(synthetic=True)
    docx_xml = _assert_valid_docx_bytes(render_secop_formato1_docx(draft))
    doc_text = docx_xml["word/document.xml"]
    assert "FORMATO 1 – CARTA DE PRESENTACIÓN DE LA OFERTA" in doc_text
    assert "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS" in doc_text
    assert "Ley 80 de 1993" in doc_text
    assert "artículo 442 del Código Penal" in doc_text
    assert "Ley 789 de 2002" in doc_text
    assert "noventa (90) días calendario" in doc_text
    assert "[Completar por representante legal]" in doc_text

    reader = PdfReader(BytesIO(render_secop_formato1_pdf(draft)))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "FORMATO 1" in pdf_text
    assert "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS" in pdf_text
    assert "artículo 442" in pdf_text


def test_formato1_non_synthetic_omits_demo_warning():
    draft = _sample_draft(synthetic=False)
    docx_xml = _assert_valid_docx_bytes(render_secop_formato1_docx(draft))
    assert "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS" not in docx_xml["word/document.xml"]
    assert "REGLA DE INALTERABILIDAD CCE" in docx_xml["word/document.xml"]


def test_formato3_formato4_and_formato5_docx_are_structured_and_conservative():
    draft = _sample_draft(synthetic=True)
    f3 = _assert_valid_docx_bytes(render_secop_formato3_experiencia_docx(draft))["word/document.xml"]
    assert "CT-2024-018" in f3
    assert "Alcaldía de Medellín" in f3
    assert "[Consecutivo RUP #2]" in f3

    f4 = _assert_valid_docx_bytes(render_secop_formato4_financiero_docx(draft))["word/document.xml"]
    for label in (
        "Índice de Liquidez",
        "Índice de Endeudamiento",
        "Razón de Cobertura de Intereses",
        "Rentabilidad del Patrimonio (ROE)",
        "Rentabilidad del Activo (ROA)",
        "[Diligenciar según RUP vigente]",
        "CONTADOR PÚBLICO / REVISOR FISCAL",
    ):
        assert label in f4

    f5 = _assert_valid_docx_bytes(render_secop_formato5_parafiscales_docx(draft))["word/document.xml"]
    assert "Ley 789 de 2002" in f5
    assert "Ley 828 de 2003" in f5
    assert "REVISOR FISCAL" in f5


def test_propuesta_tecnica_strictly_excludes_sobre2_commercial_conditions():
    draft = _sample_draft(synthetic=True)
    tech_docx = _assert_valid_docx_bytes(render_secop_propuesta_tecnica_docx(draft))["word/document.xml"]
    assert "Metodología ágil en 4 fases" in tech_docx
    assert "PRECIO SECRETO SOBRE 2" not in tech_docx
    assert "$420.000.000" not in tech_docx

    reader = PdfReader(BytesIO(render_secop_propuesta_tecnica_pdf(draft)))
    tech_pdf = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Metodología ágil en 4 fases" in tech_pdf
    assert "PRECIO SECRETO SOBRE 2" not in tech_pdf


def test_oferta_economica_xlsx_contains_live_formulas_and_three_sheets():
    draft = _sample_draft(synthetic=True)
    raw = render_secop_oferta_economica_xlsx(
        draft,
        scenario={"recommendedOffer": 415_000_000, "estimatedCost": 350_000_000},
    )
    wb = load_workbook(BytesIO(raw), data_only=False)
    assert wb.sheetnames == ["Oferta Economica", "Referencia Costos", "Guia Carga SECOP II"]
    ws = wb["Oferta Economica"]
    assert ws["G9"].value == "=E9*F9"
    assert ws["I9"].value == "=ROUND(G9*(1+H9),0)"
    assert ws["I15"].value == "=SUM(G9:G13)"
    assert ws["I17"].value == "=SUM(I9:I13)"
    assert ws["I18"].value == '=IF(G4>0,G4-I17,"Sin presupuesto")'
    assert wb["Referencia Costos"]["B4"].value == 350_000_000.0
    assert wb["Referencia Costos"]["B5"].value == 415_000_000.0


def test_secop_upload_kit_zip_separates_envelopes_and_verifies_sha256():
    draft = _sample_draft(synthetic=True)
    raw_zip = render_secop_upload_kit_zip(draft, scenario={"recommendedOffer": 415_000_000})
    with zipfile.ZipFile(BytesIO(raw_zip)) as zf:
        names = set(zf.namelist())
        assert "interno/manifest.json" in names
        assert "interno/00_GUIA_CARGA_SECOP_II.txt" in names
        assert "interno/sobre1_juridico_habilitante/Formato_1_Carta_Presentacion_CCE.docx" in names
        assert "interno/sobre1_juridico_habilitante/Formato_1_Carta_Presentacion_CCE.pdf" in names
        assert "interno/sobre1_juridico_habilitante/Formato_3_Experiencia_Proponente_CCE.docx" in names
        assert "interno/sobre1_juridico_habilitante/Formato_4_Capacidad_Financiera_RUP_CCE.docx" in names
        assert "interno/sobre1_juridico_habilitante/Formato_5_Certificacion_Parafiscales_Ley789_CCE.docx" in names
        assert "interno/sobre1_tecnico_sin_precios/Propuesta_Tecnica_Sobre1_Sin_Precios.docx" in names
        assert "interno/sobre1_tecnico_sin_precios/Propuesta_Tecnica_Sobre1_Sin_Precios.pdf" in names
        assert "interno/sobre2_economico_separado/Formato_Oferta_Economica_Sobre2.xlsx" in names

        manifest = json.loads(zf.read("interno/manifest.json").decode("utf-8"))
        assert manifest["submissionAllowed"] is False
        assert manifest["envelopeSeparation"] is True
        assert manifest["syntheticDemo"] is True
        for entry in manifest["files"]:
            assert entry["path"].startswith("interno/")
            actual_sha = hashlib.sha256(zf.read(entry["path"])).hexdigest()
            assert actual_sha == entry["sha256"]


def test_oferta_economica_xlsx_parses_string_budget_and_live_simulator_keys():
    draft = _sample_draft(synthetic=False)
    draft["budgetCop"] = "125538258"
    raw = render_secop_oferta_economica_xlsx(
        draft,
        scenario={"priceCop": "118000000", "costCop": "102941372"},
    )
    wb = load_workbook(BytesIO(raw), data_only=False)
    ws = wb["Oferta Economica"]
    assert ws["G4"].value == 125538258.0
    assert ws["F9"].value > 0
    assert wb["Referencia Costos"]["B4"].value == 102941372.0
    assert wb["Referencia Costos"]["B5"].value == 118000000.0
