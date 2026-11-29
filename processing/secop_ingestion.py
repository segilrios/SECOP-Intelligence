"""Transactional import of hash-verified SECOP page manifests into PostgreSQL."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from processing.secop_mapping import normalize_contract, normalize_process


DATASETS = {
    "p6dx-8zbt": ("secop_process", "process_id", normalize_process),
    "jbjy-vk9h": ("secop_contract", "contract_id", normalize_contract),
}


def read_manifest(directory: Path, name: str):
    if directory.is_symlink() or not directory.is_dir() or Path(name).name != name or not name.endswith(".manifest.json"):
        raise ValueError("Ruta del manifiesto inválida")
    path = directory / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("Manifiesto no disponible")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        dataset = manifest["dataset"]
        raw_name = manifest["file"]
        if dataset not in DATASETS or not isinstance(raw_name, str) or Path(raw_name).name != raw_name or not raw_name.endswith(".json"):
            raise ValueError("Manifiesto inválido")
        if manifest.get("coverage") != "full":
            raise ValueError("La cobertura del lote no garantiza registros completos")
        if manifest["source"] != f"https://www.datos.gov.co/resource/{dataset}.json":
            raise ValueError("Fuente de manifiesto inválida")
        raw_path = directory / raw_name
        if raw_path.is_symlink() or not raw_path.is_file():
            raise ValueError("Lote no disponible")
        raw_bytes = raw_path.read_bytes()
        if sha256(raw_bytes).hexdigest() != manifest["sha256"]:
            raise ValueError("El hash del lote no coincide")
        payload = json.loads(raw_bytes)
        if isinstance(payload, dict) and isinstance(payload.get("items"), list):
            if any(not isinstance(item, dict) or not isinstance(item.get("raw"), dict) for item in payload["items"]):
                raise ValueError("La muestra no contiene registros originales")
            records = [item["raw"] for item in payload["items"]]
        else:
            records = payload
        if (not isinstance(records, list) or not isinstance(manifest["count"], int) or isinstance(manifest["count"], bool)
                or not 0 <= manifest["count"] <= 500 or len(records) != manifest["count"]
                or any(not isinstance(item, dict) for item in records)):
            raise ValueError("El número o formato de registros no coincide")
        retrieved = datetime.fromisoformat(manifest["retrievedAt"].replace("Z", "+00:00"))
        if retrieved.tzinfo is None:
            raise ValueError("La fecha de descarga requiere zona horaria")
    except (KeyError, TypeError, json.JSONDecodeError, OSError):
        raise ValueError("Manifiesto o lote inválido") from None
    return manifest, records, retrieved


def ingest_manifest(database_url: str, directory: Path, name: str):
    """Import one page transactionally; this function has no network endpoint."""
    manifest, records, retrieved = read_manifest(directory, name)
    dataset = manifest["dataset"]
    table, primary_key, normalize = DATASETS[dataset]
    normalized = []
    ids = set()
    for raw in records:
        row = normalize(raw)
        identifier = row[primary_key]
        if identifier in ids:
            raise ValueError("El lote contiene identificadores duplicados")
        ids.add(identifier)
        normalized.append((row, raw))
    batch_id = uuid4()
    changed = []
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"secop-ingest-{dataset}",))
            cursor.execute("""INSERT INTO secop.ingestion_batch
                (batch_id, dataset, source_path, sha256, status, manifest)
                VALUES (%s, %s, %s, %s, 'running', %s)
                ON CONFLICT (dataset, sha256) DO NOTHING RETURNING batch_id""",
                (batch_id, dataset, name, manifest["sha256"], Jsonb(manifest)))
            if cursor.fetchone() is None:
                cursor.execute("SELECT status FROM secop.ingestion_batch WHERE dataset = %s AND sha256 = %s",
                               (dataset, manifest["sha256"]))
                previous = cursor.fetchone()
                if not previous or previous[0] != "succeeded":
                    raise ValueError("El lote ya existe con estado incompleto")
                return {"duplicate": True, "sha256": manifest["sha256"], "changed": 0}
            for row, raw in normalized:
                values = {**row, "batch_id": batch_id, "raw": Jsonb(raw), "retrieved_at": retrieved}
                columns = list(values)
                updates = [column for column in columns if column != primary_key]
                statement = sql.SQL("""INSERT INTO secop.{table} ({columns}) VALUES ({values})
                    ON CONFLICT ({key}) DO UPDATE SET {updates}
                    WHERE EXCLUDED.retrieved_at >= {table}.retrieved_at
                      AND EXCLUDED.raw IS DISTINCT FROM {table}.raw
                    RETURNING {key}""").format(
                    table=sql.Identifier(table), key=sql.Identifier(primary_key),
                    columns=sql.SQL(", ").join(map(sql.Identifier, columns)),
                    values=sql.SQL(", ").join(sql.Placeholder() for _ in columns),
                    updates=sql.SQL(", ").join(sql.SQL("{} = EXCLUDED.{}").format(sql.Identifier(column), sql.Identifier(column)) for column in updates))
                cursor.execute(statement, tuple(values[column] for column in columns))
                if cursor.fetchone() is not None:
                    changed.append(row[primary_key])
            if dataset == "p6dx-8zbt" and changed:
                cursor.execute("""UPDATE secop.proposal_draft SET status = 'stale'
                    WHERE process_id = ANY(%s) AND status IN ('partial', 'ready_review')""", (changed,))
                cursor.execute("""UPDATE secop.pending_action SET status = 'invalidated'
                    WHERE status = 'pending' AND EXISTS (
                        SELECT 1 FROM secop.proposal_draft p WHERE p.proposal_id = pending_action.proposal_id
                        AND p.version = pending_action.version AND p.status = 'stale')""")
            cursor.execute("UPDATE secop.ingestion_batch SET status = 'succeeded', completed_at = now() WHERE batch_id = %s", (batch_id,))
    return {"duplicate": False, "batchId": str(batch_id), "sha256": manifest["sha256"], "changed": len(changed)}
