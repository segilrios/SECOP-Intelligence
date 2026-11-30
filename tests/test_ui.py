from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_chat_search_requires_authorization_before_generation(monkeypatch):
    calls = []

    class Response:
        def __init__(self, payload):
            self.payload = payload
        def raise_for_status(self):
            pass
        def json(self):
            return self.payload

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("json")))
        if url.endswith("/oportunidades-orquestadas"):
            return Response({"items": [{"processId": "CO1.REQ.123", "title": "Vigilancia hospitalaria", "entity": "Hospital"},
                                       {"processId": "CO1.REQ.456", "title": "Medicamentos"}]})
        return Response({"draftId": "demo", "processId": "CO1.REQ.123", "status": "blocked",
                         "syntheticCompany": True, "syntheticDemo": True, "proposalSections": [], "evidence": {}})

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(field for field in app.text_input if field.label == "¿Qué oportunidad buscas?").set_value("vigilancia")
    next(button for button in app.button if button.label == "Buscar oportunidades").click().run()
    assert len(calls) == 1 and calls[0][1].endswith("/oportunidades-orquestadas")
    assert len(app.session_state["chat_opportunities"]) == 1
    next(field for field in app.checkbox if field.label == "Generar como demostración con datos ficticios").check().run()
    assert len(calls) == 1
    next(button for button in app.button if button.label == "Autorizo generar la propuesta").click().run()
    assert calls[-1][2] == {"processId": "CO1.REQ.123", "includeProposalSections": True, "syntheticDemo": True}
    assert app.session_state["offer_process_id"] == "CO1.REQ.123"
    assert not app.exception


def test_guided_offer_flow_uses_n8n_and_marks_synthetic(monkeypatch):
    calls = []
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"draftId": "draft-1", "processId": "CO1.REQ.123", "syntheticCompany": True,
                    "syntheticDemo": True, "officialCheck": {"status": "no_publicado"},
                    "proposalSections": [], "evidence": {}}
    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("json")))
        return Response()
    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(field for field in app.text_input if field.label == "ID del proceso SECOP").set_value("CO1.REQ.123")
    next(field for field in app.checkbox if field.label == "Usar datos ficticios para una demostración").check()
    next(button for button in app.button if button.label == "Consultar y preparar propuesta").click().run()
    assert calls == [("POST", "http://n8n:5678/webhook/v1/borrador-orquestado",
                      {"processId": "CO1.REQ.123", "includeProposalSections": True, "syntheticDemo": True})]
    assert any("ficticios" in warning.value for warning in app.warning)
    assert not app.exception


def test_company_ui_through_n8n_client(monkeypatch):
    calls = []
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"synthetic": True, "sha256": "fixture", "inventory": [{"sku": "A"}],
                    "cashBalanceCop": "20", "cashEvents": [], "limitations": []}
    def fake_request(method, url, **kwargs):
        calls.append((method, url))
        return Response()
    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(button for button in app.button if button.label == "Consultar empresa").click().run()
    assert calls == [("GET", "http://n8n:5678/webhook/v1/empresa")]
    assert any("ficticios" in warning.value for warning in app.warning)
    assert not app.exception


def test_radar_to_partial_draft_flow_uses_backend(monkeypatch):
    from processing.drafts import partial_draft

    calls = []
    raw = {"id_del_proceso": "demo-1", "precio_base": "100"}
    opportunity = {"processId": "demo-1", "title": "Proceso sintético", "raw": raw}
    source = {"items": [opportunity], "source": "fixture", "retrievedAt": "2026-01-01",
              "filters": {"limit": 1}, "warning": "Verificar vigencia"}
    draft = partial_draft(opportunity, {"sha256": "hash", "inventory": [], "synthetic": True}, source)
    class Response:
        def __init__(self, payload):
            self.payload = payload
        def raise_for_status(self):
            pass
        def json(self):
            return self.payload
    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("json")))
        return Response(draft if url.endswith("/borrador-orquestado") else source)
    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(button for button in app.button if button.label == "Consultar SECOP").click().run()
    next(button for button in app.button if button.label == "Preparar borrador parcial").click().run()
    assert calls[-1][0:2] == ("POST", "http://n8n:5678/webhook/v1/borrador-orquestado")
    assert calls[-1][2] == {"processId": "demo-1"}
    assert app.session_state["draft"]["status"] == "partial"
    assert not app.exception


def test_dashboard_can_prepare_a_process_by_manual_id(monkeypatch):
    calls = []

    class Response:
        def __init__(self, payload):
            self.payload = payload
        def raise_for_status(self):
            pass
        def json(self):
            return self.payload

    package = {"processId": "CO1.REQ.4431013", "status": "blocked", "vigency": "no_publicado",
               "submissionAllowed": False, "missingFields": ["Proceso Borrador"]}
    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("json")))
        return Response(package)

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(field for field in app.text_input if field.label == "O consultar un proceso por ID").set_value("CO1.REQ.4431013")
    next(button for button in app.button if button.label == "Verificar y preparar expediente interno").click().run()
    assert calls[-1] == ("POST", "http://n8n:5678/webhook/v1/borrador-orquestado", {"processId": "CO1.REQ.4431013"})
    assert app.session_state["draft"]["vigency"] == "no_publicado"
    assert not app.exception


def test_ui_displays_spanish_service_error(monkeypatch):
    import requests
    class Response:
        def raise_for_status(self):
            raise requests.HTTPError(response=self)
        def json(self):
            return {"error": {"message": "El CSV no está disponible"}}
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: Response())
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(button for button in app.button if button.label == "Consultar empresa").click().run()
    assert any(error.value == "El CSV no está disponible" for error in app.error)
    assert not app.exception


