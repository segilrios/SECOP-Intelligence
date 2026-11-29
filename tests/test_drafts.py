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
