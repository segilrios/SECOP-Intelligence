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
    monkeypatch.setenv("INGEST_WORKER_TOKEN", "worker")
    monkeypatch.setenv("REJECTED_DIR", str(rejected))
    response = client.post("/v1/empresa/sincronizar", headers={"X-Worker-Token": "worker"})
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
    monkeypatch.setenv("INGEST_WORKER_TOKEN", "worker")
    monkeypatch.setenv("REJECTED_DIR", str(rejected))
    response = client.post("/v1/empresa/sincronizar", headers={"X-Worker-Token": "worker"})
    assert response.status_code == 503
    assert not list(rejected.iterdir())
    assert source.read_bytes() == fixture.read_bytes()


def test_radar_worker_requires_own_token_and_triggers_partial_drafts(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa_dummy.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setenv("INGEST_WORKER_TOKEN", "worker")
    monkeypatch.setenv("INGEST_DATABASE_URL", "not-used")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    monkeypatch.setenv("AFFINITY_THRESHOLD", "0")
    monkeypatch.setattr("processing.api.latest_processes", lambda limit: {
        "items": [{"processId": "a", "title": "Disyuntor", "raw": {}}],
        "source": "fixture", "retrievedAt": "2026-01-01", "filters": {"limit": limit}})
    seen = []
    def persist(url, candidates, snapshot):
        seen.extend(candidates)
        return {"inserted": 1, "duplicates": 0, "skippedProcessIds": []}
    monkeypatch.setattr("processing.alerts.persist_alert_candidates", persist)
    assert client.post("/v1/radar/sincronizar", headers={"X-Worker-Token": "internal"}).status_code == 401
    response = client.post("/v1/radar/sincronizar", headers={"X-Worker-Token": "worker"})
    assert response.status_code == 200
    assert response.json()["inserted"] == 1
    assert seen[0]["draft"]["status"] == "partial"


def test_worker_rejects_shared_read_token(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "same")
    monkeypatch.setenv("INGEST_WORKER_TOKEN", "same")
    response = client.post("/v1/radar/sincronizar", headers={"X-Worker-Token": "same"})
    assert response.status_code == 401


def test_ingest_worker_requires_worker_token_and_named_manifest(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setenv("INGEST_WORKER_TOKEN", "worker")
    monkeypatch.setenv("INGEST_DATABASE_URL", "unused")
    seen = []
    def fake_ingest(url, directory, name):
        seen.append(name)
        return {"duplicate": False, "changed": 1}
    monkeypatch.setattr("processing.secop_ingestion.ingest_manifest", fake_ingest)
    payload = {"manifestFile": "fixture.manifest.json"}
    assert client.post("/v1/secop/ingestar", headers={"X-Worker-Token": "internal"}, json=payload).status_code == 401
    response = client.post("/v1/secop/ingestar", headers={"X-Worker-Token": "worker"}, json=payload)
    assert response.status_code == 200
    assert seen == ["fixture.manifest.json"]


def test_automatic_pipeline_uses_the_same_verified_batch(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa_dummy.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setenv("INGEST_WORKER_TOKEN", "worker")
    monkeypatch.setenv("INGEST_DATABASE_URL", "not-used")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    monkeypatch.setenv("SECOP_SAMPLE_DIR", str(tmp_path))
    monkeypatch.setenv("AFFINITY_THRESHOLD", "0")
    raw = {"id_del_proceso": "fixture", "nombre_del_procedimiento": "Disyuntor"}
    fake_source = {"items": [{"processId": "fixture", "title": "Disyuntor", "raw": raw}],
                   "source": "https://www.datos.gov.co/resource/p6dx-8zbt.json",
                   "retrievedAt": "2026-01-01T00:00:00+00:00", "filters": {"limit": 1}}
    monkeypatch.setattr("processing.secop_samples.latest_processes", lambda limit: fake_source)
    from processing.secop_ingestion import read_manifest
    def fake_ingest(url, directory, name):
        _, rows, _ = read_manifest(directory, name)
        assert rows == [raw]
        return {"duplicate": False, "changed": len(rows)}
    monkeypatch.setattr("processing.secop_ingestion.ingest_manifest", fake_ingest)
    seen = []
    def fake_persist(url, candidates, snapshot):
        seen.extend(candidates)
        return {"inserted": len(candidates), "duplicates": 0, "skippedProcessIds": []}
    monkeypatch.setattr("processing.alerts.persist_alert_candidates", fake_persist)
    headers = {"X-Worker-Token": "worker"}
    sample = client.post("/v1/secop/muestra", headers=headers)
    assert sample.status_code == 200
    imported = client.post("/v1/secop/ingestar", headers=headers,
                           json={"manifestFile": sample.json()["manifestFile"]})
    assert imported.status_code == 200
    radar = client.post("/v1/radar/sincronizar", headers=headers,
                       json={"manifestFile": imported.json()["manifestFile"]})
    assert radar.status_code == 200
    assert radar.json()["inserted"] == 1
    assert seen[0]["draft"]["evidence"]["raw"] == raw


def test_alerts_use_separate_read_connection(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setenv("READ_DATABASE_URL", "read-only-fixture")
    seen = []
    def fake_list(url, limit):
        seen.append((url, limit))
        return [{"processId": "A", "status": "unread"}]
    monkeypatch.setattr("processing.alert_reader.list_alerts", fake_list)
    response = client.get("/v1/alertas", headers={"X-Internal-Token": "internal"})
    assert response.status_code == 200
    assert seen == [("read-only-fixture", 50)]
    assert response.json()["items"][0]["processId"] == "A"


def test_chat_validation_and_errors_are_in_spanish(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    response = client.post("/v1/chat", headers={"X-Internal-Token": "test-token"},
                           json={"sessionId": str(uuid4()), "chatInput": "   "})
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "La solicitud contiene datos inválidos o incompletos."
    assert response.json()["error"]["retryable"] is False
    assert client.get("/v1/empresa").json()["error"]["message"] == "Acceso interno no autorizado"
