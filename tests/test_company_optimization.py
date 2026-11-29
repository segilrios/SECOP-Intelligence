import hashlib
from decimal import Decimal
from pathlib import Path

import pytest

from processing.company import CompanyError, read_company
from processing.optimization import evaluate_scenario


FIXTURE = Path(__file__).parent / "fixtures" / "empresa_fixture.csv"


def test_company_keeps_source_and_separates_projection():
    before = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    result = read_company(FIXTURE)
    assert result["sha256"] == before
    assert result["cashBalanceCop"] == "900000"
    assert len(result["inventory"]) == 2
    assert len([event for event in result["cashEvents"] if event["kind"] == "proyectado"]) == 1
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == before


def test_invalid_csv_is_rejected(tmp_path):
    file = tmp_path / "bad.csv"
    file.write_text("tipo,id\ninventario,1\n", encoding="utf-8")
    with pytest.raises(CompanyError):
        read_company(file)


def test_profit_and_liquidity():
    result = evaluate_scenario("1000000", "100000", ".05", "1400000", ".1", "800000")
    assert Decimal(result["costCop"]) == Decimal("1155000")
    assert Decimal(result["profitCop"]) == Decimal("245000")
    assert Decimal(result["margin"]) == Decimal(".175")
    assert result["financialFeasible"] is False
    assert result["probability"] is None
    assert result["feasible"] is None
    assert result["eligibility"] == "por_verificar"


def test_unknown_liquidity_is_not_feasible():
    assert not evaluate_scenario("100", "0", "0", "200", ".1")["financialFeasible"]


def test_company_rejects_events_before_opening_balance(tmp_path):
    content = FIXTURE.read_text(encoding="utf-8").replace("2026-01-02,-100000", "2025-12-31,-100000")
    source = tmp_path / "company.csv"
    source.write_text(content, encoding="utf-8")
    with pytest.raises(CompanyError, match="anteriores"):
        read_company(source)


def test_scenario_rejects_out_of_range_amounts():
    with pytest.raises(ValueError, match=r"10\^18"):
        evaluate_scenario("1e999999999", "0", "0", "100", ".1", "100")


def test_company_rejects_duplicate_or_extra_columns(tmp_path):
    source = tmp_path / "bad.csv"
    text = FIXTURE.read_text(encoding="utf-8")
    source.write_text(text.replace("tipo,id,descripcion", "tipo,id,id,descripcion"), encoding="utf-8")
    with pytest.raises(CompanyError, match="columnas duplicadas"):
        read_company(source)
    lines = text.splitlines()
    lines[1] += ",dato-extra"
    source.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(CompanyError, match="número de columnas"):
        read_company(source)


def test_explicit_mapping_changes_headers_and_tracks_mapping_hash(tmp_path):
    import json
    mapping = json.loads((Path(__file__).parents[1] / "config" / "company_mapping.example.json").read_text())
    mapping["delimiter"] = ";"
    mapping["row_type_column"] = "clase"
    source = tmp_path / "mapped.csv"
    original = FIXTURE.read_text(encoding="utf-8").replace("tipo,", "clase,").replace(",", ";")
    source.write_text(original, encoding="utf-8")
    result = read_company(source, mapping)
    assert result["cashBalanceCop"] == "900000"
    assert len(result["inventory"]) == 2
    assert result["mapping"] == "configurado"
    assert result["mappingHash"] != read_company(FIXTURE)["mappingHash"]
    assert source.read_text(encoding="utf-8") == original


def test_mapping_rejects_ambiguous_row_kinds(tmp_path):
    import json
    mapping = json.loads((Path(__file__).parents[1] / "config" / "company_mapping.example.json").read_text())
    mapping["cash_type_mapping"] = {"entrada": "real", "salida": "real"}
    with pytest.raises(CompanyError, match="ambiguo"):
        read_company(FIXTURE, mapping)


def test_company_rejects_unterminated_quote(tmp_path):
    source = tmp_path / "bad.csv"
    text = FIXTURE.read_text(encoding="utf-8")
    source.write_text(text + 'real,ID,"sin cierre', encoding="utf-8")
    with pytest.raises(CompanyError, match="comillas"):
        read_company(source)


def test_company_does_not_follow_symlink(tmp_path):
    link = tmp_path / "company.csv"
    link.symlink_to(FIXTURE.resolve())
    with pytest.raises(CompanyError):
        read_company(link)


def test_company_rejects_values_that_database_would_round_or_overflow(tmp_path):
    source = tmp_path / "bad.csv"
    text = FIXTURE.read_text(encoding="utf-8")
    source.write_text(text.replace("10,100000", "10.00001,100000"), encoding="utf-8")
    with pytest.raises(CompanyError, match="decimales"):
        read_company(source)
    source.write_text(text.replace("10,100000", "10000000000000000,100000"), encoding="utf-8")
    with pytest.raises(CompanyError, match="rango"):
        read_company(source)
    source.write_text(text.replace("2026-01-02,-100000", "2026-01-02,-100000.001"), encoding="utf-8")
    with pytest.raises(CompanyError, match="decimales"):
        read_company(source)


def test_company_rejects_extreme_exponents(tmp_path):
    source = tmp_path / "bad.csv"
    text = FIXTURE.read_text(encoding="utf-8")
    source.write_text(text.replace("10,100000", "1e999999999,100000"), encoding="utf-8")
    with pytest.raises(CompanyError, match="rango"):
        read_company(source)


def test_inventory_and_cash_can_share_identifier_without_collision(tmp_path):
    source = tmp_path / "company.csv"
    text = FIXTURE.read_text(encoding="utf-8").replace("real,C001,", "real,SKU001,")
    source.write_text(text, encoding="utf-8")
    result = read_company(source)
    assert result["inventory"][0]["sku"] == "SKU001"
    assert any(event["id"] == "SKU001" for event in result["cashEvents"])
