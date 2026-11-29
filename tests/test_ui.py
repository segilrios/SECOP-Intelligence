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
