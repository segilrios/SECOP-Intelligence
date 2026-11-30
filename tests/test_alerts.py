from processing.alerts import build_alert_candidates


def test_alert_identity_is_stable_and_changes_with_source_version():
    source = {"source": "fixture", "retrievedAt": "2026-01-01", "filters": {"limit": 2}}
    company = {"sha256": "company", "mappingHash": "mapping", "inventory": [], "synthetic": True}
    ranking = {"method": "fixture-v1", "items": [
        {"processId": "A", "title": "Oportunidad", "score": .8, "vigency": "vigente", "raw": {"id": "A", "version": 1}},
        {"processId": "B", "title": "Otra", "score": .2, "raw": {"id": "B"}}]}
    first = build_alert_candidates(ranking, company, source, .7)
    second = build_alert_candidates(ranking, company, source, .7)
    assert len(first) == 1
    assert first[0]["alertId"] == second[0]["alertId"]
    assert first[0]["draft"]["draftId"] == second[0]["draft"]["draftId"]
    assert first[0]["draft"]["status"] == "partial"
    assert first[0]["draft"]["prediction"]["probability"] is None
    ranking["items"][0]["raw"]["version"] = 2
    updated = build_alert_candidates(ranking, company, source, .7)
    assert updated[0]["versionKey"] != first[0]["versionKey"]


def test_persistence_refuses_source_that_changed_before_writing(monkeypatch):
    from processing.alerts import persist_alert_candidates
    import psycopg

    statements = []
    class Cursor:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def execute(self, query, params):
            statements.append(query)
        def fetchone(self):
            if "company_snapshot" in statements[-1]:
                return ("snapshot-version",)
            if "secop_process" in statements[-1]:
                return ({"id": "A", "version": 2},)
            raise AssertionError("Unexpected query")
    class Connection:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def cursor(self):
            return Cursor()
    monkeypatch.setattr(psycopg, "connect", lambda _: Connection())
    company = {"sha256": "company", "mappingHash": "mapping", "inventory": []}
    ranking = {"method": "fixture-v1", "items": [{"processId": "A", "score": .8, "vigency": "vigente",
                                                     "raw": {"id": "A", "version": 1}}]}
    source = {"source": "fixture", "retrievedAt": "2026-01-01", "filters": {}}
    alerts = build_alert_candidates(ranking, company, source, .7)
    result = persist_alert_candidates("unused", alerts, company)
    assert result["skippedProcessIds"] == ["A"]
    assert result["inserted"] == 0
    assert not any("INSERT INTO" in statement for statement in statements)
