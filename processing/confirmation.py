"""Database adapter for an explicitly authenticated approval service.

The caller must bind the session ID to an authenticated identity before calling.
This module is not exposed by the HTTP processing service.
"""
from uuid import UUID

import psycopg


def confirm_proposal(database_url: str, *, session_id: UUID, action_id: UUID, proposal_id: UUID,
                     version: int, content_hash: str, confirmed: bool, idempotency_key: UUID) -> dict:
    if confirmed is not True:
        raise ValueError("La confirmación explícita es obligatoria")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ValueError("La versión no es válida")
    if not isinstance(content_hash, str) or len(content_hash) != 64 or any(character not in "0123456789abcdef" for character in content_hash):
        raise ValueError("El hash no es válido")
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT secop.confirm_proposal(%s, %s, %s, %s, %s, %s, %s)""",
                           (session_id, action_id, proposal_id, version, content_hash, confirmed, idempotency_key))
            result = cursor.fetchone()
            if not result or not isinstance(result[0], dict):
                raise ValueError("La base de datos no devolvió un recibo")
            return result[0]
