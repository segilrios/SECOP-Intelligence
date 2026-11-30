from datetime import date
from urllib.parse import parse_qs, urlparse

from processing.comparables import query_comparables


def test_comparables_are_aggregated_bounded_cached_and_never_a_company_win_probability(tmp_path):
    calls = []

    def fetch(url):
        query = parse_qs(urlparse(url).query)
        calls.append(query)
        if "/p6dx-8zbt." in url:
            assert "count(distinct id_del_proceso)" in query["$select"][0]
            assert "fecha_de_publicacion_del" in query["$where"][0]
            assert "V1.92121504" in query["$where"][0]
            assert "tipo_de_contrato = 'Decreto 092 de 2017'" in query["$where"][0]
            return [{"adjudicado": "Sí", "process_count": "512"},
                    {"adjudicado": "No", "process_count": "2404"}]
        assert "fecha_de_firma" in query["$where"][0]
        assert "tipo_de_contrato = 'Decreto 092 de 2017'" in query["$where"][0]
        selected = query["$select"][0]
        assert "median(valor_del_contrato)" in selected
        if "proveedor_adjudicado" in selected:
            assert "documento_proveedor" not in selected
            assert query["$limit"] == ["10"]
            assert query["$group"] == ["proveedor_adjudicado"]
            return [{"proveedor_adjudicado": "Empresa Pública Ejemplo", "contract_count": "6",
                     "median_cop": "50000000", "total_cop": "210000000"}]
        if "date_trunc_ym(fecha_de_firma)" in selected:
            assert query["$group"] == ["date_trunc_ym(fecha_de_firma)"]
            return [{"period_month": "2025-04-01T00:00:00.000", "contract_count": "8",
                     "median_cop": "60000000", "total_cop": "480000000"}]
        return [{"tipo_de_contrato": "Decreto 092 de 2017", "contract_count": "89",
                 "mean_cop": "190030326", "median_cop": "5882040",
                 "min_cop": "711750", "max_cop": "2129972198"}]

    opportunity = {"raw": {"codigo_principal_de_categoria": "V1.92121504",
                            "tipo_de_contrato": "Decreto 092 de 2017"}}
    result = query_comparables(opportunity, cache_dir=tmp_path, today=date(2026, 11, 30), fetch_json=fetch)
    cached = query_comparables(opportunity, cache_dir=tmp_path, today=date(2026, 11, 30),
                               fetch_json=lambda _: (_ for _ in ()).throw(AssertionError("cache miss")))

    assert result["period"] == {"startInclusive": "2023-11-30", "endExclusive": "2026-11-30"}
    assert result["processes"]["uniqueProcessesWithLabel"] == 2916
    assert result["processes"]["descriptiveAdjudicationShare"] == round(512 / 2916, 4)
    assert result["contracts"]["aggregateRows"][0]["count"] == 89
    assert result["prediction"]["probability"] is None
    assert result["processes"]["shareIsNotCompanyWinProbability"] is True
    assert result["contracts"]["rawRecordsPersisted"] is False
    assert len(calls) == 4
    assert cached["cache"]["hit"] is True
    supplier_result = result["contracts"]["topAwardedSuppliers"]
    assert supplier_result["aggregateRows"] == [{"supplierName": "Empresa Pública Ejemplo",
        "contractCount": 6, "medianCop": "50000000", "totalCop": "210000000"}]
    assert supplier_result["excludedFields"] == ["documento_proveedor"]
    assert supplier_result["rawRecordsPersisted"] is False
    monthly = result["contracts"]["monthlyAwards"]
    assert monthly["grouping"] == "date_trunc_ym(fecha_de_firma)"
    assert monthly["aggregateRows"] == [{"month": "2025-04-01", "contractCount": 8,
        "medianCop": "60000000", "totalCop": "480000000"}]
    assert monthly["source"].endswith("jbjy-vk9h.json")
    assert result["prediction"]["probability"] is None


def test_comparables_do_not_query_without_a_valid_unspsc():
    result = query_comparables({"raw": {"codigo_principal_de_categoria": "not-a-code"}},
                               fetch_json=lambda _: (_ for _ in ()).throw(AssertionError("unexpected query")))
    assert result["status"] == "unavailable"
    assert result["prediction"]["probability"] is None


def test_comparable_stale_aggregate_expires_after_one_day(tmp_path, monkeypatch):
    from processing import comparables

    now = [1_800_000_000]
    monkeypatch.setattr(comparables.time, "time", lambda: now[0])
    opportunity = {"raw": {"codigo_principal_de_categoria": "V1.92121504",
                            "tipo_de_contrato": "Decreto 092 de 2017"}}

    def fetch(url):
        if "/p6dx-8zbt." in url:
            return []
        return []

    cached = query_comparables(opportunity, cache_dir=tmp_path, today=date(2026, 11, 30), fetch_json=fetch)
    assert cached["status"] == "ok"
    now[0] += 24 * 60 * 60 + 1
    expired = query_comparables(opportunity, cache_dir=tmp_path, today=date(2026, 11, 30),
        fetch_json=lambda _: (_ for _ in ()).throw(comparables.ComparableSourceError("offline")))
    assert expired["status"] == "source_unavailable"
    assert "cache" not in expired


def test_process_type_filter_failure_is_explicit(tmp_path):
    from processing.comparables import ComparableSourceError

    opportunity = {"raw": {"codigo_principal_de_categoria": "V1.92121504",
                           "tipo_de_contrato": "Decreto 092 de 2017"}}
    result = query_comparables(opportunity, cache_dir=tmp_path, today=date(2026, 11, 30),
        fetch_json=lambda _: (_ for _ in ()).throw(ComparableSourceError("campo no admitido")))
    assert result["status"] == "source_unavailable"
    assert "No se pudo aplicar tipo_de_contrato a la cohorte de procesos" in result["warning"]
    assert result["prediction"]["probability"] is None
