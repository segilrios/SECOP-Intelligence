from io import BytesIO
from urllib.error import HTTPError

import pytest

from processing.secop import SecopError, latest_processes, present_processes


class Response(BytesIO):
    pass


def test_secop_result_keeps_raw_and_unknown_status(monkeypatch):
    monkeypatch.setattr("processing.secop.urlopen", lambda *args, **kwargs: Response(
        b'[{"id_del_proceso":"CO1.REQ.123","nombre_del_procedimiento":"Prueba","urlproceso":{"url":"https://example.test"}}]'))
    result = latest_processes(1)
    assert result["items"][0]["processId"] == "CO1.REQ.123"
    assert result["items"][0]["status"] == "desconocido"
    assert result["items"][0]["raw"]["id_del_proceso"] == "CO1.REQ.123"
    assert result["filters"]["$limit"] == 1


def test_secop_limit_and_upstream_error(monkeypatch):
    with pytest.raises(ValueError):
        latest_processes(101)
    def fail(*args, **kwargs):
        raise HTTPError("https://www.datos.gov.co", 429, "rate limit", {}, None)
    monkeypatch.setattr("processing.secop.urlopen", fail)
    with pytest.raises(SecopError):
        latest_processes()


def test_vigency_requires_published_process_and_current_official_deadline():
    records = [
        {"id_del_proceso": "draft", "estado_del_procedimiento": "Borrador",
         "fecha_de_recepcion_de": "2035-01-01T00:00:00"},
        {"id_del_proceso": "missing-publication", "estado_del_procedimiento": "Publicado",
         "fecha_de_recepcion_de": "2035-01-01T00:00:00"},
        {"id_del_proceso": "open", "estado_del_procedimiento": "Publicado",
         "fecha_de_publicacion_del": "2026-01-01T00:00:00", "fecha_de_recepcion_de": "2035-01-01T00:00:00"},
        {"id_del_proceso": "expired", "estado_del_procedimiento": "Publicado",
         "fecha_de_publicacion_del": "2020-01-01T00:00:00", "fecha_de_recepcion_de": "2020-02-01T00:00:00"},
    ]
    result = present_processes(records, retrieved_at="fixture", filters={})
    assert [item["vigency"] for item in result["items"]] == ["no_publicado", "indeterminada", "vigente", "plazo_vencido"]
