from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_chat_pending_action_only_navigates_valid_process(monkeypatch):
    calls = []
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"output": "Revisa el proceso", "evidence": [], "pendingAction": {
                "type": "prepare_registration", "processId": "CO1.REQ.123", "persisted": False}}
    def request(method, url, **kwargs):
        calls.append((method, url))
        return Response()
    monkeypatch.setattr("requests.request", request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    app.chat_input[0].set_value("Quiero revisar CO1.REQ.123").run()
    next(button for button in app.button if button.label == "Revisar este proceso en Propuestas").click().run()
    assert app.session_state["offer_process_id"] == "CO1.REQ.123"
    assert len(calls) == 1 and calls[0][1].endswith("/chat-control")
    assert any("no se ha creado" in notice.value for notice in app.info)
    assert not app.exception


def test_chat_pending_action_rejects_invalid_process(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"output": "Revisa", "evidence": [], "pendingAction": {
                "type": "prepare_registration", "processId": "../../malicioso"}}
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: Response())
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    app.chat_input[0].set_value("Revisar proceso").run()
    assert not any(button.label == "Revisar este proceso en Propuestas" for button in app.button)
    assert not app.exception


def test_new_conversation_isolates_context_and_revokes_approval(monkeypatch):
    calls = []

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            pass

        def json(self):
            return self.payload

    def fake_request(method, url, **kwargs):
        payload = kwargs.get("json")
        calls.append((url, payload))
        if url.endswith("/aprobacion-salir"):
            return Response({"signedOut": True})
        return Response({"output": "Respuesta de prueba", "evidence": []})

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    first_session = app.session_state["session_id"]
    app.chat_input[0].set_value("Primer turno").run()
    app.chat_input[0].set_value("Segundo turno").run()
    chat_calls = [payload for url, payload in calls if url.endswith("/chat-control")]
    assert [payload["sessionId"] for payload in chat_calls] == [first_session, first_session]
    app.session_state["review_auth"] = "token-sintetico"
    app.session_state["draft"] = {"processId": "ANTERIOR"}
    app.session_state["registration"] = {"actionId": "anterior"}
    next(button for button in app.button if button.label == "Nueva conversación").click().run()
    new_session = app.session_state["session_id"]
    assert new_session != first_session
    assert app.session_state["messages"] == []
    assert "draft" not in app.session_state and "registration" not in app.session_state
    assert "review_auth" not in app.session_state
    assert any(url.endswith("/aprobacion-salir") and payload["sessionId"] == first_session
               for url, payload in calls)
    app.chat_input[0].set_value("Sesión nueva").run()
    assert [payload for url, payload in calls if url.endswith("/chat-control")][-1]["sessionId"] == new_session
    assert not app.exception