def test_registration_requires_explicit_checkbox(monkeypatch):
    from processing.drafts import partial_draft

    calls = []
    raw = {"id_del_proceso": "demo-1", "precio_base": "100"}
    opportunity = {"processId": "demo-1", "title": "Proceso sintético", "raw": raw}
    source = {"source": "fixture", "retrievedAt": "2026-01-01", "filters": {}}
    draft = partial_draft(opportunity, {"sha256": "hash", "inventory": [], "synthetic": True}, source)
    registration = {"draft": draft, "actionId": "action", "proposalId": "proposal", "version": 1,
                    "contentHash": "a" * 64, "idempotencyKey": "key", "expiresAt": "2026-01-01"}

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            pass

        def json(self):
            return self.payload

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("json")))
        if url.endswith("/aprobacion-login"):
            return Response({"token": "token-ficticio"})
        if url.endswith("/aprobacion-preparar"):
            return Response(registration)
        return Response({"receiptId": "recibo-ficticio"})

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    app.session_state["radar_items"] = [opportunity]
    app.session_state["draft"] = draft
    app.run()
    next(item for item in app.text_input if item.label == "Contraseña del aprobador local").set_value("ficticia")
    next(button for button in app.button if button.label == "Iniciar sesión").click().run()
    next(button for button in app.button if button.label == "Preparar registro para revisión").click().run()
    assert next(button for button in app.button if button.label == "Confirmar registro").disabled
    assert not any(url.endswith("/aprobacion-confirmar") for _, url, _ in calls)
    next(item for item in app.checkbox if "He revisado" in item.label).check().run()
    next(button for button in app.button if button.label == "Confirmar registro").click().run()
    confirmations = [payload for _, url, payload in calls if url.endswith("/aprobacion-confirmar")]
    assert len(confirmations) == 1 and confirmations[0]["confirmed"] is True
    assert not app.exception


def test_chat_evidence_survives_a_dashboard_rerun(monkeypatch):
    import json

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"output": "Respuesta respaldada", "warnings": ["Datos sintéticos"],
                    "evidence": [{"source": "fuente sintética"}]}

    monkeypatch.setattr("requests.request", lambda *args, **kwargs: Response())
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    app.chat_input[0].set_value("Consulta la fuente").run()
    app.run()
    assert app.session_state["messages"][-1]["evidence"][0]["source"] == "fuente sintética"
    assert any("Datos sintéticos" in warning.value for warning in app.warning)
    assert any(json.loads(item.value)[0]["source"] == "fuente sintética" for item in app.json)
    assert not app.exception


def test_registration_history_requires_login_and_clears_on_logout(monkeypatch):
    calls = []

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            pass

        def json(self):
            return self.payload

    def fake_request(method, url, **kwargs):
        calls.append(url)
        if url.endswith("/aprobacion-login"):
            return Response({"token": "token-ficticio"})
        if url.endswith("/aprobacion-registros"):
            return Response({"items": []})
        return Response({"signedOut": True})

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    assert not any(button.label == "Consultar registros" for button in app.button)
    next(item for item in app.text_input if item.label == "Contraseña del aprobador local").set_value("ficticia")
    next(button for button in app.button if button.label == "Iniciar sesión").click().run()
    next(button for button in app.button if button.label == "Consultar registros").click().run()
    assert any(item.value == "Todavía no hay borradores registrados." for item in app.info)
    next(button for button in app.button if button.label == "Cerrar sesión").click().run()
    assert "review_auth" not in app.session_state
    assert "saved_registrations" not in app.session_state
    assert any(url.endswith("/aprobacion-salir") for url in calls)
    assert not app.exception


def test_synthetic_demo_is_explicit_in_dashboard_request(monkeypatch):
    calls = []
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"processId": "CO1.REQ.demo", "syntheticDemo": True, "syntheticCompany": True,
                    "submissionAllowed": False, "proposalSections": [], "vigency": "no_publicado"}
    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("json")))
        return Response()
    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(field for field in app.text_input if field.key == "manual_process_id").set_value("CO1.REQ.demo")
    next(button for button in app.button if button.key == "prepare_synthetic_demo").click().run()
    assert calls[-1][2] == {"processId": "CO1.REQ.demo", "includeProposalSections": True, "syntheticDemo": True}
    assert not app.exception
    assert any("DEMOSTRACIÓN" in error.value for error in app.error)


def test_home_refresh_and_filter_use_n8n_results(monkeypatch):
    calls = []
    class Response:
        def __init__(self, payload):
            self.payload = payload
        def raise_for_status(self):
            pass
        def json(self):
            return self.payload
    def request(method, url, **kwargs):
        calls.append(url)
        if url.endswith("/oportunidades-orquestadas"):
            return Response({"source": "SECOP fixture", "retrievedAt": "2026-01-01", "items": [
                {"processId": "P1", "title": "Vigilancia", "entity": "Hospital"},
                {"processId": "P2", "title": "Suministros", "entity": "Escuela"}]})
        return Response({"items": [{"processId": "P1", "status": "unread"}]})
    monkeypatch.setattr("requests.request", request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(button for button in app.button if button.key == "home_refresh").click().run()
    assert calls == ["http://n8n:5678/webhook/v1/oportunidades-orquestadas", "http://n8n:5678/webhook/v1/alertas"]
    next(field for field in app.text_input if field.key == "home_filter").set_value("hospital").run()
    assert len(app.dataframe[0].value) == 1
    assert app.dataframe[0].value.iloc[0]["ID"] == "P1"
    assert not app.exception
