import json
from urllib.error import HTTPError, URLError

import pytest

from processing.historical import DownloadError, download_window


def test_resume_across_runs_without_duplicate_offsets(tmp_path):
    calls = []
    def fetch(dataset, start, end, offset, limit):
        calls.append(offset)
        data = [{"id": i} for i in range(5)]
        return data[offset:offset + limit]
    first = download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", page_size=2, max_pages=1, fetch=fetch)
    assert first["offset"] == 2
    assert not first["complete"]
    second = download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", page_size=2, max_pages=3, fetch=fetch)
    assert second["offset"] == 5
    assert second["complete"]
    assert calls == [0, 2, 4]
    assert len(list(tmp_path.glob("*.manifest.json"))) == 3
    manifest = json.loads((tmp_path / second["lastManifest"]).read_text())
    assert manifest["count"] == 1


def test_retries_rate_limit_and_timeout(tmp_path):
    calls, delays = [], []
    def fetch(*args):
        calls.append(args)
        if len(calls) == 1:
            raise HTTPError("https://www.datos.gov.co", 429, "limited", {"Retry-After": "3"}, None)
        if len(calls) == 2:
            raise URLError("timeout")
        return []
    state = download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", fetch=fetch,
                            sleep=delays.append, jitter=lambda delay: 0)
    assert state["complete"]
    assert delays == [3, 2]


def test_failed_page_does_not_advance_checkpoint(tmp_path):
    def fetch(dataset, start, end, offset, limit):
        if offset == 0:
            return [{"id": 1}, {"id": 2}]
        raise URLError("timeout")
    with pytest.raises(DownloadError):
        download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", page_size=2,
                        fetch=fetch, sleep=lambda _: None, jitter=lambda _: 0)
    checkpoint = next(tmp_path.glob("*.checkpoint.json"))
    assert json.loads(checkpoint.read_text())["offset"] == 2


def test_unknown_dataset_and_bad_date_do_not_fetch(tmp_path):
    with pytest.raises(ValueError):
        download_window(tmp_path, "unsafe", "2025-01-01", "2025-02-01")
    with pytest.raises(ValueError):
        download_window(tmp_path, "p6dx-8zbt", "2025-01-01' OR 1=1", "2025-02-01")


def test_failure_before_checkpoint_can_resume_without_duplicate_batch(tmp_path, monkeypatch):
    import processing.historical as historical
    original = historical._atomic_write
    def fail_checkpoint(path, data):
        if path.name.endswith(".checkpoint.json"):
            raise OSError("simulated crash before checkpoint")
        return original(path, data)
    monkeypatch.setattr(historical, "_atomic_write", fail_checkpoint)
    fetch = lambda *args: [{"id": "first"}]
    with pytest.raises(OSError):
        download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", page_size=2, fetch=fetch)
    assert not list(tmp_path.glob("*.checkpoint.json"))
    monkeypatch.setattr(historical, "_atomic_write", original)
    resumed = download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", page_size=2, fetch=fetch)
    assert resumed["complete"]
    assert len(list(tmp_path.glob("*.manifest.json"))) == 1
    assert len([p for p in tmp_path.glob("*.json") if not p.name.endswith((".manifest.json", ".checkpoint.json"))]) == 1


def test_second_runner_is_rejected_while_window_is_locked(tmp_path):
    import fcntl
    lock = tmp_path / "p6dx-8zbt_2025-01-01_2025-02-01.lock"
    with lock.open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        with pytest.raises(DownloadError, match="activa"):
            download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", fetch=lambda *args: [])


def test_retry_after_http_date_and_delay_cap(tmp_path):
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime
    delays = []
    calls = []
    future = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=120), usegmt=True)
    def fetch(*args):
        calls.append(args)
        if len(calls) == 1:
            raise HTTPError("https://www.datos.gov.co", 429, "limited", {"Retry-After": future}, None)
        return []
    download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", fetch=fetch,
                    sleep=delays.append, jitter=lambda delay: 0)
    assert delays == [60]


def test_checkpoint_and_lock_symlinks_are_rejected(tmp_path):
    outside = tmp_path / "elsewhere"
    outside.write_text("{}")
    lock = tmp_path / "p6dx-8zbt_2025-01-01_2025-02-01.lock"
    lock.symlink_to(outside)
    with pytest.raises(DownloadError, match="simbólicas"):
        download_window(tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", fetch=lambda *args: [])


def test_fetch_rejects_injection_before_network(monkeypatch):
    from processing.historical import fetch_page
    calls = []
    monkeypatch.setattr("processing.historical.urlopen", lambda *args, **kwargs: calls.append(args))
    with pytest.raises(ValueError):
        fetch_page("p6dx-8zbt", "2025-01-01' OR 1=1", "2025-02-01", 0, 2)
    with pytest.raises(ValueError):
        fetch_page("not-allowed", "2025-01-01", "2025-02-01", 0, 2)
    assert calls == []


def test_n8n_pages_resume_and_reject_stale_cursor(tmp_path):
    from processing.historical import accept_page, page_state
    window = (tmp_path, "p6dx-8zbt", "2025-01-01", "2025-02-01", 2)
    assert page_state(*window)["offset"] == 0
    first = accept_page(*window, 0, [{"id": 1}, {"id": 2}])
    assert first["offset"] == 2
    assert page_state(*window)["lastManifest"] == first["lastManifest"]
    with pytest.raises(ValueError, match="cursor cambió"):
        accept_page(*window, 0, [{"id": 1}, {"id": 2}])
    last = accept_page(*window, 2, [{"id": 3}])
    assert last["complete"] is True
    assert last["offset"] == 3