def test_new_conversation_clears_local_token_if_logout_fails(monkeypatch):
    import requests

    def fail(*args, **kwargs):
        raise requests.Timeout()

    monkeypatch.setattr("requests.request", fail)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    previous = app.session_state["session_id"]
    app.session_state["review_auth"] = "token-sintetico"
    next(button for button in app.button if button.label == "Nueva conversación").click().run()
    assert app.session_state["session_id"] != previous
    assert "review_auth" not in app.session_state
    assert any("token anterior vencerá" in item.value for item in app.warning)
    assert not app.exception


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
        if "/afinidad-orquestada" in url:
            return Response({"synthetic": True, "items": [{"processId": "CO1.REQ.123", "title": "Vigilancia hospitalaria", "entity": "Hospital", "score": 0.2, "sharedTerms": ["vigilancia"]},
                                       {"processId": "CO1.REQ.456", "title": "Medicamentos", "score": 0}]})
        return Response({"draftId": "demo", "processId": "CO1.REQ.123", "status": "blocked",
                         "syntheticCompany": True, "syntheticDemo": True, "proposalSections": [], "evidence": {}})

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(field for field in app.text_input if field.label == "¿Qué oportunidad buscas?").set_value("vigilancia")
    next(button for button in app.button if button.label == "Buscar oportunidades").click().run()
    assert len(calls) == 1 and "/afinidad-orquestada" in calls[0][1] and "q=vigilancia" in calls[0][1]
    assert len(app.session_state["chat_opportunities"]) == 1
    assert any("ficticios" in warning.value for warning in app.warning)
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
        if url.endswith("/chat-control"):
            return Response({"output": "Registrado", "registrationReceipt": {
                "receiptId": "recibo-ficticio", "proposalId": "proposal", "version": 1}})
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
    assert not any(url.endswith("/chat-control") and payload.get("approval") for _, url, payload in calls)
    next(item for item in app.checkbox if "He revisado" in item.label).check().run()
    next(button for button in app.button if button.label == "Confirmar registro").click().run()
    confirmations = [payload for _, url, payload in calls if url.endswith("/chat-control") and payload.get("approval")]
    assert len(confirmations) == 1 and confirmations[0]["approval"]["confirmed"] is True
    assert confirmations[0]["chatInput"] == "Confirmar registro revisado"
    assert "token-ficticio" not in confirmations[0]["chatInput"]
    assert app.session_state["registration_receipt"]["receiptId"] == "recibo-ficticio"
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
        if url.endswith("/afinidad-orquestada"):
            return Response({"source": "SECOP fixture", "retrievedAt": "2026-01-01", "items": [
                {"processId": "P1", "title": "Vigilancia", "entity": "Hospital", "score": 0.2, "sharedTerms": ["vigilancia"]},
                {"processId": "P2", "title": "Suministros", "entity": "Escuela", "score": 0}]})
        return Response({"items": [{"processId": "P1", "status": "unread"}]})
    monkeypatch.setattr("requests.request", request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(button for button in app.button if button.key == "home_refresh").click().run()
    assert calls == ["http://n8n:5678/webhook/v1/afinidad-orquestada", "http://n8n:5678/webhook/v1/alertas"]
    next(field for field in app.text_input if field.key == "home_filter").set_value("hospital").run()
    assert len(app.dataframe[0].value) == 1
    assert app.dataframe[0].value.iloc[0]["ID"] == "P1"
    assert not app.exception


def test_radar_personalized_search_sends_query_filters_and_hands_off_to_offer(monkeypatch):
    calls = []
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"source": "SECOP fixture", "retrievedAt": "2026-11-30", "synthetic": True,
                    "items": [{"processId": "CO1.REQ.999", "title": "Compra portatiles", "entity": "Alcaldia",
                               "department": "Caldas", "budgetCop": "50000000", "vigency": "vigente",
                               "score": 0.72, "affinityPoints": 72, "fitLabel": "Alta",
                               "matchReasons": ["Código UNSPSC exacto (43211500)"]}]}
    def fake_request(method, url, **kwargs):
        calls.append((method, url))
        return Response()
    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(field for field in app.text_input if field.key == "radar_q").set_value("portatiles")
    next(field for field in app.text_input if field.key == "radar_dept").set_value("Caldas")
    next(button for button in app.button if button.label == "Buscar recomendadas").click().run()
    assert any("/afinidad-orquestada?" in url and "q=portatiles" in url and "department=Caldas" in url and "onlyVigente=1" in url for _, url in calls)
    assert app.session_state["radar_personalized"]["items"][0]["processId"] == "CO1.REQ.999"
    assert not app.exception


def test_fresh_session_writes_query_param_without_fetching_history(monkeypatch):
    calls = []
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: calls.append(args) or None)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    assert calls == []
    assert app.query_params["session"] == [app.session_state["session_id"]]
    assert not app.exception


