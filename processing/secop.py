"""Bounded read-only query to the official SECOP II processes dataset."""
from datetime import datetime, timezone
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


RESOURCE = "https://www.datos.gov.co/resource/p6dx-8zbt.json"

class SecopError(RuntimeError):
    pass


def latest_processes(limit=20):
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("El límite debe estar entre 1 y 100")
    params = {"$order": "fecha_de_publicacion_del DESC", "$limit": limit}
    request = Request(RESOURCE + "?" + urlencode(params), headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            rows = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        raise SecopError("No fue posible consultar SECOP. Inténtalo nuevamente.") from exc
    return present_processes(rows, retrieved_at=datetime.now(timezone.utc).isoformat(), filters=params)


def present_processes(rows, *, retrieved_at, filters):
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise SecopError("La fuente SECOP devolvió una respuesta inesperada")
    items = []
    for row in rows:
        url = row.get("urlproceso")
        if isinstance(url, dict):
            url = url.get("url")
        items.append({"processId": row.get("id_del_proceso"), "title": row.get("nombre_del_procedimiento"),
                      "entity": row.get("entidad"), "budgetCop": row.get("precio_base"),
                      "publishedAt": row.get("fecha_de_publicacion_del"), "sourceStatus": row.get("estado_del_procedimiento"),
                      "status": "desconocido", "sourceUrl": url, "raw": row})
    return {"items": items, "retrievedAt": retrieved_at, "source": RESOURCE, "filters": filters,
            "warning": "La fecha de cierre y la vigencia deben verificarse en la fuente oficial."}
