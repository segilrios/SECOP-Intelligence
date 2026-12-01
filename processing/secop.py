"""Bounded read-only query to the official SECOP II processes dataset."""
from datetime import datetime, timezone
import json
import re
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


RESOURCE = "https://www.datos.gov.co/resource/p6dx-8zbt.json"
PROCESS_FIELDS = (
    "id_del_proceso,referencia_del_proceso,entidad,departamento_entidad,ciudad_entidad,"
    "nombre_del_procedimiento,descripci_n_del_procedimiento,fase,fecha_de_publicacion_del,"
    "fecha_de_ultima_publicaci,fecha_de_recepcion_de,fecha_de_apertura_de_respuesta,"
    "fecha_de_apertura_efectiva,precio_base,modalidad_de_contratacion,tipo_de_contrato,"
    "codigo_principal_de_categoria,estado_del_procedimiento,urlproceso,adjudicado,"
    "fecha_adjudicacion,valor_total_adjudicacion,conteo_de_respuestas_a_ofertas,"
    "proveedores_unicos_con,numero_de_lotes"
)

_CODE = re.compile(r"(?<!\d)(\d{8})(?!\d)")
_DEPARTMENT = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 .,'-]+$")


class SecopError(RuntimeError):
    pass


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def extract_company_unspsc_codes(company_data: dict | None, limit: int = 30) -> list[str]:
    """Extract unique 8-digit UNSPSC codes declared in company profile and experience."""
    if not isinstance(company_data, dict):
        return []
    codes: list[str] = []
    seen: set[str] = set()
    for section in ("perfil", "experiencia"):
        rows = company_data.get(section)
        if not isinstance(rows, list):
            continue
        for row in rows:
            data = row.get("data") if isinstance(row, dict) else None
            if not isinstance(data, dict):
                continue
            for field in ("codigos_unspsc", "codigo_unspsc"):
                value = data.get(field)
                if value is None:
                    continue
                for code in _CODE.findall(str(value)):
                    if code not in seen:
                        seen.add(code)
                        codes.append(code)
                        if len(codes) >= limit:
                            return codes
    return codes


def latest_processes(limit=20):
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("El límite debe estar entre 1 y 100")
    params = {
        "$select": PROCESS_FIELDS,
        "$where": "fecha_de_publicacion_del IS NOT NULL",
        "$order": "fecha_de_publicacion_del DESC",
        "$limit": limit,
    }
    request = Request(RESOURCE + "?" + urlencode(params), headers={"Accept": "application/json"})
    try:
        from processing.comparables import _rate_limit
        _rate_limit()
        with urlopen(request, timeout=20) as response:
            rows = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        raise SecopError("No fue posible consultar SECOP. Inténtalo nuevamente.") from exc
    return present_processes(rows, retrieved_at=datetime.now(timezone.utc).isoformat(), filters=params)