def test_reload_recovers_session_and_messages_from_n8n(monkeypatch):
    from uuid import uuid4
    saved_sid = str(uuid4())
    calls = []

    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"sessionId": saved_sid, "messages": [
                {"role": "user", "content": "Recuerda VERDE-508"},
                {"role": "assistant", "content": "Anotado: VERDE-508."}]}

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("params")))
        return Response()

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py"))
    app.query_params["session"] = saved_sid
    app.run()
    assert app.session_state["session_id"] == saved_sid
    assert len(app.session_state["messages"]) == 2
    assert calls == [("GET", "http://n8n:5678/webhook/v1/chat-historial", {"sessionId": saved_sid})]
    assert any("recuperada" in item.value for item in app.info)
    assert not app.exception


def test_new_conversation_rotates_query_param_and_isolates_reload(monkeypatch):
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: None)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    first = app.session_state["session_id"]
    assert app.query_params["session"] == [first]
    next(button for button in app.button if button.label == "Nueva conversación").click().run()
    second = app.session_state["session_id"]
    assert second != first
    assert app.query_params["session"] == [second]
    assert not app.exception


def test_invalid_query_param_session_is_replaced_with_fresh_uuid(monkeypatch):
    calls = []
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: calls.append(args) or None)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py"))
    app.query_params["session"] = "../../invalido"
    app.run()
    assert calls == []
    assert app.session_state["session_id"] != "../../invalido"
    assert app.query_params["session"] == [app.session_state["session_id"]]
    assert not app.exception


def test_dashboard_consolidates_into_four_tabs(monkeypatch):
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: None)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    assert [tab.label for tab in app.tabs] == ["Oportunidades", "Asistente", "Propuestas", "Empresa y Registros"]
    assert not app.exception


def test_chat_proposal_generation_immediately_renders_in_propuestas(monkeypatch):
    class Response:
        def __init__(self, payload):
            self.payload = payload
        def raise_for_status(self):
            pass
        def json(self):
            return self.payload

    def fake_request(method, url, **kwargs):
        if "/afinidad-orquestada" in url:
            return Response({"synthetic": True, "items": [
                {"processId": "CO1.REQ.11438852", "title": "Red Wi-Fi", "entity": "MinMinas", "score": 0.9, "sharedTerms": ["red"]}
            ]})
        return Response({
            "draftId": "d-1", "processId": "CO1.REQ.11438852", "title": "Red Wi-Fi", "entity": "MinMinas",
            "budgetCop": "350000000", "vigency": "vigente", "sourceStatus": "Publicado",
            "syntheticCompany": True, "syntheticDemo": True, "modelInvoked": True,
            "narrativeStatus": "needs_human_review", "missingFields": ["Pliegos oficiales"],
            "companyAssessment": {"status": "demo_only", "dimensions": {
                "finances": {"latestPeriod": "2026-11", "liquidityCopRange": {"min": "15000000", "max": "180000000"},
                             "projectLimitCopRange": {"min": "120000000", "max": "350000000"}},
                "operationalCapacity": {"latestPeriod": "2026-11", "declaredPeopleAcrossRows": 20, "earliestStartDaysRange": {"min": "2", "max": "15"}},
                "experience": {"opportunityUnspsc": "43222600", "profileDeclaresExactUnspsc": True, "declaredRecordsWithExactUnspsc": 5, "declaredRecordsTotal": 12},
            }},
            "proposalSections": [
                {"id": "executive_summary", "title": "Resumen ejecutivo", "status": "borrador_para_revision_humana",
                 "content": "Propuesta estructurada lista para revisión.", "sources": [{"source": "SECOP", "recordId": "CO1.REQ.11438852"}], "humanReviewRequired": True}
            ],
            "evidence": {},
        })

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(field for field in app.text_input if field.label == "¿Qué oportunidad buscas?").set_value("red")
    next(button for button in app.button if button.label == "Buscar oportunidades").click().run()
    next(field for field in app.checkbox if field.label == "Generar como demostración con datos ficticios").check()
    next(button for button in app.button if button.label == "Autorizo generar la propuesta").click().run()
    assert app.session_state["offer_process_id"] == "CO1.REQ.11438852"
    assert any("Propuesta estructurada lista para revisión." in md.value for md in app.markdown)
    assert any(m.label == "Presupuesto oficial" and "$350.000.000 COP" in m.value for m in app.metric)
    assert not app.exception


