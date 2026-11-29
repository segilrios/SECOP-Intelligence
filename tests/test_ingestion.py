import pytest
from processing.ingestion import persist_company_snapshot


def test_company_change_after_lock_prevents_any_database_write(monkeypatch):
    statements = []
    class Cursor:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def execute(self, query, params):
            statements.append(query)
    class Connection:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def cursor(self):
            return Cursor()
    monkeypatch.setattr("processing.ingestion.psycopg.connect", lambda url: Connection())
    initial = {"sha256": "old", "mappingHash": "map"}
    with pytest.raises(ValueError, match="cambió"):
        persist_company_snapshot("unused", initial, "empresa.csv",
                                 verify_current=lambda: {"sha256": "new", "mappingHash": "map"})
    assert len(statements) == 1
    assert "pg_advisory_xact_lock" in statements[0]
