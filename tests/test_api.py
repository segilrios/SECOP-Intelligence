from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from processing.api import app


client = TestClient(app)


def test_affinity_analysis_uses_supplied_records_and_requires_token(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    payload = {"records": [{"id_del_proceso": "fixture-1", "nombre_del_procedimiento": "Cable"}],
               "inventory": [{"description": "Cable eléctrico"}]}
    assert client.post("/v1/analisis/afinidad", json=payload).status_code == 401
    response = client.post("/v1/analisis/afinidad", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.status_code == 200
    assert response.json()["items"][0]["processId"] == "fixture-1"
    assert response.json()["items"][0]["score"] > 0


def test_candidates_preserve_source_and_company_evidence(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    payload = {
        "ranking": {"items": [{"processId": "fixture-1", "score": 0.9,
                               "vigency": "vigente",
                               "raw": {"id_del_proceso": "fixture-1"}}], "method": "fixture"},
        "company": {"sha256": "fixture-hash", "inventory": [], "synthetic": True},
        "source": {"source": "fixture", "retrievedAt": "2026-01-01", "filters": {}},
        "threshold": 0.7,
    }
    response = client.post("/v1/analisis/candidatos", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.status_code == 200
    draft = response.json()["alerts"][0]["draft"]
    assert draft["processId"] == "fixture-1"
    assert draft["evidence"]["source"] == "fixture"
    assert draft["syntheticCompany"] is True


def test_prepared_draft_keeps_selected_source_record(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    payload = {"record": {"id_del_proceso": "fixture-1"},
               "company": {"sha256": "fixture-hash", "inventory": [], "synthetic": True},
               "retrievedAt": "2026-01-01T00:00:00Z"}
    response = client.post("/v1/analisis/borrador", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.status_code == 200
    assert response.json()["processId"] == "fixture-1"
    assert response.json()["evidence"]["raw"]["id_del_proceso"] == "fixture-1"
    assert response.json()["prediction"]["probability"] is None


def test_preparation_packet_blocks_draft_process_and_uses_company_and_comparable_evidence(monkeypatch):
    import processing.proposal_packet

    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("READ_DATABASE_URL", "")
    monkeypatch.setattr(processing.proposal_packet, "query_comparables", lambda opportunity: {
        "status": "ok", "filters": {"unspsc": "V1.92121504", "contractType": "Decreto 092 de 2017"},
        "period": {"startInclusive": "2023-11-30", "endExclusive": "2026-11-30"},
        "processes": {"uniqueProcessesWithLabel": 2916, "descriptiveAdjudicationShare": 0.1756,
                      "source": "https://www.datos.gov.co/resource/p6dx-8zbt.json"},
        "contracts": {"aggregateRows": [{"contractType": "Decreto 092 de 2017", "count": 89,
                                          "medianCop": "5882040"}],
                      "source": "https://www.datos.gov.co/resource/jbjy-vk9h.json"},
        "prediction": {"probability": None, "reason": "Sin ofertas individuales ni validación temporal."},
    })
    payload = {
        "record": {"id_del_proceso": "CO1.REQ.4431013", "nombre_del_procedimiento": "Vigilancia",
                   "entidad": "Hospital de prueba", "estado_del_procedimiento": "Borrador",
                   "precio_base": "76488939", "codigo_principal_de_categoria": "V1.92121504",
                   "tipo_de_contrato": "Decreto 092 de 2017", "urlproceso": {"url": "https://community.secop.gov.co/STS/Users/Login/Index"}},
        "company": {"sha256": "synthetic-hash", "mappingHash": "mapping-hash", "synthetic": True,
                    "inventory": [], "cashBalanceCop": None,
                    "companyData": {"finanzas": [{"data": {"periodo_mes": "2026-11", "estado_corte": "Vigente",
                                                              "liquidez_disponible_cop": "10000000",
                                                              "cuantia_maxima_proyecto_cop": "100000000"}}],
                                    "ejecucion": [{"data": {"periodo_mes": "2026-11", "estado_disponibilidad": "Disponible",
                                                              "cantidad_personas": 10, "rol_competencia": "Vigilancia"}}],
                                    "experiencia": []}},
        "retrievedAt": "2026-11-30T10:00:00+00:00",
    }
    response = client.post("/v1/analisis/borrador", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.status_code == 200
    packet = response.json()
    assert packet["packageType"] == "expediente_interno_de_preparacion"
    assert packet["status"] == "blocked"
    assert packet["vigency"] == "no_publicado"
    assert packet["submissionAllowed"] is False
    assert packet["companyAssessment"]["status"] == "demo_only"
    assert packet["companyAssessment"]["dimensions"]["operationalCapacity"]["declaredPeopleAcrossRows"] == 10
    assert packet["historicalComparables"]["contracts"]["aggregateRows"][0]["count"] == 89
    assert packet["prediction"]["probability"] is None
    assert packet["documentRequirements"]["status"] == "missing"
    assert any("Borrador" in item for item in packet["missingFields"])


def test_document_requirements_are_page_grounded(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    payload = {"pages": [{"page": 2, "text": "El proveedor deberá entregar garantía de doce meses."}]}
    assert client.post("/v1/documentos/requisitos", json=payload).status_code == 401
    response = client.post("/v1/documentos/requisitos", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.status_code == 200
    assert response.json()["candidates"][0]["page"] == 2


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


def test_assistant_company_requires_explicit_synthetic_snapshot(monkeypatch, tmp_path):
    from hashlib import sha256

    content = (Path(__file__).parent / "fixtures" / "empresa_fixture.csv").read_bytes()
    (tmp_path / "empresa_dummy.csv").write_bytes(content)
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    headers = {"X-Internal-Token": "test-token"}
    assert client.get("/v1/empresa-asistente", headers=headers).status_code == 403
    monkeypatch.setenv("ASSISTANT_SYNTHETIC_COMPANY_SHA256", sha256(content).hexdigest())
    response = client.get("/v1/empresa-asistente", headers=headers)
    assert response.status_code == 200
    assert response.json()["synthetic"] is True
    assert len(response.json()["sampleInventory"]) <= 5
    assert "companyData" not in response.json()


def test_assistant_tool_records_evidence_for_request_and_session(monkeypatch, tmp_path):
    from hashlib import sha256
    import processing.agent_evidence

    content = (Path(__file__).parent / "fixtures" / "empresa_fixture.csv").read_bytes()
    (tmp_path / "empresa_dummy.csv").write_bytes(content)
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    monkeypatch.setenv("INGEST_DATABASE_URL", "test-database")
    monkeypatch.setenv("ASSISTANT_SYNTHETIC_COMPANY_SHA256", sha256(content).hexdigest())
    saved = []
    monkeypatch.setattr(processing.agent_evidence, "store_evidence", lambda *args: saved.append(args))
    session_id, request_id = uuid4(), uuid4()
    params = {"sessionId": str(session_id), "requestId": str(request_id)}
    assert client.get("/v1/asistente/empresa", params=params).status_code == 401
    response = client.get("/v1/asistente/empresa", headers={"X-Internal-Token": "test-token"}, params=params)
    assert response.status_code == 200
    assert saved[0][1:4] == (session_id, request_id, "empresa")
    assert saved[0][-1] == response.json()


def test_approval_verification_requires_internal_token(monkeypatch):
    import processing.approval

    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("APPROVAL_DATABASE_URL", "test-database")
    monkeypatch.setenv("APPROVER_PASSWORD_HASH", "test-hash")
    monkeypatch.setattr(processing.approval, "check_registration_access",
                        lambda *args: {"authenticated": True, "processStored": False})
    payload = {"sessionId": str(uuid4()), "sessionToken": "x" * 43,
               "prepareId": str(uuid4()), "processId": "CO1.REQ.123"}
    assert client.post("/v1/aprobacion/verificar", json=payload).status_code == 401
    response = client.post("/v1/aprobacion/verificar", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.json() == {"authenticated": True, "processStored": False}


def test_assistant_tools_record_grounded_result_and_never_confirm(monkeypatch):
    import processing.agent_evidence
    import processing.api

    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("INGEST_DATABASE_URL", "test-database")
    saved = []
    monkeypatch.setattr(processing.agent_evidence, "store_evidence", lambda *args: saved.append(args))
    monkeypatch.setattr(processing.api, "latest_processes", lambda limit: {
        "items": [{"processId": "CO1.REQ.1", "raw": {"private": "omit"}}],
        "source": "SECOP", "retrievedAt": "2026-01-01T00:00:00Z"})
    params = {"sessionId": str(uuid4()), "requestId": str(uuid4())}
    headers = {"X-Internal-Token": "test-token"}
    for path in ("oportunidades", "preparar-registro"):
        assert client.get("/v1/asistente/" + path, params=params).status_code == 401
    opportunities = client.get("/v1/asistente/oportunidades", headers=headers, params=params)
    guidance = client.get("/v1/asistente/preparar-registro", headers=headers, params=params)
    assert opportunities.status_code == 200 and "raw" not in opportunities.json()["items"][0]
    assert guidance.status_code == 200 and guidance.json()["businessWritePerformed"] is False
    assert guidance.json()["pendingAction"] is None
    guided = client.get("/v1/asistente/preparar-registro", headers=headers,
                        params={**params, "processId": "CO1.REQ.123"})
    assert guided.json()["pendingAction"] == {"type": "prepare_registration", "processId": "CO1.REQ.123",
                                               "persisted": False, "requiresAuthentication": True,
                                               "requiresHumanConfirmation": True}
    assert client.get("/v1/asistente/preparar-registro", headers=headers,
                      params={**params, "processId": "../not-an-id"}).status_code == 422
    assert [row[3] for row in saved] == ["oportunidades", "guia_registro", "guia_registro"]


def test_approval_does_not_coerce_confirmation_from_string(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    payload = {"sessionId": str(uuid4()), "sessionToken": "x" * 43, "actionId": str(uuid4()),
               "proposalId": str(uuid4()), "version": 1, "contentHash": "a" * 64,
               "confirmed": "true", "idempotencyKey": str(uuid4())}
    response = client.post("/v1/aprobacion/confirmar", headers={"X-Internal-Token": "test-token"}, json=payload)
    assert response.status_code == 422


def test_registration_history_and_logout_require_session(monkeypatch):
    import processing.approval

    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    monkeypatch.setenv("APPROVAL_DATABASE_URL", "test-database")
    monkeypatch.setenv("APPROVER_PASSWORD_HASH", "test-hash")
    received = []
    monkeypatch.setattr(processing.approval, "list_registrations",
                        lambda *args: received.append(args) or [{"receiptId": "fixture"}])
    monkeypatch.setattr(processing.approval, "logout",
                        lambda *args: received.append(args) or {"signedOut": True})
    session = uuid4()
    payload = {"sessionId": str(session), "sessionToken": "x" * 43}
    assert client.post("/v1/aprobacion/registros", json=payload).status_code == 401
    headers = {"X-Internal-Token": "test-token"}
    assert client.post("/v1/aprobacion/registros", headers=headers, json=payload).json()["items"][0]["receiptId"] == "fixture"
    assert received[0][2] == session
    assert client.post("/v1/aprobacion/salir", headers=headers, json=payload).json()["signedOut"] is True
    assert received[1][1] == session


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
        "items": [{"processId": "a", "title": "Disyuntor", "vigency": "vigente", "raw": {}}],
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
    raw = {"id_del_proceso": "fixture", "nombre_del_procedimiento": "Disyuntor",
           "estado_del_procedimiento": "Publicado", "fecha_de_publicacion_del": "2026-01-01T00:00:00",
           "fecha_de_recepcion_de": "2030-01-01T00:00:00"}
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


def test_radar_worker_uses_company_data_for_unspsc_alerts(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setenv("INGEST_WORKER_TOKEN", "worker")
    monkeypatch.setenv("INGEST_DATABASE_URL", "not-used")
    monkeypatch.setenv("AFFINITY_THRESHOLD", "35")
    monkeypatch.setattr("processing.api.company", lambda token=None: {
        "sha256": "a" * 64,
        "mappingHash": "b" * 64,
        "inventory": [],
        "cashEvents": [],
        "companyData": {"perfil": [{"data": {"codigos_unspsc": "43211500"}}]},
        "synthetic": True,
    })
    monkeypatch.setattr("processing.api.search_processes", lambda limit=50, unspsc_codes=None: {
        "items": [{
            "processId": "CO1.REQ.8899",
            "title": "Adquisición tecnológica",
            "vigency": "vigente",
            "raw": {"codigo_principal_de_categoria": "V1.43211500"},
        }],
        "source": "fixture",
        "retrievedAt": "2026-12-01T00:00:00+00:00",
        "filters": {"limit": limit},
    })
    seen = []
    def fake_persist(url, candidates, snapshot):
        seen.extend(candidates)
        return {"inserted": len(candidates), "duplicates": 0, "skippedProcessIds": []}
    monkeypatch.setattr("processing.alerts.persist_alert_candidates", fake_persist)
    response = client.post("/v1/radar/sincronizar", headers={"X-Worker-Token": "worker"})
    assert response.status_code == 200
    assert response.json()["candidates"] == 1
    assert response.json()["inserted"] == 1
    assert seen[0]["processId"] == "CO1.REQ.8899"


def test_chat_validation_and_errors_are_in_spanish(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "test-token")
    response = client.post("/v1/chat", headers={"X-Internal-Token": "test-token"},
                           json={"sessionId": str(uuid4()), "chatInput": "   "})
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "La solicitud contiene datos inválidos o incompletos."
    assert response.json()["error"]["retryable"] is False
    assert client.get("/v1/empresa").json()["error"]["message"] == "Acceso interno no autorizado"


def test_assistant_confirmation_requires_explicit_approval_and_does_not_expose_token(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    calls, evidence = [], []
    def fake_confirm(payload, token):
        calls.append(payload)
        return {"ok": True, "receiptId": str(uuid4()), "proposalId": str(payload.proposalId),
                "version": payload.version, "persistedAt": "2026-11-30T00:00:00Z"}
    monkeypatch.setattr("processing.api.approval_confirm", fake_confirm)
    monkeypatch.setattr("processing.api._agent_evidence_database", lambda: "fixture")
    monkeypatch.setattr("processing.agent_evidence.store_evidence", lambda *args: evidence.append(args))
    uid = lambda: str(uuid4())
    payload = {"sessionId": uid(), "requestId": uid(), "sessionToken": "s" * 40,
               "actionId": uid(), "proposalId": uid(), "version": 1, "contentHash": "a" * 64,
               "confirmed": False, "idempotencyKey": uid()}
    headers = {"X-Internal-Token": "internal"}
    assert client.post("/v1/asistente/confirmar-registro", headers=headers, json=payload).status_code == 409
    assert not calls
    payload["confirmed"] = True
    assert client.post("/v1/asistente/confirmar-registro", json=payload).status_code == 401
    assert not calls
    result = client.post("/v1/asistente/confirmar-registro", headers=headers, json=payload)
    assert result.status_code == 200 and result.json()["receiptId"]
    assert len(calls) == 1 and len(evidence) == 1
    assert payload["sessionToken"] not in str(evidence)
    assert evidence[0][-1]["actionId"] == payload["actionId"]


def test_assistant_company_supports_query_and_returns_profile_summaries(monkeypatch, tmp_path):
    import hashlib
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    raw_bytes = fixture.read_bytes()
    (tmp_path / "empresa_dummy.csv").write_bytes(raw_bytes)
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    monkeypatch.setenv("ASSISTANT_SYNTHETIC_COMPANY_SHA256", hashlib.sha256(raw_bytes).hexdigest())
    res = client.get("/v1/empresa-asistente?q=cable", headers={"X-Internal-Token": "internal"})
    assert res.status_code == 200
    body = res.json()
    assert body["query"] == "cable"
    assert any("cable" in item["description"].lower() for item in body["matchingInventory"])
    assert "financeSummary" in body and "capacitySummary" in body and "experienceSummary" in body


def test_assistant_opportunities_supports_process_id_and_query(monkeypatch):
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setattr("processing.api._agent_evidence_database", lambda: "fixture")
    monkeypatch.setattr("processing.agent_evidence.store_evidence", lambda *args: None)
    monkeypatch.setattr("processing.api.process_by_id", lambda pid: {
        "processId": pid, "title": "Compra laptops", "entity": "Entidad X",
        "vigency": "vigente", "raw": {"departamento_entidad": "Caldas", "ciudad_entidad": "Manizales",
                                      "codigo_principal_de_categoria": "V1.43211500"}})
    monkeypatch.setattr("processing.api.search_processes", lambda **kwargs: {
        "items": [{"processId": "CO1.REQ.2", "title": "Redes", "vigency": "vigente",
                   "raw": {"departamento_entidad": "Risaralda"}}],
        "retrievedAt": "2026-11-30T00:00:00Z", "source": "fixture", "filters": kwargs, "warning": "w"})
    uid = str(uuid4())
    headers = {"X-Internal-Token": "internal"}
    by_id = client.get(f"/v1/asistente/oportunidades?sessionId={uid}&requestId={uid}&processId=CO1.REQ.123", headers=headers)
    assert by_id.status_code == 200
    assert by_id.json()["items"][0]["department"] == "Caldas"
    assert "raw" not in by_id.json()["items"][0]
    by_q = client.get(f"/v1/asistente/oportunidades?sessionId={uid}&requestId={uid}&q=redes&onlyVigente=1", headers=headers)
    assert by_q.status_code == 200
    assert by_q.json()["items"][0]["department"] == "Risaralda"


def test_compliance_matrix_endpoint_matches_company(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa_dummy.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    res = client.post(
        "/v1/documentos/matriz-cumplimiento",
        headers={"X-Internal-Token": "internal"},
        json={"candidates": [{"page": 1, "fragment": "El proveedor deberá suministrar cableado y Cámara de Comercio."}]},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["total"] == 1
    assert len(body["rows"]) == 1


def test_assistant_scenarios_tool_computes_deterministic_and_asks_missing_costs(monkeypatch, tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"
    (tmp_path / "empresa_dummy.csv").write_bytes(fixture.read_bytes())
    monkeypatch.setenv("INTERNAL_WEBHOOK_TOKEN", "internal")
    monkeypatch.setenv("COMPANY_DIR", str(tmp_path))
    monkeypatch.setenv("COMPANY_FILE", "empresa_dummy.csv")
    monkeypatch.setattr("processing.api._agent_evidence_database", lambda: "fixture")
    saved = []
    monkeypatch.setattr("processing.agent_evidence.store_evidence", lambda *args: saved.append(args[3]))
    uid = str(uuid4())
    headers = {"X-Internal-Token": "internal"}

    missing_costs = client.get(f"/v1/asistente/escenarios?sessionId={uid}&requestId={uid}&budget=350000000", headers=headers)
    assert missing_costs.status_code == 200
    assert missing_costs.json()["needsUserCosts"] is True
    assert missing_costs.json()["probability"] is None

    ok = client.get(
        f"/v1/asistente/escenarios?sessionId={uid}&requestId={uid}&budget=350000000&direct=240000000&indirect=25000000&minMargin=0.15&strategy=competitividad",
        headers=headers,
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["needsUserCosts"] is False
    assert data["strategy"] == "competitividad"
    assert data["probability"] is None
    assert len(data["scenarios"]) >= 1
    assert saved == ["escenarios", "escenarios"]
