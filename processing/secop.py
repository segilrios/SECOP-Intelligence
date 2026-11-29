"""Bounded read-only query to the official SECOP II processes dataset."""
from datetime import datetime, timezone
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


RESOURCE = "https://www.datos.gov.co/resource/p6dx-8zbt.json"
COLUMNS = (
    "id_del_proceso", "id_del_portafolio", "referencia_del_proceso", "entidad",
    "nombre_del_procedimiento", "descripci_n_del_procedimiento", "precio_base",
    "fecha_de_publicacion_del", "fecha_de_ultima_publicaci", "estado_del_procedimiento",
    "fase", "departamento_entidad", "modalidad_de_contratacion", "urlproceso",
)


class SecopError(RuntimeError):
    pass


def latest_processes(limit=20):
    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("El límite debe estar entre 1 y 100")
    params = {"$select": ",".join(COLUMNS), "$order": "fecha_de_publicacion_del DESC", "$limit": limit}
    request = Request(RESOURCE + "?" + urlencode(params), headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            rows = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        raise SecopError("No fue posible consultar SECOP. Inténtalo nuevamente.") from exc
    if not isinstance(rows, list):
        raise SecopError("La fuente SECOP devolvió una respuesta inesperada")
    retrieved = datetime.now(timezone.utc).isoformat()
    items = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        url = row.get("urlproceso")
        if isinstance(url, dict):
            url = url.get("url")
        items.append({"processId": row.get("id_del_proceso"), "title": row.get("nombre_del_procedimiento"),
                      "entity": row.get("entidad"), "budgetCop": row.get("precio_base"),
                      "publishedAt": row.get("fecha_de_publicacion_del"), "sourceStatus": row.get("estado_del_procedimiento"),
                      "status": "desconocido", "sourceUrl": url, "raw": row})
    return {"items": items, "retrievedAt": retrieved, "source": RESOURCE, "filters": params,
            "warning": "La fecha de cierre y la vigencia deben verificarse en la fuente oficial."}
