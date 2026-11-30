from uuid import uuid4

import pytest

from processing.confirmation import confirm_proposal


def test_confirmation_requires_checkbox_before_database_access(monkeypatch):
    monkeypatch.setattr("processing.confirmation.psycopg.connect", lambda _: pytest.fail("unexpected database access"))
    with pytest.raises(ValueError, match="confirmación explícita"):
        confirm_proposal("unused", session_id=uuid4(), action_id=uuid4(), proposal_id=uuid4(),
                         version=1, content_hash="a" * 64, confirmed=False, idempotency_key=uuid4())


def test_confirmation_binds_parameters(monkeypatch):
    calls = []
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, sql, params): calls.append((sql, params))
        def fetchone(self): return ({"ok": True, "receiptId": "fixture"},)
    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()
    monkeypatch.setattr("processing.confirmation.psycopg.connect", lambda _: Connection())
    session, action, proposal, key = uuid4(), uuid4(), uuid4(), uuid4()
    result = confirm_proposal("unused", session_id=session, action_id=action, proposal_id=proposal,
                              version=2, content_hash="a" * 64, confirmed=True, idempotency_key=key)
    assert result["ok"] is True
    assert calls[0][1] == (session, action, proposal, 2, "a" * 64, True, key)
    assert calls[0][0].count("%s") == 7