def search_processes(*, limit=50, unspsc_codes=None, query=None, department=None,
                     only_published=True, only_vigente=False, now=None):
    """Query SECOP II processes with validated filters, avoiding NULL-first ordering."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("El límite debe estar entre 1 y 100")
    clauses = ["fecha_de_publicacion_del IS NOT NULL"]
    if only_published:
        clauses.append("estado_del_procedimiento = 'Publicado'")
    if only_vigente:
        from zoneinfo import ZoneInfo
        bogota = ZoneInfo("America/Bogota")
        current = (now or datetime.now(bogota)).astimezone(bogota)
        clauses.append("fecha_de_recepcion_de > " + _quote(current.strftime("%Y-%m-%dT%H:%M:%S")))
    if unspsc_codes:
        valid_codes = []
        seen = set()
        for raw_code in unspsc_codes:
            code = re.sub(r"^V1\.", "", str(raw_code or "").strip())
            if not re.fullmatch(r"\d{8}", code):
                raise ValueError("El código UNSPSC debe tener 8 dígitos")
            if code not in seen:
                seen.add(code)
                valid_codes.append("'V1." + code + "'")
                if len(valid_codes) >= 30:
                    break
        if valid_codes:
            clauses.append("codigo_principal_de_categoria in (" + ",".join(valid_codes) + ")")
    if department is not None and str(department).strip():
        dept = re.sub(r"\s+", " ", str(department).strip())
        if len(dept) > 80 or not _DEPARTMENT.fullmatch(dept):
            raise ValueError("El departamento contiene caracteres no admitidos")
        escaped_dept = dept.replace("'", "''").replace("%", "").replace("_", "")
        if escaped_dept:
            clauses.append("upper(departamento_entidad) like upper('%" + escaped_dept + "%')")
    params = {
        "$select": PROCESS_FIELDS,
        "$where": " AND ".join(clauses),
        "$order": "fecha_de_publicacion_del DESC",
        "$limit": limit,
    }
    if query is not None and str(query).strip():
        cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(query)).strip()
        if len(cleaned) > 100:
            raise ValueError("La consulta de búsqueda supera 100 caracteres")
        if cleaned:
            params["$q"] = cleaned
    request = Request(RESOURCE + "?" + urlencode(params), headers={"Accept": "application/json"})
    try:
        from processing.comparables import _rate_limit
        _rate_limit()
        with urlopen(request, timeout=20) as response:
            rows = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        raise SecopError("No fue posible consultar SECOP. Inténtalo nuevamente.") from exc
    return present_processes(rows, retrieved_at=datetime.now(timezone.utc).isoformat(), filters=params)


def process_by_id(process_id):
    """Fetch one current official record by its public process id, without PII fields."""
    if not isinstance(process_id, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", process_id):
        raise ValueError("El identificador del proceso no es válido")
    params = {"$select": PROCESS_FIELDS, "$where": "id_del_proceso = '" + process_id + "'", "$limit": 2}
    request = Request(RESOURCE + "?" + urlencode(params), headers={"Accept": "application/json"})
    try:
        from processing.comparables import _rate_limit
        _rate_limit()
        with urlopen(request, timeout=20) as response:
            rows = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        raise SecopError("No fue posible verificar el proceso en SECOP. Inténtalo nuevamente.") from exc
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise SecopError("SECOP devolvió una respuesta inesperada")
    if not rows:
        return None
    # Keep the latest record if the source has duplicate rows for the process id.
    rows.sort(key=lambda row: str(row.get("fecha_de_ultima_publicaci") or row.get("fecha_de_publicacion_del") or ""),
              reverse=True)
    retrieved_at = datetime.now(timezone.utc).isoformat()
    filters = {"$where": "id_del_proceso = '" + process_id + "'", "$limit": 2}
    return present_processes([rows[0]], retrieved_at=retrieved_at, filters=filters)["items"][0]


def _normalize_status(value):
    normalized = unicodedata.normalize("NFKD", str(value or ""))
    return "".join(char for char in normalized if not unicodedata.combining(char)).casefold().strip()


def _vigency(row, now=None):
    status = _normalize_status(row.get("estado_del_procedimiento"))
    if status == "borrador":
        return "no_publicado"
    terminal = {"cancelado", "desierto", "adjudicado", "seleccionado", "terminado", "liquidado",
                "cerrado", "rechazado", "finalizado"}
    if status in terminal:
        return "cerrado"
    deadline = row.get("fecha_de_recepcion_de")
    if deadline:
        if not row.get("fecha_de_publicacion_del"):
            return "indeterminada"
        try:
            value = datetime.fromisoformat(str(deadline).replace("Z", "+00:00"))
            if value.tzinfo is None:
                from zoneinfo import ZoneInfo
                value = value.replace(tzinfo=ZoneInfo("America/Bogota"))
            current = now or datetime.now(value.tzinfo)
            if current.tzinfo is None:
                current = current.replace(tzinfo=value.tzinfo)
            else:
                current = current.astimezone(value.tzinfo)
            return "plazo_vencido" if value <= current else "vigente"
        except (TypeError, ValueError, OverflowError):
            pass
    if not row.get("fecha_de_publicacion_del"):
        return "indeterminada"
    return "indeterminada"


def present_processes(rows, *, retrieved_at, filters):
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise SecopError("La fuente SECOP devolvió una respuesta inesperada")
    items = []
    for row in rows:
        url = row.get("urlproceso")
        if isinstance(url, dict):
            url = url.get("url")
        vigency = _vigency(row)
        items.append({"processId": row.get("id_del_proceso"), "title": row.get("nombre_del_procedimiento"),
                      "entity": row.get("entidad"), "budgetCop": row.get("precio_base"),
                      "publishedAt": row.get("fecha_de_publicacion_del"), "sourceStatus": row.get("estado_del_procedimiento"),
                      "deadlineAt": row.get("fecha_de_recepcion_de"), "officialPhase": row.get("fase"),
                      "vigency": vigency, "status": "desconocido" if vigency == "indeterminada" else vigency,
                      "sourceUrl": url, "raw": row})
    return {"items": items, "retrievedAt": retrieved_at, "source": RESOURCE, "filters": filters,
            "warning": "Vigencia derivada de estado y fecha oficial de recepción; si faltan, permanece indeterminada."}
