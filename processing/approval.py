"""Authenticate a local reviewer and prepare an explicitly confirmed registration."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from processing.drafts import partial_draft
from processing.secop import present_processes


class ApprovalError(ValueError):
    pass


def credential_version(encoded):
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def verify_password(password, encoded):
    try:
        algorithm, iterations, salt, expected = encoded.split(":")
        iterations = int(iterations)
        if algorithm != "pbkdf2_sha256" or not 300_000 <= iterations <= 2_000_000:
            return False
        derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations)
        return hmac.compare_digest(derived.hex(), expected)
    except (ValueError, TypeError):
        return False


def login(database_url, encoded_password, session_id, password):
    if not encoded_password:
        raise ApprovalError("El aprobador local no está configurado")
    valid = verify_password(password, encoded_password)
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT failures, blocked_until FROM secop.approval_login_guard WHERE identity = 'local' FOR UPDATE")
            failures, blocked_until = cursor.fetchone()
            now = datetime.now(timezone.utc)
            if blocked_until is not None and blocked_until > now:
                return None
            if not valid:
                failures += 1
                blocked_until = now + timedelta(seconds=60) if failures >= 5 else None
                cursor.execute("UPDATE secop.approval_login_guard SET failures = %s, blocked_until = %s WHERE identity = 'local'",
                               (0 if blocked_until else failures, blocked_until))
                return None
            cursor.execute("UPDATE secop.approval_login_guard SET failures = 0, blocked_until = NULL WHERE identity = 'local'")
            token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
            expires_at = now + timedelta(hours=1)
            cursor.execute("""INSERT INTO secop.approval_session(session_id, token_hash, credential_version, expires_at)
                VALUES (%s, %s, %s, %s) ON CONFLICT(session_id) DO UPDATE SET
                token_hash = EXCLUDED.token_hash, credential_version = EXCLUDED.credential_version,
                expires_at = EXCLUDED.expires_at""",
                (session_id, token_hash, credential_version(encoded_password), expires_at))
    return {"token": token, "expiresAt": expires_at.isoformat(), "reviewer": "aprobador local"}


def validate_session(cursor, session_id, token, encoded_password):
    if not isinstance(token, str) or not 32 <= len(token) <= 100 or not token.isascii():
        raise ApprovalError("La sesión de aprobación no es válida")
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    cursor.execute("""SELECT 1 FROM secop.approval_session WHERE session_id = %s AND token_hash = %s
        AND credential_version = %s AND expires_at > now() FOR SHARE""",
        (session_id, token_hash, credential_version(encoded_password)))
    if cursor.fetchone() is None:
        raise ApprovalError("La sesión de aprobación venció o no es válida")


def check_registration_access(database_url, encoded_password, session_id, token, process_id):
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            validate_session(cursor, session_id, token, encoded_password)
            cursor.execute("""SELECT EXISTS(SELECT 1 FROM secop.secop_process
                WHERE process_id = %s AND retrieved_at >= now() - interval '30 seconds')""", (process_id,))
            return {"authenticated": True, "processStored": cursor.fetchone()[0]}


def list_registrations(database_url, encoded_password, session_id, token, limit=30):
    """List records for the single local approver after authenticating this session."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ApprovalError("El límite de registros no es válido")
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            validate_session(cursor, session_id, token, encoded_password)
            cursor.execute("""SELECT receipt_id, proposal_id, version, snapshot, persisted_at
                FROM secop.approved_proposal ORDER BY persisted_at DESC, receipt_id DESC LIMIT %s""", (limit,))
            return [{"receiptId": str(row[0]), "proposalId": str(row[1]), "version": row[2],
                     "draft": row[3], "persistedAt": row[4].isoformat()} for row in cursor.fetchall()]


def logout(database_url, session_id, token):
    if not isinstance(token, str) or not 32 <= len(token) <= 100 or not token.isascii():
        raise ApprovalError("La sesión de aprobación no es válida")
    token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM secop.approval_session WHERE session_id = %s AND token_hash = %s RETURNING session_id",
                           (session_id, token_hash))
            if cursor.fetchone() is None:
                raise ApprovalError("La sesión de aprobación no es válida")
    return {"signedOut": True}


