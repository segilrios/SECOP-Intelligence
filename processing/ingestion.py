"""Transactional company snapshots for a least-privilege PostgreSQL connection."""
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb


def persist_company_snapshot(database_url: str, snapshot: dict, filename: str, *, verify_current=None) -> dict:
    """Save an already validated snapshot and invalidate older draft decisions.

    Validation happens before this function. Any database failure rolls back the
    entire transaction, including invalidations and the new snapshot.
    """
    def ensure_current():
        if verify_current is None:
            return
        current = verify_current()
        if (current["sha256"], current["mappingHash"]) != (snapshot["sha256"], snapshot["mappingHash"]):
            raise ValueError("El archivo o mapeo cambió durante la sincronización")

    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("secop-company-snapshot",))
            ensure_current()
            cur.execute("SELECT version, status FROM secop.company_snapshot WHERE sha256 = %s AND mapping_hash = %s", (snapshot["sha256"], snapshot["mappingHash"]))
            existing = cur.fetchone()
            if existing and existing[1] == "valid":
                return {"version": str(existing[0]), "changed": False, "sha256": snapshot["sha256"], "mappingHash": snapshot["mappingHash"]}
            cur.execute("UPDATE secop.company_snapshot SET status = 'superseded' WHERE status = 'valid'")
            if existing:
                version = existing[0]
                cur.execute("UPDATE secop.company_snapshot SET status = 'valid', imported_at = now() WHERE version = %s", (version,))
            else:
                version = uuid4()
                cur.execute("INSERT INTO secop.company_snapshot(version, sha256, mapping_hash, source_file, status) VALUES (%s, %s, %s, %s, 'valid')",
                            (version, snapshot["sha256"], snapshot["mappingHash"], filename))
                for item in snapshot["inventory"]:
                    cur.execute("""INSERT INTO secop.inventory_item
                        (version, sku, description, unit, qty_available, unit_cost_cop, as_of)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                        (version, item["sku"], item["description"], item["unit"], item["quantity"], item["unitCostCop"], item["asOf"]))
                kinds = {"real": "actual", "proyectado": "projected", "saldo_inicial": "opening_balance"}
                for event in snapshot["cashEvents"]:
                    cur.execute("""INSERT INTO secop.cash_event
                        (version, event_id, event_date, amount_signed_cop, kind, description)
                        VALUES (%s, %s, %s, %s, %s, %s)""",
                        (version, event["id"], event["date"], event["amountCop"], kinds[event["kind"]], event["description"]))
                for section, entries in snapshot.get("companyData", {}).items():
                    for entry in entries:
                        cur.execute("""INSERT INTO secop.company_record (version, section, record_id, payload)
                            VALUES (%s, %s, %s, %s)""", (version, section, entry["id"], Jsonb(entry["data"])))
            cur.execute("UPDATE secop.proposal_draft SET status = 'stale' WHERE status IN ('partial', 'ready_review') AND company_version IS DISTINCT FROM %s", (version,))
            cur.execute("""UPDATE secop.pending_action SET status = 'invalidated'
                WHERE status = 'pending' AND EXISTS (
                    SELECT 1 FROM secop.proposal_draft p
                    WHERE p.proposal_id = pending_action.proposal_id
                    AND p.version = pending_action.version AND p.status = 'stale')""")
            ensure_current()
    return {"version": str(version), "changed": True, "sha256": snapshot["sha256"], "mappingHash": snapshot["mappingHash"]}
