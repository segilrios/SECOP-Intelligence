import hashlib
import json
import pytest
from processing.secop_ingestion import read_manifest


def fixture_page(directory):
    raw = json.dumps([{"id_del_proceso": "fixture"}]).encode()
    (directory / "page.json").write_bytes(raw)
    manifest = {"dataset": "p6dx-8zbt", "file": "page.json", "sha256": hashlib.sha256(raw).hexdigest(),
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