def test_propuestas_renders_secop_ii_structure_and_presentation_letter(monkeypatch):
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: None)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    app.session_state["draft"] = {
        "draftId": "d-secop",
        "processId": "CO1.REQ.9988",
        "title": "Suministro de portátiles",
        "entity": "Alcaldía Demo",
        "budgetCop": "120000000",
        "vigency": "vigente",
        "sourceStatus": "Publicado",
        "syntheticDemo": True,
        "syntheticCompany": True,
        "companyProfile": {"razon_social": "Empresa Demo TI SAS"},
        "companyAssessment": {"status": "demo_only", "dimensions": {
            "finances": {"latestPeriod": "2026-11", "liquidityCopRange": {"min": "50000000", "max": "150000000"},
                         "projectLimitCopRange": {"min": "100000000", "max": "200000000"}},
            "operationalCapacity": {"latestPeriod": "2026-11", "declaredPeopleAcrossRows": 12,
                                    "earliestStartDaysRange": {"min": "3", "max": "10"}},
            "experience": {"opportunityUnspsc": "43211500", "profileDeclaresExactUnspsc": True,
                           "declaredRecordsWithExactUnspsc": 3, "declaredRecordsTotal": 10},
        }},
        "proposalSections": [
            {"id": "executive_summary", "title": "Resumen ejecutivo", "status": "borrador_para_revision_humana",
             "content": "Contenido técnico de prueba.", "sources": [{"source": "SECOP", "recordId": "CO1.REQ.9988"}],
             "humanReviewRequired": True}
        ],
        "evidence": {},
    }
    app.run()
    checklist_df = next(df.value for df in app.dataframe if "Bloque" in df.value.columns)
    assert list(checklist_df["Bloque"]) == ["Formato 1", "Bloque A1", "Bloque A2", "Bloque A3", "Bloque A4", "Bloque B", "Bloque C"]
    assert any("FORMATO 1 – CARTA DE PRESENTACIÓN DE LA OFERTA" in item.value for item in app.text)
    assert any("Empresa Demo TI SAS (DATOS FICTICIOS DE DEMOSTRACIÓN)" in item.value for item in app.text)
    assert not app.exception


def test_chat_grounded_evidence_offers_direct_proposal_generation(monkeypatch):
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
        if url.endswith("/chat-control"):
            return Response({
                "output": "Encontré el proceso CO1.REQ.5544 compatible.",
                "evidence": [{"source": "radar", "items": [{"processId": "CO1.REQ.5544"}]}],
            })
        return Response({
            "draftId": "d-chat", "processId": "CO1.REQ.5544", "title": "Redes LAN",
            "entity": "Entidad Demo", "budgetCop": "80000000", "vigency": "vigente",
            "proposalSections": [], "evidence": {},
        })

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    app.chat_input[0].set_value("Busca oportunidades de redes").run()
    gen_btn = next(b for b in app.button if b.label == "Generar y abrir propuesta (CO1.REQ.5544)")
    gen_btn.click().run()
    assert any(url.endswith("/borrador-orquestado") and body["processId"] == "CO1.REQ.5544" for _, url, body in calls)
    assert app.session_state["draft"]["processId"] == "CO1.REQ.5544"
    assert app.session_state["offer_process_id"] == "CO1.REQ.5544"
    assert not app.exception


