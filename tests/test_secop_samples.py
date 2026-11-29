import hashlib
import json

import pytest

from processing.secop_samples import collect_sample


def test_sample_manifest_confirms_hash_and_filter(tmp_path, monkeypatch):
    monkeypatch.setattr("processing.secop_samples.latest_processes", lambda limit: {
        "source": "https://www.datos.gov.co/resource/p6dx-8zbt.json", "filters": {"$limit": limit},
        "retrievedAt": "2026-01-01T00:00:00Z", "items": [{"processId": "fixture", "raw": {"id_del_proceso": "fixture"}}]})
    result = collect_sample(tmp_path, 1)
    payload = (tmp_path / result["file"]).read_bytes()
    assert hashlib.sha256(payload).hexdigest() == result["sha256"]
    assert json.loads(payload)["items"][0]["processId"] == "fixture"
    manifests = list(tmp_path.glob("*.manifest.json"))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text())["sha256"] == result["sha256"]
    from processing.secop_ingestion import read_manifest
    _, rows, _ = read_manifest(tmp_path, result["manifestFile"])
    assert rows == [{"id_del_proceso": "fixture"}]
    assert not list(tmp_path.glob("*.part"))


def test_rejects_symlink_directory(tmp_path):
    directory = tmp_path / "actual"
    directory.mkdir()
    link = tmp_path / "link"
    link.symlink_to(directory, target_is_directory=True)
    with pytest.raises(ValueError):
        collect_sample(link)
