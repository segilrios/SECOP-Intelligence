from processing.drafts import partial_draft


def test_partial_draft_preserves_source_and_does_not_invent_eligibility():
    raw = {"id_del_proceso": "demo", "precio_base": "123", "descripcion": "Información de prueba"}
    opportunity = {"processId": "demo", "title": "Proceso", "budgetCop": "123", "raw": raw}
    company = {"sha256": "fixture", "inventory": [], "synthetic": True}
    source = {"source": "fixture", "retrievedAt": "2026-01-01", "filters": {"limit": 1}}
    draft = partial_draft(opportunity, company, source)
    assert draft["status"] == "partial"
    assert draft["eligibility"] == "por_verificar"
    assert draft["prediction"]["probability"] is None
    assert draft["evidence"]["raw"] == raw
    assert "Inventario empresarial verificable" in draft["missingFields"]
    assert draft["syntheticCompany"]


def test_draft_pdf_contains_source_and_pending_items():
    from io import BytesIO
    from pypdf import PdfReader
    from processing.documents import render_partial_draft_pdf

    source = {"source": "fixture.example", "retrievedAt": "2026-01-01", "filters": {}}
    draft = partial_draft({"processId": "demo", "title": "Proceso", "raw": {}},
                          {"sha256": "demo", "inventory": [], "synthetic": True}, source)
    pdf = render_partial_draft_pdf(draft)
    text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)
    assert "demo" in text
    assert "fixture.example" in text
    assert "habilitación" in text
    assert "ficticia" in text


def test_editable_docx_and_internal_zip_manifest():
    import hashlib
    import json
    import xml.etree.ElementTree as ET
    from io import BytesIO
    from zipfile import ZipFile
    from processing.documents import render_internal_draft_zip, render_partial_draft_docx, render_proposal_packet_xlsx

    source = {"source": "fixture.example", "retrievedAt": "2026-01-01", "filters": {}}
    draft = partial_draft({"processId": "demo", "title": "Equipo <eléctrico>", "raw": {}},
                          {"sha256": "demo", "inventory": [], "synthetic": True}, source)
    with ZipFile(BytesIO(render_partial_draft_docx(draft))) as document:
        xml = document.read("word/document.xml")
        root = ET.fromstring(xml)
        assert "Equipo <eléctrico>" in " ".join(root.itertext())
    with ZipFile(BytesIO(render_internal_draft_zip(draft))) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["status"] == "expediente_interno_de_preparacion"
        assert manifest["submissionAllowed"] is False
        for item in manifest["files"]:
            assert item["path"].startswith("interno/")
            assert hashlib.sha256(archive.read(item["path"])).hexdigest() == item["sha256"]
        assert "interno/evaluacion.xlsx" in archive.namelist()
        assert not any(name.startswith("publico/") for name in archive.namelist())


def test_internal_xlsx_contains_official_status_and_company_gaps():
    from io import BytesIO
    from openpyxl import load_workbook
    from processing.documents import render_proposal_packet_xlsx

    draft = partial_draft({"processId": "CO1.REQ.1", "title": "Vigilancia", "budgetCop": "100",
                           "sourceStatus": "Borrador", "vigency": "no_publicado", "raw": {}},
                          {"sha256": "synthetic", "inventory": [], "synthetic": True},
                          {"source": "fixture", "retrievedAt": "2026-01-01", "filters": {}})
    draft["officialCheck"] = {"status": "no_publicado", "sourceStatus": "Borrador", "deadlineAt": None}
    workbook = load_workbook(BytesIO(render_proposal_packet_xlsx(draft)), data_only=True)
    assert set(workbook.sheetnames) == {"Resumen", "Finanzas", "Capacidad", "Experiencia", "Comparables", "Pendientes"}
    values = [cell.value for row in workbook["Resumen"].iter_rows() for cell in row]
    assert "Borrador" in values
    assert "No" in values


