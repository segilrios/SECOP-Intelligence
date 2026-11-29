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
