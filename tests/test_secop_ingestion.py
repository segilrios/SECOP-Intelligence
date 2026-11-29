import hashlib
import json
import pytest
from processing.secop_ingestion import read_manifest


def fixture_page(directory):
    raw = json.dumps([{"id_del_proceso": "fixture"}]).encode()
    (directory / "page.json").write_bytes(raw)
    manifest = {"dataset": "p6dx-8zbt", "coverage": "full", "file": "page.json", "sha256": hashlib.sha256(raw).hexdigest(),
                "count": 1, "source": "https://www.datos.gov.co/resource/p6dx-8zbt.json",
                "retrievedAt": "2026-01-01T00:00:00+00:00"}
    (directory / "page.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return manifest


def test_manifest_verifies_source_hash_and_count(tmp_path):
    manifest = fixture_page(tmp_path)
    actual, records, retrieved = read_manifest(tmp_path, "page.manifest.json")
    assert actual == manifest
    assert records[0]["id_del_proceso"] == "fixture"
    assert retrieved.tzinfo is not None
    (tmp_path / "page.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="hash"):
        read_manifest(tmp_path, "page.manifest.json")


def test_manifest_rejects_path_traversal_and_wrong_source(tmp_path):
    manifest = fixture_page(tmp_path)
    with pytest.raises(ValueError):
        read_manifest(tmp_path, "../page.manifest.json")
    manifest["source"] = "https://example.invalid"
    (tmp_path / "page.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="Fuente"):
        read_manifest(tmp_path, "page.manifest.json")


def test_sample_envelope_preserves_original_rows(tmp_path):
    manifest = fixture_page(tmp_path)
    raw = json.dumps({"items": [{"processId": "display", "raw": {"id_del_proceso": "original"}}]}).encode()
    (tmp_path / "page.json").write_bytes(raw)
    manifest["sha256"] = hashlib.sha256(raw).hexdigest()
    (tmp_path / "page.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    _, records, _ = read_manifest(tmp_path, "page.manifest.json")
    assert records == [{"id_del_proceso": "original"}]


def test_incomplete_coverage_cannot_overwrite_full_records(tmp_path):
    manifest = fixture_page(tmp_path)
    manifest.pop("coverage")
    (tmp_path / "page.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="cobertura"):
        read_manifest(tmp_path, "page.manifest.json")


def test_manifest_rejects_page_larger_than_limit(tmp_path):
    manifest = fixture_page(tmp_path)
    raw = json.dumps([{"id_del_proceso": str(i)} for i in range(501)]).encode()
    (tmp_path / "page.json").write_bytes(raw)
    manifest["sha256"] = hashlib.sha256(raw).hexdigest()
    manifest["count"] = 501
    (tmp_path / "page.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="número"):
        read_manifest(tmp_path, "page.manifest.json")
