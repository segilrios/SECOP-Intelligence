from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from processing.api import app


client = TestClient(app)


def test_company_requires_token_and_marks_fixture(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(Path(__file__).parent / "fixtures"))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    # The service deliberately recognizes only the two documented source names.
    assert client.get("/v1/empresa").status_code == 401
    monkeypatch.setenv("COMPANY_FILE", "empresa.csv")
    response = client.get("/v1/empresa", headers={"X-Internal-Token": "test-token"})
    assert response.status_code == 422


def test_chat_requires_valid_session_and_clearly_reports_placeholder(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    headers = {"X-Internal-Token": "test-token"}
    assert client.post("/v1/chat", headers=headers, json={"sessionId": "bad", "chatInput": "hola"}).status_code == 422
    response = client.post("/v1/chat", headers=headers, json={"sessionId": str(uuid4()), "chatInput": "hola"})
    assert response.status_code == 200
    assert "aún no está conectado" in response.json()["output"]
    assert response.json()["evidence"] == []


def test_company_demo_end_to_end(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa_dummy.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    response = client.get("/v1/empresa", headers={"X-Internal-Token": "test-token"})
    assert response.status_code == 200
    assert response.json()["synthetic"] is True
    assert response.json()["cashBalanceCop"] == "900000"


def test_cash_api_keeps_actual_and_projected_separate(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa_dummy.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    response = client.get("/v1/caja", headers={"X-Internal-Token": "test-token"})
    assert response.status_code == 200
    assert response.json()["actual"]["entries"][-1]["balanceCop"] == "900000"
    assert response.json()["projected"]["entries"][-1]["balanceCop"] == "1400000"


def test_scenarios_api_requires_explicit_competitiveness(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    payload = {"direct": "100", "indirect": "0", "contingencyRate": "0", "budget": "200",
               "minMargin": "0.1", "cash": "200", "risk": "0.1"}
    response = client.post("/v1/escenarios", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.status_code == 200
    assert response.json()["ranked"] is False
    payload["priceCompetitiveness"] = True
    response = client.post("/v1/escenarios", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.json()["ranked"] is True


def test_document_api_rejects_bad_data_and_extracts_pages(monkeypatch):
    import base64
    from io import BytesIO
    from reportlab.pdfgen import canvas

    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    headers = {"X-Internal-Token": "test-token"}
    assert client.post("/v1/documentos/extraer", headers=headers, json={"contentBase64": "%%%"}).status_code == 422
    source = BytesIO()
    pdf = canvas.Canvas(source)
    pdf.drawString(50, 750, "Requisito de prueba")
    pdf.save()
    encoded = base64.b64encode(source.getvalue()).decode("ascii")
    response = client.post("/v1/documentos/extraer", headers=headers, json={"contentBase64": encoded})
    assert response.status_code == 200
    assert "Requisito de prueba" in response.json()["pages"][0]["text"]


def test_model_context_accepts_only_known_synthetic_fixture(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    target = tmp_path / "empresa_dummy.csv"
    target.write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    headers = {"X-Internal-Token": "test-token"}
    assert client.get("/v1/empresa-demo", headers=headers).status_code == 200
    target.write_bytes(fixture.read_bytes().replace(b"SKU001", b"SKU100"))
    assert client.get("/v1/empresa-demo", headers=headers).status_code == 403


def test_affinity_api_reports_fixture_and_traceable_ranking(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa_dummy.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    monkeypatch.setattr("processing.api.latest_processes", lambda limit: {
        "items": [{"processId": "a", "title": "Disyuntor", "raw": {}}],
        "source": "fixture", "retrievedAt": "2026-01-01", "filters": {"limit": limit}})
    response = client.get("/v1/afinidad", headers={"X-Internal-Token": "test-token"})
    assert response.status_code == 200
    assert response.json()["synthetic"] is True
    assert response.json()["items"][0]["score"] > 0
    assert response.json()["source"] == "fixture"


def test_invalid_company_sync_quarantines_without_connecting(monkeypatch, tmp_path):
    import os
    company_dir = tmp_path / "company"
    rejected = tmp_path / "rejected"
    company_dir.mkdir()
    rejected.mkdir()
    source = company_dir / "empresa.csv"
    source.write_text("tipo,id\ninventario,1\n", encoding="utf-8")
    os.utime(source, (1000000000, 1000000000))
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(company_dir))
    monkeypatch.setenv("COMPANY_FILE", "empresa.csv")
    monkeypatch.setenv("INGEST_DATABASE_URL", "postgresql://invalid")
    monkeypatch.setenv("REJECTED_DIR", str(rejected))
    response = client.post("/v1/empresa/sincronizar", headers={"X-Internal-Token": "test-token"})
    assert response.status_code == 422
    assert source.read_text(encoding="utf-8") == "tipo,id\ninventario,1\n"
    assert len(list(rejected.glob("*.csv"))) == 1



def test_real_file_with_supported_columns_needs_no_approval_switch(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa.csv")
    response = client.get("/v1/empresa", headers={"X-Internal-Token": "test-token"})
    assert response.status_code == 200
    assert response.json()["synthetic"] is False

def test_draft_uses_backend_source_and_rejects_unknown_ids(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa_dummy.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    monkeypatch.setattr("processing.api.latest_processes", lambda limit: {
        "items": [{"processId": "a", "title": "Fuente", "raw": {"id_del_proceso": "a"}}],
        "source": "fixture", "retrievedAt": "2026-01-01", "filters": {"limit": limit}})
    headers = {"X-Internal-Token": "test-token"}
    response = client.post("/v1/borrador", headers=headers, json={"processId": "a"})
    assert response.status_code == 200
    assert response.json()["evidence"]["raw"]["id_del_proceso"] == "a"
    assert response.json()["status"] == "partial"
    assert client.post("/v1/borrador", headers=headers, json={"processId": "missing"}).status_code == 404


def test_real_csv_uses_explicit_local_mapping(monkeypatch, tmp_path):
    import json
    mapping = json.loads((Path(__file__).parents[1] / "config" / "company_mapping.example.json").read_text())
    mapping["delimiter"] = ";"
    mapping["row_type_column"] = "clase"
    mapping_path = tmp_path / "mapping.json"
    mapping_path.write_text(json.dumps(mapping), encoding="utf-8")
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa.csv").write_text(fixture.read_text(encoding="utf-8").replace("tipo,", "clase,").replace(",", ";"), encoding="utf-8")
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa.csv")
    monkeypatch.setenv("COMPANY_MAPPING_FILE", str(mapping_path))
    response = client.get("/v1/empresa", headers={"X-Internal-Token": "test-token"})
    assert response.status_code == 200
    assert response.json()["mapping"] == "configurado"
    assert response.json()["cashBalanceCop"] == "900000"
    assert len(response.json()["mappingHash"]) == 64


def test_invalid_mapping_does_not_quarantine_company(monkeypatch, tmp_path):
    import os
    company_dir = tmp_path / "company"
    rejected = tmp_path / "rejected"
    company_dir.mkdir()
    rejected.mkdir()
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    source = company_dir / "empresa.csv"
    source.write_bytes(fixture.read_bytes())
    os.utime(source, (1000000000, 1000000000))
    mapping = tmp_path / "mapping.json"
    mapping.write_text('{"delimiter": "invalid"}', encoding="utf-8")
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(company_dir))
    monkeypatch.setenv("COMPANY_FILE", "empresa.csv")
    monkeypatch.setenv("COMPANY_MAPPING_FILE", str(mapping))
    monkeypatch.setenv("INGEST_DATABASE_URL", "postgresql://invalid")
    monkeypatch.setenv("REJECTED_DIR", str(rejected))
    response = client.post("/v1/empresa/sincronizar", headers={"X-Internal-Token": "test-token"})
    assert response.status_code == 503
    assert not list(rejected.iterdir())
    assert source.read_bytes() == fixture.read_bytes()
