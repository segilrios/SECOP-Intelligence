"""Small, cached SECOP aggregate queries for time-bounded contract comparables."""
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


PROCESS_DATASET = "p6dx-8zbt"
CONTRACT_DATASET = "jbjy-vk9h"
_CACHE_TTL_SECONDS = 24 * 60 * 60
_STALE_CACHE_SECONDS = 24 * 60 * 60
_REQUEST_INTERVAL_SECONDS = 4.0
_RATE_LOCK = threading.Lock()
_LAST_REQUEST_AT = 0.0
_CODE = re.compile(r"^\d{8}$")


class ComparableSourceError(RuntimeError):
    pass


def _previous_period(end: date, months: int) -> date:
    month_index = end.year * 12 + end.month - 1 - months
    year, month0 = divmod(month_index, 12)
    month = month0 + 1
    day = min(end.day, [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
                        else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return date(year, month, day)


def _quote(value: str) -> str:
    if not isinstance(value, str) or len(value) > 160 or any(ord(char) < 32 for char in value):
        raise ValueError("Filtro SECOP inválido")
    return "'" + value.replace("'", "''") + "'"


def _cache_directory(directory: Path | None) -> Path:
    if directory is not None:
        return directory
    explicit = os.environ.get("SECOP_COMPARABLE_CACHE_DIR")
    if explicit:
        return Path(explicit)
    return Path(os.environ.get("TMPDIR", "/tmp")) / "secop-comparable-cache"


def _safe_read(path: Path):
    if path.is_symlink():
        return None
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                return None
            if os.fstat(handle.fileno()).st_size > 128 * 1024:
                return None
            return json.load(handle)
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def _safe_write(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink() or path.is_symlink():
        return
    content = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    temporary = path.with_name(path.name + "." + str(uuid4()) + ".part")
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _rate_limit():
    global _LAST_REQUEST_AT
    with _RATE_LOCK:
        remaining = _REQUEST_INTERVAL_SECONDS - (time.monotonic() - _LAST_REQUEST_AT)
        if _LAST_REQUEST_AT and remaining > 0:
            time.sleep(remaining)
        _LAST_REQUEST_AT = time.monotonic()


def respect_min_gap_after(timestamp: str, seconds: float = _REQUEST_INTERVAL_SECONDS):
    """Honor a request made immediately before this service was invoked by n8n."""
    try:
        parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds()
    except (TypeError, ValueError, OverflowError):
        return
    delay = max(0.0, seconds - age)
    if delay:
        time.sleep(delay)


def _request_json(url: str):
    last_error = None
    for attempt in range(5):
        _rate_limit()
        try:
            request = Request(url, headers={"Accept": "application/json",
                                            "User-Agent": "SECOP-Intelligence/1.0 (public aggregate query)"})
            with urlopen(request, timeout=30) as response:
                result = json.load(response)
            if not isinstance(result, list) or any(not isinstance(row, dict) for row in result):
                raise ComparableSourceError("SECOP devolvió un agregado inesperado")
            return result
        except HTTPError as error:
            if error.code != 429 and not 500 <= error.code < 600:
                raise ComparableSourceError("SECOP rechazó la consulta agregada (HTTP %s)" % error.code) from error
            retry_after = error.headers.get("Retry-After", "") if error.headers else ""
            try:
                delay = max(0.0, float(retry_after))
            except ValueError:
                try:
                    retry_time = parsedate_to_datetime(retry_after)
                    delay = max(0.0, (retry_time - datetime.now(timezone.utc)).total_seconds())
                except (TypeError, ValueError, OverflowError):
                    delay = 0.0
            last_error = error
        except (URLError, TimeoutError, OSError, ValueError) as error:
            delay = 0.0
            last_error = error
        if attempt == 4:
            break
        time.sleep(max(delay, float(2 ** attempt)))
    raise ComparableSourceError("SECOP no respondió tras los reintentos") from last_error


def _url(dataset: str, params: dict) -> str:
    return "https://www.datos.gov.co/resource/" + dataset + ".json?" + urlencode(params)


def _number(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    return max(number, 0)


def _aggregate_query(dataset: str, params: dict, *, fetch_json=None):
    fetch_json = fetch_json or _request_json
    return fetch_json(_url(dataset, params))


def _fetch_comparables(code: str, contract_type: str | None, start: date, end: date, *, fetch_json=None):
    start_text, end_text = start.isoformat(), end.isoformat()
    process_filter = "fecha_de_publicacion_del >= %s AND fecha_de_publicacion_del < %s AND codigo_principal_de_categoria = %s" % (
        _quote(start_text + "T00:00:00"), _quote(end_text + "T00:00:00"), _quote("V1." + code))
    if contract_type:
        process_filter += " AND tipo_de_contrato = " + _quote(contract_type)
    process_params = {
        "$select": "adjudicado,count(distinct id_del_proceso) as process_count",
        "$where": process_filter,
        "$group": "adjudicado", "$limit": 20,
    }
    contract_filter = "fecha_de_firma >= %s AND fecha_de_firma < %s AND codigo_de_categoria_principal = %s" % (
        _quote(start_text + "T00:00:00"), _quote(end_text + "T00:00:00"), _quote("V1." + code))
    if contract_type:
        contract_filter += " AND tipo_de_contrato = " + _quote(contract_type)
    contract_params = {
        "$select": "tipo_de_contrato,count(*) as contract_count,avg(valor_del_contrato) as mean_cop,"
                   "median(valor_del_contrato) as median_cop,min(valor_del_contrato) as min_cop,"
                   "max(valor_del_contrato) as max_cop",
        "$where": contract_filter,
        "$group": "tipo_de_contrato", "$order": "contract_count DESC", "$limit": 50,
    }
    supplier_params = {
        "$select": "proveedor_adjudicado,count(*) as contract_count,"
                   "median(valor_del_contrato) as median_cop,sum(valor_del_contrato) as total_cop",
        "$where": contract_filter + " AND proveedor_adjudicado IS NOT NULL AND proveedor_adjudicado != ''",
        "$group": "proveedor_adjudicado", "$order": "contract_count DESC", "$limit": 10,
    }
    month_expression = "date_trunc_ym(fecha_de_firma)"
    monthly_params = {
        "$select": f"{month_expression} as period_month,count(*) as contract_count,"
                   "median(valor_del_contrato) as median_cop,sum(valor_del_contrato) as total_cop",
        "$where": contract_filter,
        "$group": month_expression, "$order": "period_month ASC", "$limit": 50,
    }
    try:
        process_rows = _aggregate_query(PROCESS_DATASET, process_params, fetch_json=fetch_json)
    except ComparableSourceError as exc:
        if contract_type:
            raise ComparableSourceError("No se pudo aplicar tipo_de_contrato a la cohorte de procesos: " + str(exc)) from exc
        raise
    contract_rows = _aggregate_query(CONTRACT_DATASET, contract_params, fetch_json=fetch_json)
    supplier_rows = _aggregate_query(CONTRACT_DATASET, supplier_params, fetch_json=fetch_json)
    monthly_rows = _aggregate_query(CONTRACT_DATASET, monthly_params, fetch_json=fetch_json)
    labeled = 0
    awarded = 0
    labels = []
    for row in process_rows:
        label = str(row.get("adjudicado") or "desconocido").strip()
        count = _number(row.get("process_count"))
        labels.append({"adjudicado": label, "uniqueProcesses": count})
        if label.casefold() in {"si", "sí", "no"}:
            labeled += count
        if label.casefold() in {"si", "sí"}:
            awarded += count
    contracts = [{"contractType": row.get("tipo_de_contrato"),
                  "count": _number(row.get("contract_count")),
                  "meanCop": row.get("mean_cop"), "medianCop": row.get("median_cop"),
                  "minCop": row.get("min_cop"), "maxCop": row.get("max_cop")}
                 for row in contract_rows]
    source_url = "https://www.datos.gov.co/resource/" + CONTRACT_DATASET + ".json"
    suppliers = [{"supplierName": str(row.get("proveedor_adjudicado") or "").strip()[:240],
                  "contractCount": _number(row.get("contract_count")),
                  "medianCop": row.get("median_cop"), "totalCop": row.get("total_cop")}
                 for row in supplier_rows if str(row.get("proveedor_adjudicado") or "").strip()]
    monthly = [{"month": str(row.get("period_month") or "")[:10],
                "contractCount": _number(row.get("contract_count")),
                "medianCop": row.get("median_cop"), "totalCop": row.get("total_cop")}
               for row in monthly_rows if row.get("period_month")]
    return {
        "status": "ok",
        "period": {"startInclusive": start_text, "endExclusive": end_text},
        "filters": {"unspsc": "V1." + code, "contractType": contract_type},
        "processes": {"dataset": PROCESS_DATASET, "source": "https://www.datos.gov.co/resource/" + PROCESS_DATASET + ".json",
                      "labelField": "adjudicado", "labels": labels,
                      "uniqueProcessesWithLabel": labeled,
                      "descriptiveAdjudicationShare": (round(awarded / labeled, 4) if labeled else None),
                      "warning": ("No se encontraron filas con este UNSPSC, tipo y período; verifique los valores de SECOP."
                                  if contract_type and not process_rows else None),
                      "shareIsNotCompanyWinProbability": True},
        "contracts": {"dataset": CONTRACT_DATASET, "source": source_url,
                      "aggregateRows": contracts, "rawRecordsPersisted": False,
                      "topAwardedSuppliers": {"field": "proveedor_adjudicado", "source": source_url,
                          "dataset": CONTRACT_DATASET, "period": {"startInclusive": start_text, "endExclusive": end_text},
                          "filters": {"unspsc": "V1." + code, "contractType": contract_type},
                          "aggregateRows": suppliers, "limit": 10,
                          "excludedFields": ["documento_proveedor"], "rawRecordsPersisted": False},
                      "monthlyAwards": {"dateField": "fecha_de_firma", "grouping": "date_trunc_ym(fecha_de_firma)",
                          "source": source_url, "dataset": CONTRACT_DATASET,
                          "period": {"startInclusive": start_text, "endExclusive": end_text},
                          "filters": {"unspsc": "V1." + code, "contractType": contract_type},
                          "aggregateRows": monthly, "rawRecordsPersisted": False}},
        "prediction": {"probability": None,
                       "reason": "Las fuentes públicas no contienen ofertas individuales ni resultados vinculados a esta empresa, y no hay un modelo temporal validado.",
                       "availableLabel": "adjudicación del proceso, no adjudicación a la empresa"},
        "retrievedAt": datetime.now(timezone.utc).isoformat(),
    }


def query_comparables(opportunity: dict, *, cache_dir: Path | None = None, today: date | None = None,
                      period_months: int = 36, fetch_json=None) -> dict:
    """Return aggregate comparables for one UNSPSC and a bounded date window.

    Four aggregate SoQL responses are requested, including the top ten public
    awarded supplier names and monthly totals. Supplier document IDs and raw
    contract rows are never requested or retained. The cache holds summaries
    for at most one day.
    """
    if not isinstance(opportunity, dict) or period_months != 36:
        raise ValueError("Se requieren filtros de oportunidad y una ventana fija de 36 meses")
    raw = opportunity.get("raw") if isinstance(opportunity.get("raw"), dict) else {}
    code = re.sub(r"^V1\.", "", str(raw.get("codigo_principal_de_categoria") or ""))
    if not _CODE.fullmatch(code):
        return {"status": "unavailable", "reason": "La oportunidad no contiene un código UNSPSC exacto.",
                "prediction": {"probability": None, "reason": "Sin código para formar una cohorte comparable."}}
    contract_type = str(raw.get("tipo_de_contrato") or "").strip() or None
    if contract_type and (len(contract_type) > 160 or any(ord(char) < 32 for char in contract_type)):
        contract_type = None
    today = today or date.today()
    start = _previous_period(today, period_months)
    key_object = {"code": code, "type": contract_type, "start": start.isoformat(), "end": today.isoformat(),
                  "processDataset": PROCESS_DATASET, "contractDataset": CONTRACT_DATASET, "schema": 3}
    key = sha256(json.dumps(key_object, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    directory = _cache_directory(cache_dir)
    cache_path = directory / (key + ".json")
    cached = _safe_read(cache_path)
    if isinstance(cached, dict) and cached.get("key") == key and isinstance(cached.get("storedAtEpoch"), (int, float)):
        age = max(0, time.time() - cached["storedAtEpoch"])
        if age <= _CACHE_TTL_SECONDS and isinstance(cached.get("result"), dict):
            return {**cached["result"], "cache": {"hit": True, "ageSeconds": int(age)}}
    try:
        result = _fetch_comparables(code, contract_type, start, today, fetch_json=fetch_json)
    except ComparableSourceError as exc:
        if isinstance(cached, dict) and cached.get("key") == key and isinstance(cached.get("storedAtEpoch"), (int, float)) \
                and 0 <= time.time() - cached["storedAtEpoch"] <= _STALE_CACHE_SECONDS \
                and isinstance(cached.get("result"), dict):
            age = int(time.time() - cached["storedAtEpoch"])
            return {**cached["result"], "cache": {"hit": True, "stale": True, "ageSeconds": age},
                    "warning": "SECOP no respondió; se muestra un resumen agregado en caché y fechado."}
        return {"status": "source_unavailable", "period": {"startInclusive": start.isoformat(),
                "endExclusive": today.isoformat()}, "filters": key_object, "warning": str(exc),
                "prediction": {"probability": None, "reason": "La consulta pública no respondió y no hay un agregado reciente en caché."}}
    try:
        _safe_write(cache_path, {"key": key, "storedAtEpoch": time.time(), "result": result})
    except OSError:
        pass
    return {**result, "cache": {"hit": False, "stale": False}}
