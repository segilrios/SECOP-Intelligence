from decimal import Decimal
import pytest
from processing.secop_mapping import normalize_contract, normalize_process


def test_process_preserves_identifiers_and_bogota_timezone():
    result = normalize_process({"id_del_proceso": "CO1.REQ.1", "id_del_portafolio": "CO1.BDOS.2",
        "precio_base": "100000.50", "fecha_de_publicacion_del": "2025-01-01T10:00:00",
        "fecha_de_recepcion_de": "2025-02-01T10:00:00",
        "urlproceso": {"url": "https://www.datos.gov.co/example"}})
    assert result["process_id"] == "CO1.REQ.1"
    assert result["portfolio_id"] == "CO1.BDOS.2"
    assert result["budget_cop"] == Decimal("100000.50")
    assert result["published_at"].utcoffset().total_seconds() == -18000
    assert result["deadline_at"].utcoffset().total_seconds() == -18000


def test_contract_keeps_process_reference_without_join():
    result = normalize_contract({"id_contrato": "C1", "proceso_de_compra": "CO1.BDOS.2",
                                 "valor_del_contrato": "not-numeric"})
    assert result["purchase_process_id"] == "CO1.BDOS.2"
    assert result["amount_cop"] is None
    with pytest.raises(ValueError):
        normalize_process({})
