from pathlib import Path
from streamlit.testing.v1 import AppTest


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
        return Response(draft if url.endswith("/borrador") else source)
    monkeypatch.setattr("requests.request", fake_request)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app" / "app.py")).run()
    next(button for button in app.button if button.label == "Consultar SECOP").click().run()
    next(button for button in app.button if button.label == "Preparar borrador parcial").click().run()
    assert calls[-1][0:2] == ("POST", "http://n8n:5678/webhook/v1/borrador")
    assert calls[-1][2] == {"processId": "demo-1"}
    assert app.session_state["draft"]["status"] == "partial"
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