def test_ui_renders_pliego_compliance_matrix_and_addendum_warning(monkeypatch):
    from io import BytesIO
    from reportlab.pdfgen import canvas

    class Response:
        def __init__(self, payload):
            self.payload = payload
        def raise_for_status(self):
            pass
        def json(self):
            return self.payload

    monkeypatch.setattr("requests.request", lambda *args, **kwargs: Response({"status": "ok"}))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    pdf_buf = BytesIO()
    c = canvas.Canvas(pdf_buf)
    c.drawString(50, 750, "Requisito de prueba")
    c.save()
    app.session_state["draft"] = {
        "draftId": "d1",
        "processId": "CO1.REQ.77",
        "title": "T",
        "vigency": "vigente",
        "proposalSections": [],
        "requirementMatrix": {
            "warning": "Cruce orientativo",
            "summary": {"total": 1, "withDeclaredSupport": 1, "externalDocumentRequired": 0, "toVerify": 0},
            "rows": [{"page": 1, "category": "Técnico / Inventario", "coverage": "respaldo_parcial_declarado",
                      "companyEvidence": "Inventario: Switch PoE", "fragment": "Debe entregar switch PoE"}],
        },
        "evidence": {},
    }
    app.session_state["draft_outdated_by_addendum"] = {"processId": "CO1.REQ.77", "version": 2, "sha256": "a" * 64}
    app.run()
    assert any("desactualizado" in w.value and "adenda/versión 2" in w.value for w in app.warning)
    assert any("Cruce automático Pliegos cargados ↔ Empresa" in s.value for s in app.subheader)
    assert any(b.label == "Regenerar propuesta con nuevo pliego/adenda" for b in app.button)
    assert not app.exception


def test_propuestas_scenario_renders_margin_metrics_and_persists_state(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "costCop": "1155000",
                "contingencyCop": "55000",
                "priceCop": "1400000",
                "profitCop": "245000",
                "margin": "0.175",
                "financialFeasible": False,
                "reasons": ["Liquidez no comprobada"],
            }

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("json")))
        return Response()

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(btn for btn in app.button if btn.label == "Calcular").click().run()
    assert any(url.endswith("/escenario") for _, url, _ in calls)
    assert app.session_state["last_scenario_result"]["margin"] == "0.175"
    margin_metric = next(m for m in app.metric if m.label == "Margen de la propuesta")
    assert margin_metric.value == "17.5%"
    assert "+7.5 pp vs. mín." in (margin_metric.delta or "")
    assert not app.exception


def test_propuestas_compare_scenarios_renders_spanish_table_and_metrics(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "strategy": "equilibrado",
                "ranked": True,
                "reason": None,
                "assumptions": ["Comparación discreta de precios"],
                "scenarios": [
                    {
                        "priceCop": "1500000",
                        "costCop": "1155000",
                        "profitCop": "345000",
                        "margin": "0.23",
                        "financialFeasible": True,
                        "rankingScore": "0.75",
                    },
                    {
                        "priceCop": "1300000",
                        "costCop": "1155000",
                        "profitCop": "145000",
                        "margin": "0.1115",
                        "financialFeasible": True,
                        "rankingScore": "0.52",
                    },
                ],
            }

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs.get("json")))
        return Response()

    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(btn for btn in app.button if btn.label == "Comparar escenarios").click().run()
    assert any(url.endswith("/escenarios-orquestados") for _, url, _ in calls)
    assert len(app.session_state["last_scenarios_comparison"]["data"]["scenarios"]) == 2
    comp_df = next(df.value for df in app.dataframe if "Margen (%)" in df.value.columns)
    assert list(comp_df["Estado"]) == ["Factible", "Mejor estrategia"]
    assert not app.exception


