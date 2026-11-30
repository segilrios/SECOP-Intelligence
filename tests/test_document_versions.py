from pathlib import Path

import pytest

from processing.document_versions import register_document


def test_unknown_process_does_not_create_a_file(monkeypatch, tmp_path: Path):
    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query, params):
            pass

        def fetchone(self):
            return None

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def cursor(self):
            return Cursor()

    monkeypatch.setattr("processing.document_versions.psycopg.connect", lambda url: Connection())
    with pytest.raises(ValueError, match="no existe"):
        register_document("unused", tmp_path, "missing", b"fixture")
    assert list(tmp_path.iterdir()) == []
