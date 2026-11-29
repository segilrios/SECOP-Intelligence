from io import BytesIO
from urllib.error import HTTPError

import pytest

from processing.secop import SecopError, latest_processes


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