def test_propuestas_scales_simulator_costs_to_active_project_and_formats_comparables(monkeypatch):
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: None)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    app.session_state["draft"] = {
        "draftId": "d-real-scale",
        "processId": "CO1.REQ.125M",
        "title": "Modernización tecnológica",
        "entity": "Entidad Demo",
        "budgetCop": "125538258",
        "vigency": "vigente",
        "companyAssessment": {"dimensions": {
            "finances": {"liquidityCopRange": {"min": "50000000", "max": "180000000"}}
        }},
        "proposalSections": [],
        "historicalComparables": {
            "status": "ok",
            "contracts": {
                "topAwardedSuppliers": {
                    "source": "https://www.datos.gov.co/resource/jbjy-vk9h.json",
                    "period": {"startInclusive": "2023-12-01", "endExclusive": "2026-12-01"},
                    "aggregateRows": [
                        {"supplierName": "INMOTICA S.A.S.", "contractCount": 5, "medianCop": "96053279", "totalCop": "681253279"}
                    ],
                },
                "monthlyAwards": {
                    "source": "https://www.datos.gov.co/resource/jbjy-vk9h.json",
                    "period": {"startInclusive": "2023-12-01", "endExclusive": "2026-12-01"},
                    "aggregateRows": [
                        {"month": "2026-01-01", "contractCount": 32, "medianCop": "50000000", "totalCop": "1600000000"}
                    ],
                },
            },
        },
        "evidence": {},
    }
    app.run()
    assert app.session_state["sim_price"] == 125538258
    assert app.session_state["sim_direct"] == 90387546
    assert app.session_state["sim_indirect"] == 12553826
    assert app.session_state["sim_comp_direct"] == 90387546
    assert app.session_state["sim_budget"] == 125538258
    assert app.session_state["sim_cash"] == 180000000
    assert app.session_state["sim_cash_known"] is True

    suppliers_df = next(df.value for df in app.dataframe if "Proveedor adjudicado" in df.value.columns)
    assert list(suppliers_df["Contratos ganados"]) == [5]
    assert list(suppliers_df["Valor mediano por contrato (COP)"]) == ["$96.053.279 COP"]
    monthly_df = next(df.value for df in app.dataframe if "Mes (AAAA-MM)" in df.value.columns)
    assert list(monthly_df["Mes (AAAA-MM)"]) == ["2026-01"]
    assert list(monthly_df["Contratos firmados"]) == [32]
    assert not app.exception


def test_propuestas_renders_secop_ii_upload_kit_buttons(monkeypatch):
    monkeypatch.setattr("requests.request", lambda *args, **kwargs: None)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    app.session_state["draft"] = {
        "draftId": "d-kit-1",
        "processId": "LP-2026-SECOP",
        "title": "Servicios de nube y ciberseguridad",
        "entity": "Entidad Oficial Demo",
        "budgetCop": "300000000",
        "vigency": "vigente",
        "syntheticDemo": True,
        "companyProfile": {"razon_social": "Empresa Demo S.A.S."},
        "companyAssessment": {
            "dimensions": {
                "finances": {"liquidityCopRange": {"min": 80_000_000, "max": 120_000_000}},
                "experience": {"opportunityUnspsc": "81112000", "matchingExamples": []},
            }
        },
        "proposalSections": [
            {
                "id": "executive_summary",
                "title": "Resumen ejecutivo",
                "status": "completo",
                "content": "Arquitectura redundante de alta disponibilidad.",
                "sources": ["secop"],
            }
        ],
        "evidence": {},
    }
    app.session_state["last_scenario_result"] = {
        "recommendedOffer": 280_000_000,
        "estimatedCost": 230_000_000,
    }
    app.run()
    assert not app.exception
    assert any(
        "Plantillas profesionales listas para diligenciar y cargar en SECOP II" in md.value
        for md in app.markdown
    )
    dl_labels = {btn.label for btn in app.get("download_button")}
    assert "Descargar Kit Completo SECOP II (ZIP por Sobres)" in dl_labels
    assert "Formato 1 Carta (DOCX)" in dl_labels
    assert "Formato 3 Experiencia (DOCX)" in dl_labels
    assert "Formato 4 Financiero (DOCX)" in dl_labels
    assert "Formato 5 Parafiscales (DOCX)" in dl_labels
    assert "Sobre 1 · Propuesta Técnica (DOCX)" in dl_labels
    assert "Sobre 2 · Oferta Económica (XLSX)" in dl_labels