def test_narrative_sections_survive_all_internal_download_formats():
    import json
    import xml.etree.ElementTree as ET
    from io import BytesIO
    from zipfile import ZipFile
    from openpyxl import load_workbook
    from pypdf import PdfReader
    from processing.documents import (render_internal_draft_zip, render_partial_draft_docx,
                                      render_partial_draft_pdf, render_proposal_packet_xlsx)

    draft = partial_draft({"processId": "CO1.REQ.demo", "title": "Vigilancia", "raw": {}},
                          {"sha256": "synthetic", "inventory": [], "synthetic": True},
                          {"source": "fixture", "retrievedAt": "2026-01-01", "filters": {}})
    draft.update({
        "narrativeStatus": "blocked", "modelInvoked": False,
        "proposalSections": [{"id": "technical_approach", "title": "Enfoque técnico",
            "status": "blocked", "content": "", "reason": "Faltan pliegos oficiales.",
            "sources": [], "humanReviewRequired": True}],
    })

    pdf_text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(render_partial_draft_pdf(draft))).pages)
    assert "Enfoque técnico" in pdf_text
    assert "Plantilla vacía" in pdf_text
    assert "Faltan pliegos oficiales" in pdf_text

    with ZipFile(BytesIO(render_partial_draft_docx(draft))) as docx:
        docx_text = " ".join(ET.fromstring(docx.read("word/document.xml")).itertext())
    assert "Enfoque técnico" in docx_text
    assert "Plantilla vacía" in docx_text

    workbook = load_workbook(BytesIO(render_proposal_packet_xlsx(draft)), data_only=True)
    narrative = workbook["Propuesta narrativa"]
    narrative_values = [cell.value for row in narrative.iter_rows() for cell in row]
    assert "Enfoque técnico" in narrative_values
    assert "Faltan pliegos oficiales." in narrative_values

    with ZipFile(BytesIO(render_internal_draft_zip(draft))) as archive:
        sections = json.loads(archive.read("interno/secciones_propuesta.json"))
        assert sections["modelInvoked"] is False
        assert sections["submissionAllowed"] is False
        assert sections["sections"][0]["content"] == ""
        assert "interno/secciones_propuesta.json" in archive.namelist()


