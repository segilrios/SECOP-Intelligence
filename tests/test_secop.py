from io import BytesIO
from urllib.error import HTTPError

import pytest

from urllib.parse import parse_qs, urlparse

from processing.secop import (
    SecopError,
    extract_company_unspsc_codes,
    latest_processes,
    present_processes,
    search_processes,
)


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


def test_latest_processes_filters_out_null_publication_dates(monkeypatch):
    seen_urls = []
    def fake_open(req, timeout=20):
        seen_urls.append(req.full_url)
        return Response(b'[]')
    monkeypatch.setattr("processing.secop.urlopen", fake_open)
    latest_processes(5)
    qs = parse_qs(urlparse(seen_urls[0]).query)
    assert "fecha_de_publicacion_del IS NOT NULL" in qs["$where"][0]


def test_search_processes_builds_validated_filters_and_rejects_bad_input(monkeypatch):
    seen_urls = []
    def fake_open(req, timeout=20):
        seen_urls.append(req.full_url)
        return Response(b'[{"id_del_proceso":"CO1.REQ.9","estado_del_procedimiento":"Publicado","fecha_de_publicacion_del":"2026-11-01T00:00:00","fecha_de_recepcion_de":"2035-01-01T00:00:00"}]')
    monkeypatch.setattr("processing.secop.urlopen", fake_open)
    result = search_processes(limit=10, unspsc_codes=["43211500"], query="portatil", department="Caldas", only_vigente=True)
    assert result["items"][0]["processId"] == "CO1.REQ.9"
    qs = parse_qs(urlparse(seen_urls[0]).query)
    where = qs["$where"][0]
    assert "fecha_de_publicacion_del IS NOT NULL" in where
    assert "estado_del_procedimiento = 'Publicado'" in where
    assert "'V1.43211500'" in where
    assert "Caldas" in where
    assert "fecha_de_recepcion_de >" in where
    assert qs["$q"] == ["portatil"]
    with pytest.raises(ValueError):
        search_processes(unspsc_codes=["bad"])
    with pytest.raises(ValueError):
        search_processes(department="Caldas; DROP TABLE")


def test_extract_company_unspsc_codes_reads_profile_and_experience():
    codes = extract_company_unspsc_codes({
        "perfil": [{"data": {"codigos_unspsc": "43211500;43211600"}}],
        "experiencia": [{"data": {"codigo_unspsc": "81112300;43211500"}}],
    })
    assert codes == ["43211500", "43211600", "81112300"]