def prepare_registration(database_url, encoded_password, session_id, token, prepare_id, process_id, company):
    """Prepare one immutable partial draft against the synchronized source versions."""
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            validate_session(cursor, session_id, token, encoded_password)
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("secop-company-snapshot",))
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("secop-ingest-p6dx-8zbt",))
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("secop-document:" + process_id,))
            cursor.execute("SELECT raw, retrieved_at FROM secop.secop_process WHERE process_id = %s", (process_id,))
            process = cursor.fetchone()
            if process is None:
                raise ApprovalError("El proceso aún no está sincronizado en la base de datos")
            cursor.execute("""SELECT version FROM secop.company_snapshot WHERE sha256 = %s AND mapping_hash = %s
                AND status = 'valid'""", (company["sha256"], company["mappingHash"]))
            snapshot = cursor.fetchone()
            if snapshot is None:
                raise ApprovalError("La versión empresarial aún no está sincronizada")
            cursor.execute("SELECT sha256 FROM secop.source_document WHERE process_id = %s ORDER BY version DESC LIMIT 1", (process_id,))
            document = cursor.fetchone()
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("secop-prepare:" + str(prepare_id),))
            cursor.execute("SELECT owner_session, process_id, status, content_hash, content FROM secop.proposal_draft WHERE proposal_id = %s AND version = 1", (prepare_id,))
            existing = cursor.fetchone()
            if existing:
                if existing[0] != session_id or existing[1] != process_id or existing[2] not in ("ready_review", "approved"):
                    raise ApprovalError("El borrador fue sustituido o no corresponde a esta sesión")
                draft, content_hash = existing[4], existing[3]
            else:
                source = present_processes([process[0]], retrieved_at=process[1].isoformat(), filters={"processId": process_id})
                draft = partial_draft(source["items"][0], company, source)
                draft["draftId"] = str(prepare_id)
                draft["limitations"] = ["Registro de borrador parcial; no acredita habilitación ni presentación de oferta",
                                        "No se ha evaluado la viabilidad técnica, legal ni financiera"]
                draft["documentSha256"] = document[0] if document else None
                data = Jsonb(draft)
                cursor.execute("""INSERT INTO secop.proposal_draft(proposal_id, version, process_id, owner_session,
                    company_version, document_version, status, content_hash, content)
                    VALUES (%s, 1, %s, %s, %s, %s, 'ready_review',
                    encode(public.digest(convert_to(%s::jsonb::text, 'UTF8'), 'sha256'), 'hex'), %s)
                    RETURNING content_hash""", (prepare_id, process_id, session_id, snapshot[0],
                                                  document[0] if document else None, data, data))
                content_hash = cursor.fetchone()[0]
            cursor.execute("""SELECT action_id, expires_at FROM secop.pending_action
                WHERE session_id = %s AND proposal_id = %s AND version = 1
                AND (status = 'consumed' OR (status = 'pending' AND expires_at > now()))
                ORDER BY created_at DESC LIMIT 1""", (session_id, prepare_id))
            action = cursor.fetchone()
            if action is None:
                action = (uuid4(), datetime.now(timezone.utc) + timedelta(minutes=15))
                cursor.execute("""INSERT INTO secop.pending_action(action_id, session_id, proposal_id, version,
                    content_hash, action_type, status, expires_at)
                    VALUES (%s, %s, %s, 1, %s, 'approve_proposal', 'pending', %s)""",
                    (action[0], session_id, prepare_id, content_hash, action[1]))
    return {"draft": draft, "actionId": str(action[0]), "proposalId": str(prepare_id), "version": 1,
            "contentHash": content_hash, "idempotencyKey": str(prepare_id), "expiresAt": action[1].isoformat()}


def confirm_registration(database_url, encoded_password, session_id, token, action_id, proposal_id,
                         version, content_hash, confirmed, idempotency_key, *, read_company=None):
    if confirmed is not True:
        raise ApprovalError("La confirmación explícita es obligatoria")
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            validate_session(cursor, session_id, token, encoded_password)
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("secop-company-snapshot",))
            cursor.execute("SELECT status FROM secop.pending_action WHERE action_id = %s", (action_id,))
            action = cursor.fetchone()
            cursor.execute("SELECT secop.confirm_proposal(%s, %s, %s, %s, %s, %s, %s)",
                           (session_id, action_id, proposal_id, version, content_hash, confirmed, idempotency_key))
            receipt = cursor.fetchone()
            if not receipt or not isinstance(receipt[0], dict):
                raise ApprovalError("No se obtuvo un recibo de confirmación")
            if read_company is not None and action and action[0] == "pending":
                cursor.execute("SELECT content FROM secop.proposal_draft WHERE proposal_id = %s AND version = %s",
                               (proposal_id, version))
                draft = cursor.fetchone()[0]
                current = read_company()
                if (draft.get("companyVersion"), draft.get("companyMappingHash")) != (current["sha256"], current["mappingHash"]):
                    raise ApprovalError("La información empresarial cambió; prepara una nueva revisión")
            return receipt[0]
