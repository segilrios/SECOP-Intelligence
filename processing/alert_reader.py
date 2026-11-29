"""Read the latest system alerts through a dedicated read-only DB role."""
import psycopg


def list_alerts(database_url, limit=50):
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("El límite de alertas debe estar entre 1 y 100")
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT alert_id, process_id, kind, priority, status, payload, created_at
                FROM secop.alert ORDER BY created_at DESC, alert_id DESC LIMIT %s""", (limit,))
            rows = cursor.fetchall()
    return [{"alertId": str(row[0]), "processId": row[1], "kind": row[2], "priority": row[3],
             "status": row[4], "payload": row[5], "createdAt": row[6].isoformat()} for row in rows]
