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