def test_awarded_supplier_and_monthly_aggregates_reach_all_internal_formats():
    import json
    from io import BytesIO
    from zipfile import ZipFile
    from openpyxl import load_workbook
    from pypdf import PdfReader
    from processing.documents import (render_internal_draft_zip, render_partial_draft_docx,
                                      render_partial_draft_pdf, render_proposal_packet_xlsx)

    draft = partial_draft({"processId": "CO1.REQ.demo", "title": "Vigilancia", "raw": {}},
                          {"sha256": "snapshot", "inventory": [], "synthetic": True},
                          {"source": "SECOP fixture", "retrievedAt": "2026-11-30", "filters": {}})
    market = {"status": "ok", "period": {"startInclusive": "2023-11-30", "endExclusive": "2026-11-30"},
        "filters": {"unspsc": "V1.92121504", "contractType": "Vigilancia"},
        "contracts": {"source": "https://www.datos.gov.co/resource/jbjy-vk9h.json", "aggregateRows": [],
            "topAwardedSuppliers": {"source": "https://www.datos.gov.co/resource/jbjy-vk9h.json",
                "period": {"startInclusive": "2023-11-30", "endExclusive": "2026-11-30"},
                "aggregateRows": [{"supplierName": "Empresa Pública Ejemplo", "contractCount": 2,
                                   "medianCop": "5000000", "totalCop": "10000000"}]},
            "monthlyAwards": {"source": "https://www.datos.gov.co/resource/jbjy-vk9h.json",
                "dateField": "fecha_de_firma", "grouping": "date_trunc_ym(fecha_de_firma)",
                "period": {"startInclusive": "2023-11-30", "endExclusive": "2026-11-30"},
                "aggregateRows": [{"month": "2025-04-01", "contractCount": 2,
                                   "medianCop": "5000000", "totalCop": "10000000"}]}}}
    draft["historicalComparables"] = market
    draft["evidence"]["historicalComparables"] = market

    pdf_text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(render_partial_draft_pdf(draft))).pages)
    assert "Empresa Pública Ejemplo" in pdf_text and "2025-04-01" in pdf_text
    assert "no son recomendaciones ni predicciones" in pdf_text
    with ZipFile(BytesIO(render_partial_draft_docx(draft))) as docx:
        docx_text = " ".join(__import__("xml.etree.ElementTree", fromlist=["ElementTree"]).fromstring(
            docx.read("word/document.xml")).itertext())
    assert "Empresa Pública Ejemplo" in docx_text and "2025-04-01" in docx_text
    workbook = load_workbook(BytesIO(render_proposal_packet_xlsx(draft)), data_only=True)
    market_values = [cell.value for row in workbook["Comparables"].iter_rows() for cell in row]
    assert "Empresa Pública Ejemplo" in market_values and "2025-04-01" in market_values
    assert "https://www.datos.gov.co/resource/jbjy-vk9h.json" in market_values
    with ZipFile(BytesIO(render_internal_draft_zip(draft))) as archive:
        evidence = json.loads(archive.read("interno/evidencia.json"))
        supplier = evidence["historicalComparables"]["contracts"]["topAwardedSuppliers"]["aggregateRows"][0]
        assert supplier["supplierName"] == "Empresa Pública Ejemplo"
        assert "documento_proveedor" not in supplier
        assert evidence["historicalComparables"]["contracts"]["monthlyAwards"]["grouping"] == "date_trunc_ym(fecha_de_firma)"


def test_demo_is_identified_in_each_export():
    import json
    from io import BytesIO
    from zipfile import ZipFile
    from openpyxl import load_workbook
    from pypdf import PdfReader
    from processing.documents import render_internal_draft_zip, render_partial_draft_pdf, render_partial_draft_docx, render_proposal_packet_xlsx
    draft = partial_draft({"processId": "demo", "raw": {}},
                          {"sha256": "synthetic", "inventory": [], "synthetic": True},
                          {"source": "fixture", "retrievedAt": "2026-01-01", "filters": {}})
    draft.update({"syntheticDemo": True, "proposalSections": []})
    pdf = " ".join(page.extract_text() for page in PdfReader(BytesIO(render_partial_draft_pdf(draft))).pages)
    assert "DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS" in pdf
    with ZipFile(BytesIO(render_partial_draft_docx(draft))) as doc:
        assert b'DEMOSTRACI' in doc.read('word/document.xml')
    book = load_workbook(BytesIO(render_proposal_packet_xlsx(draft)), data_only=True)
    assert book['Resumen']['A2'].value == 'DEMOSTRACIÓN CON DATOS FICTICIOS'
    with ZipFile(BytesIO(render_internal_draft_zip(draft))) as archive:
        assert json.loads(archive.read('manifest.json'))['syntheticDemo'] is True
        assert json.loads(archive.read('interno/secciones_propuesta.json'))['submissionAllowed'] is False


