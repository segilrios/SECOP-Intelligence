"""Persist bounded, tool-produced evidence for a single chat request."""

from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb


def store_evidence(database_url, session_id, request_id, tool, source, payload):
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO secop.evidence
                   (evidence_id, request_id, owner_session, tool, source, retrieved_at, payload)
                   VALUES (%s, %s, %s, %s, %s, now(), %s)""",
                (uuid4(), request_id, session_id, tool, source, Jsonb(payload)),
            )


def read_evidence(database_url, session_id, request_id):
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT evidence_id, tool, source, retrieved_at, payload
                   FROM secop.evidence WHERE request_id = %s AND owner_session = %s
                   ORDER BY retrieved_at, evidence_id""",
                (request_id, session_id),
            )
            return [{"evidenceId": str(row[0]), "tool": row[1], "source": row[2],
                     "retrievedAt": row[3].isoformat(), "raw": row[4]}
                    for row in cursor.fetchall()]
