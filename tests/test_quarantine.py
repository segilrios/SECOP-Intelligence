import hashlib
import json
import pytest
from processing.quarantine import quarantine_company


def test_quarantine_preserves_source_and_is_idempotent(tmp_path):
    source = tmp_path / "empresa.csv"
    source.write_bytes(b"datos invalidos")
    rejected = tmp_path / "rejected"
    rejected.mkdir()
    first = quarantine_company(source, rejected, "columnas invalidas")
    second = quarantine_company(source, rejected, "columnas invalidas")
    assert source.read_bytes() == b"datos invalidos"
    assert first["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest() == second["sha256"]
    assert (rejected / first["file"]).read_bytes() == source.read_bytes()
    assert len(list(rejected.glob("*.csv"))) == 1
    report = next(rejected.glob("*.reason.json"))
    assert json.loads(report.read_text())["reason"] == "columnas invalidas"


def test_quarantine_rejects_symlink_source(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"invalid")
    link = tmp_path / "link.csv"
    link.symlink_to(source)
    with pytest.raises(ValueError):
        quarantine_company(link, tmp_path, "invalid")
