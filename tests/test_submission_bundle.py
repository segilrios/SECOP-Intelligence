import json
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest

from processing.submission_bundle import build_submission_bundle, submission_checks


NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def real_draft():
    return {"processId": "CO1.REQ.1", "syntheticCompany": False,
            "officialCheck": {"status": "vigente", "sourceStatus": "Publicado", "publishedAt": "2026-11-29T11:00:00+00:00", "checkedAt": "2026-11-30T11:00:00+00:00",
                              "deadlineAt": "2026-12-01T12:00:00+00:00"},
            "documentRequirements": {"status": "available", "documents": [{"sha256": "a" * 64, "requirements": [{"page": 1}]}]},
            "proposalSections": [{"id": section, "content": "Contenido para revisar", "sources": [{"source": "fixture"}]}
                                 for section in ("executive_summary", "technical_approach", "operational_plan", "relevant_experience", "commercial_conditions")]}


def test_bundle_contains_exact_files_and_index_without_submitting():
    draft = real_draft()
    content = b"contenido de prueba"
    blob, manifest = build_submission_bundle(draft, [("Oferta.pdf", content)], True, NOW)
    assert manifest["status"] == "declaracion_y_controles_registrados"
    assert manifest["submissionAllowed"] is False
    assert manifest["reviewIsUserDeclaration"] is True
    assert manifest["attachmentsIndependentlyVerified"] is False
    with ZipFile(BytesIO(blob)) as z:
        assert z.read("archivos/Oferta.pdf") == content
        assert json.loads(z.read("indice_y_verificaciones.json"))["files"][0]["sha256"] == sha256(content).hexdigest()


@pytest.mark.parametrize("change", [
    {"syntheticCompany": True},
    {"syntheticDemo": True},
    {"officialCheck": {"status": "vigente", "checkedAt": "2026-11-29T10:00:00+00:00", "deadlineAt": "2026-12-01T12:00:00+00:00"}},
    {"officialCheck": {"status": "vigente", "checkedAt": "2026-11-30T11:00:00+00:00", "deadlineAt": "2026-11-30T11:30:00+00:00"}},
    {"documentRequirements": {"status": "missing", "documents": []}},
    {"proposalSections": [{"content": ""}]},
])
def test_missing_or_unreliable_evidence_blocks_ready_check(change):
    draft = real_draft()
    draft.update(change)
    assert not all(ok for _, ok, _ in submission_checks(draft, [("oferta.pdf", b"demo")], True, NOW))
    assert build_submission_bundle(draft, [("oferta.pdf", b"demo")], True, NOW)[1]["status"] == "pendiente"


@pytest.mark.parametrize("files", [
    [("../oferta.pdf", b"demo")], [("a.pdf", b"" )],
    [("A.pdf", b"a"), ("a.PDF", b"b")], [("oferta.exe", b"demo")],
])
def test_rejects_unsafe_or_ambiguous_attachments(files):
    with pytest.raises(ValueError):
        build_submission_bundle(real_draft(), files, True, NOW)


def test_attestation_is_required():
    manifest = build_submission_bundle(real_draft(), [("oferta.pdf", b"demo")], False, NOW)[1]
    assert manifest["status"] == "pendiente"
    assert next(c for c in manifest["checks"] if c["name"] == "Revisión")["passed"] is False
