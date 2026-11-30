-- Explicit internal approval only. Grant EXECUTE to a dedicated confirmer role
-- after identity and service authorization are configured. Not exposed to chat.
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE OR REPLACE FUNCTION secop.confirm_proposal(
    p_session uuid, p_action uuid, p_proposal uuid, p_version integer,
    p_hash text, p_confirmed boolean, p_idempotency uuid
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, secop
AS $$
DECLARE
    action_row secop.pending_action%ROWTYPE;
    proposal_row secop.proposal_draft%ROWTYPE;
    receipt_row secop.approved_proposal%ROWTYPE;
    new_receipt uuid;
    source_process text;
BEGIN
    IF p_confirmed IS DISTINCT FROM true OR p_session IS NULL OR p_action IS NULL
       OR p_proposal IS NULL OR p_version IS NULL OR p_hash IS NULL OR p_idempotency IS NULL THEN
        RAISE EXCEPTION 'Solicitud de confirmación incompleta';
    END IF;
    SELECT process_id INTO source_process FROM secop.proposal_draft
        WHERE proposal_id = p_proposal AND version = p_version;
    IF NOT FOUND OR source_process IS NULL THEN
        RAISE EXCEPTION 'Propuesta no disponible';
    END IF;
    -- Use the same locks as company synchronization, SECOP import and document versioning.
    PERFORM pg_advisory_xact_lock(hashtext('secop-company-snapshot'));
    PERFORM pg_advisory_xact_lock(hashtext('secop-ingest-p6dx-8zbt'));
    PERFORM pg_advisory_xact_lock(hashtext('secop-document:' || source_process));
    SELECT * INTO action_row FROM secop.pending_action WHERE action_id = p_action FOR UPDATE;
    IF NOT FOUND OR action_row.session_id <> p_session OR action_row.proposal_id <> p_proposal
       OR action_row.version <> p_version OR action_row.content_hash <> p_hash
       OR action_row.action_type <> 'approve_proposal' THEN
        RAISE EXCEPTION 'Acción inválida';
    END IF;
    SELECT * INTO receipt_row FROM secop.approved_proposal WHERE idempotency_key = p_idempotency;
    IF FOUND THEN
        IF receipt_row.action_id = p_action AND receipt_row.session_id = p_session
           AND receipt_row.proposal_id = p_proposal AND receipt_row.version = p_version
           AND receipt_row.content_hash = p_hash THEN
            RETURN jsonb_build_object('ok', true, 'receiptId', receipt_row.receipt_id,
                'proposalId', p_proposal, 'version', p_version, 'persistedAt', receipt_row.persisted_at);
        END IF;
        RAISE EXCEPTION 'Clave de idempotencia en conflicto';
    END IF;
    IF action_row.status <> 'pending' OR action_row.expires_at <= clock_timestamp() THEN
        RAISE EXCEPTION 'Acción vencida o consumida';
    END IF;
    SELECT * INTO proposal_row FROM secop.proposal_draft
        WHERE proposal_id = p_proposal AND version = p_version FOR UPDATE;
    IF NOT FOUND OR proposal_row.owner_session IS DISTINCT FROM p_session
       OR proposal_row.status <> 'ready_review' OR proposal_row.content_hash <> p_hash
       OR encode(public.digest(convert_to(proposal_row.content::text, 'UTF8'), 'sha256'), 'hex') <> p_hash
       OR NOT EXISTS (SELECT 1 FROM secop.secop_process s WHERE s.process_id = source_process
                       AND s.raw = proposal_row.content #> '{evidence,raw}')
       OR proposal_row.document_version IS DISTINCT FROM
          (SELECT d.sha256 FROM secop.source_document d WHERE d.process_id = source_process ORDER BY d.version DESC LIMIT 1)
       OR EXISTS (SELECT 1 FROM secop.proposal_draft p WHERE p.proposal_id = p_proposal AND p.version > p_version)
       OR (proposal_row.company_version IS NOT NULL AND NOT EXISTS
           (SELECT 1 FROM secop.company_snapshot c WHERE c.version = proposal_row.company_version AND c.status = 'valid')) THEN
        RAISE EXCEPTION 'Propuesta obsoleta o no autorizada';
    END IF;
    -- pgcrypto supplies cryptographic UUIDs in PostgreSQL 16 through gen_random_uuid().
    new_receipt := gen_random_uuid();
    INSERT INTO secop.approved_proposal(receipt_id, action_id, session_id, proposal_id, version,
        idempotency_key, content_hash, snapshot)
    VALUES (new_receipt, p_action, p_session, p_proposal, p_version,
        p_idempotency, p_hash, proposal_row.content) RETURNING * INTO receipt_row;
    UPDATE secop.pending_action SET status = 'consumed' WHERE action_id = p_action;
    UPDATE secop.proposal_draft SET status = 'approved' WHERE proposal_id = p_proposal AND version = p_version;
    RETURN jsonb_build_object('ok', true, 'receiptId', receipt_row.receipt_id,
        'proposalId', p_proposal, 'version', p_version, 'persistedAt', receipt_row.persisted_at);
END;
$$;
REVOKE ALL ON FUNCTION secop.confirm_proposal(uuid, uuid, uuid, integer, text, boolean, uuid) FROM PUBLIC;