def test_exports_format_cop_ranges_without_raw_python_dicts():
    import xml.etree.ElementTree as ET
    from io import BytesIO
    from zipfile import ZipFile
    from openpyxl import load_workbook
    from pypdf import PdfReader
    from processing.documents import render_partial_draft_docx, render_partial_draft_pdf, render_proposal_packet_xlsx

    draft = partial_draft(
        {"processId": "CO1.REQ.9001", "title": "Renovación red Wi-Fi", "budgetCop": "350000000", "raw": {}},
        {"sha256": "snapshot", "inventory": [], "synthetic": True},
        {"source": "SECOP fixture", "retrievedAt": "2026-11-30", "filters": {}},
    )
    draft["companyAssessment"] = {
        "status": "demo_only",
        "dimensions": {
            "finances": {"latestPeriod": "2026-11", "latestRecordCount": 2,
                         "liquidityCopRange": {"min": "15000000", "max": "180000000"},
                         "projectLimitCopRange": {"min": "120000000", "max": "350000000"}},
            "operationalCapacity": {"latestPeriod": "2026-11", "declaredPeopleAcrossRows": 20,
                                    "earliestStartDaysRange": {"min": "2", "max": "15"}},
            "experience": {"opportunityUnspsc": "43222600", "declaredRecordsWithExactUnspsc": 4, "declaredRecordsTotal": 10},
        },
    }
    draft["proposalSections"] = [
        {"id": "executive_summary", "title": "Resumen ejecutivo", "status": "borrador_para_revision_humana",
         "content": "Propuesta ejecutiva clara.\n- Punto técnico verificado.", "sources": [{"source": "SECOP", "recordId": "CO1.REQ.9001"}],
         "humanReviewRequired": True}
    ]
    pdf_text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(render_partial_draft_pdf(draft))).pages)
    assert "$350.000.000 COP" in pdf_text
    assert "$15.000.000 COP a $180.000.000 COP" in pdf_text
    assert "{'min'" not in pdf_text
    with ZipFile(BytesIO(render_partial_draft_docx(draft))) as doc:
        docx_text = " ".join(ET.fromstring(doc.read("word/document.xml")).itertext())
    assert "$15.000.000 COP a $180.000.000 COP" in docx_text
    assert "{'min'" not in docx_text
    book = load_workbook(BytesIO(render_proposal_packet_xlsx(draft)), data_only=True)
    assert book["Finanzas"]["B4"].value == "$15.000.000 COP a $180.000.000 COP"


def test_secop_ii_presentation_letter_and_checklist_in_exports():
    import xml.etree.ElementTree as ET
    from io import BytesIO
    from zipfile import ZipFile
    from pypdf import PdfReader
    from processing.documents import (build_secop_checklist_rows, build_secop_presentation_letter,
                                      render_partial_draft_docx, render_partial_draft_pdf)

    company = {"sha256": "s", "inventory": [], "synthetic": True,
               "companyData": {"perfil": [{"data": {"razon_social": "Empresa Demo SAS"}}]}}
    draft = partial_draft({"processId": "CO1.REQ.77", "title": "Soporte red", "entity": "Ministerio",
                           "budgetCop": "1000", "raw": {}}, company,
                          {"source": "fixture", "retrievedAt": "2026-11-30", "filters": {}})
    assert draft["companyProfile"]["razon_social"] == "Empresa Demo SAS"
    letter = build_secop_presentation_letter(draft)
    assert "FORMATO 1" in letter and "CO1.REQ.77" in letter and "Ministerio" in letter
    assert "Empresa Demo SAS (DATOS FICTICIOS DE DEMOSTRACIÓN)" in letter
    assert "[Completar por representante legal]" in letter
    assert "Ley 789 de 2002" in letter and "NO FIRMADO NI PRESENTADO" in letter
    blocks = [row["Bloque"] for row in build_secop_checklist_rows(draft)]
    assert blocks == ["Formato 1", "Bloque A1", "Bloque A2", "Bloque A3", "Bloque A4", "Bloque B", "Bloque C"]
    pdf_text = " ".join(p.extract_text() for p in PdfReader(BytesIO(render_partial_draft_pdf(draft))).pages)
    assert "FORMATO 1" in pdf_text and "Bloque A3" in pdf_text
    with ZipFile(BytesIO(render_partial_draft_docx(draft))) as doc:
        docx_text = " ".join(ET.fromstring(doc.read("word/document.xml")).itertext())
    assert "FORMATO 1" in docx_text and "Bloque C" in docx_text

