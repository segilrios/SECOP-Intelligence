"""Persist immutable PDFs and invalidate drafts when their source changes."""
from hashlib import sha256
import os
from pathlib import Path
from uuid import uuid4

import psycopg


def register_document(database_url: str, directory: Path, process_id: str, content: bytes) -> dict:
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("La carpeta de documentos no está disponible")
    digest = sha256(content).hexdigest()
    name = f"{digest}.pdf"
    destination = directory / name
    if destination.is_symlink():
        raise ValueError("Destino de documento inválido")
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("secop-document:" + process_id,))
            cursor.execute("SELECT process_id FROM secop.secop_process WHERE process_id = %s", (process_id,))
            if cursor.fetchone() is None:
                raise ValueError("El proceso no existe en la base de datos")
            cursor.execute("SELECT document_id, version FROM secop.source_document WHERE process_id = %s AND sha256 = %s",
                           (process_id, digest))
            existing = cursor.fetchone()
            temporary = directory / f".{uuid4()}.part"
            try:
                if destination.exists():
                    if destination.is_symlink() or not destination.is_file() or sha256(destination.read_bytes()).hexdigest() != digest:
                        raise ValueError("El documento guardado no coincide con su hash")
                else:
                    with temporary.open("xb") as handle:
                        handle.write(content)
                        handle.flush()
                        os.fsync(handle.fileno())
                    os.replace(temporary, destination)
                    directory_fd = os.open(directory, os.O_RDONLY)
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
            finally:
                if temporary.exists():
                    temporary.unlink()
            if existing:
                return {"documentId": str(existing[0]), "version": existing[1], "sha256": digest, "changed": False}
            cursor.execute("SELECT COALESCE(MAX(version), 0) + 1 FROM secop.source_document WHERE process_id = %s", (process_id,))
            version = cursor.fetchone()[0]
            document_id = uuid4()
            cursor.execute("""INSERT INTO secop.source_document
                (document_id, process_id, sha256, file_path, version, status)
                VALUES (%s, %s, %s, %s, %s, 'available')""",
                (document_id, process_id, digest, name, version))
            cursor.execute("""UPDATE secop.proposal_draft SET status = 'stale'
                WHERE process_id = %s AND status IN ('partial', 'ready_review')""", (process_id,))
            cursor.execute("""UPDATE secop.pending_action SET status = 'invalidated'
                WHERE status = 'pending' AND EXISTS
                (SELECT 1 FROM secop.proposal_draft p WHERE p.proposal_id = pending_action.proposal_id
                 AND p.version = pending_action.version AND p.process_id = %s AND p.status = 'stale')""", (process_id,))
    return {"documentId": str(document_id), "version": version, "sha256": digest, "changed": True}
