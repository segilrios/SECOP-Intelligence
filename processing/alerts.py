"""Produce traceable opportunity alerts without inferring official eligibility."""
from hashlib import sha256
import json
from uuid import NAMESPACE_URL, uuid5

from processing.drafts import partial_draft


def build_alert_candidates(ranking, company, source, threshold):
    if not 0 <= threshold <= 1:
        raise ValueError("El umbral de afinidad debe estar entre 0 y 1")
    alerts = []
    for item in ranking.get("items", []):
        score = item.get("score")
        process_id = item.get("processId")
        if score is None or score < threshold or not process_id or item.get("vigency") != "vigente":
            continue
        raw_hash = sha256(json.dumps(item.get("raw", {}), ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()
        version_key = sha256(json.dumps({"processId": process_id, "rawHash": raw_hash,
                                         "companyHash": company["sha256"],
                                         "mappingHash": company.get("mappingHash"), "method": ranking.get("method")},
                                        sort_keys=True).encode("utf-8")).hexdigest()
        draft = partial_draft(item, company, source)
        draft["draftId"] = str(uuid5(NAMESPACE_URL, "secop-draft:" + version_key))
        alerts.append({"alertId": str(uuid5(NAMESPACE_URL, "secop-alert:" + version_key)),
                       "processId": process_id, "kind": "affinity", "versionKey": version_key,
                       "title": item.get("title"), "score": score, "draft": draft,
                       "warning": "Posible afinidad con plazo oficial vigente; requisitos y habilitación siguen por verificar."})
    return alerts


def persist_alert_candidates(database_url, alerts, company):
    """Store candidate alerts and partial drafts transactionally for synced data.

    This is an internal worker function; it does not approve drafts or send mail.
    """
    from datetime import datetime
    import psycopg
    from psycopg.types.json import Jsonb

    inserted = 0
    skipped = []
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT version FROM secop.company_snapshot
                WHERE sha256 = %s AND mapping_hash = %s AND status = 'valid' FOR SHARE""",
                (company["sha256"], company["mappingHash"]))
            snapshot = cursor.fetchone()
            if snapshot is None:
                raise ValueError("La versión empresarial todavía no está sincronizada")
            for alert in sorted(alerts, key=lambda value: value["processId"]):
                process_id = alert["processId"]
                cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("secop-radar:" + process_id,))
                cursor.execute("SELECT raw FROM secop.secop_process WHERE process_id = %s FOR SHARE", (process_id,))
                process = cursor.fetchone()
                source_raw = alert["draft"]["evidence"]["raw"]
                if process is None or any(process[0].get(key) != value for key, value in source_raw.items()):
                    skipped.append(process_id)
                    continue
                draft = alert["draft"]
                created_at = datetime.fromisoformat(draft["createdAt"].replace("Z", "+00:00"))
                if created_at.tzinfo is None:
                    raise ValueError("El borrador no tiene una fecha con zona horaria")
                cursor.execute("""SELECT max(created_at) FROM secop.proposal_draft
                    WHERE process_id = %s AND owner_session IS NULL AND status IN ('partial', 'ready_review')""",
                    (process_id,))
                latest = cursor.fetchone()[0]
                if latest is not None and latest > created_at:
                    raise ValueError("La alerta fue reemplazada por una versión más reciente")
                draft_json = Jsonb(draft)
                cursor.execute("""INSERT INTO secop.proposal_draft
                    (proposal_id, version, process_id, owner_session, company_version, document_version,
                     status, content_hash, content, created_at)
                    VALUES (%s, 1, %s, NULL, %s, NULL, 'partial',
                            encode(public.digest(convert_to(%s::jsonb::text, 'UTF8'), 'sha256'), 'hex'), %s, %s)
                    ON CONFLICT (proposal_id, version) DO NOTHING""",
                    (draft["draftId"], process_id, snapshot[0], draft_json, draft_json, created_at))
                cursor.execute("""UPDATE secop.proposal_draft SET status = 'stale'
                    WHERE process_id = %s AND owner_session IS NULL AND proposal_id <> %s
                    AND status IN ('partial', 'ready_review') AND created_at <= %s""", (process_id, draft["draftId"], created_at))
                cursor.execute("""UPDATE secop.pending_action SET status = 'invalidated'
                    WHERE status = 'pending' AND EXISTS (
                        SELECT 1 FROM secop.proposal_draft p WHERE p.proposal_id = pending_action.proposal_id
                        AND p.version = pending_action.version AND p.status = 'stale')""")
                cursor.execute("""INSERT INTO secop.alert(alert_id, process_id, kind, version_key, priority, status, payload)
                    VALUES (%s, %s, 'affinity', %s, 'normal', 'unread', %s)
                    ON CONFLICT (process_id, kind, version_key) DO NOTHING RETURNING alert_id""",
                    (alert["alertId"], process_id, alert["versionKey"], Jsonb(alert)))
                inserted += cursor.fetchone() is not None
    return {"inserted": inserted, "duplicates": len(alerts) - inserted - len(skipped), "skippedProcessIds": skipped}
