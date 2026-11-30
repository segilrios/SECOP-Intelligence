"""Bounded, resumable SECOP page downloader. It is not scheduled by default."""
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import stat
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


DATASETS = {
    "p6dx-8zbt": "fecha_de_publicacion_del",
    "jbjy-vk9h": "fecha_de_firma",
}
DATASET_FIELDS = {
    "p6dx-8zbt": ",".join((
        "id_del_proceso", "id_del_portafolio", "referencia_del_proceso", "entidad", "departamento_entidad",
        "ciudad_entidad", "nombre_del_procedimiento", "descripci_n_del_procedimiento", "fase",
        "fecha_de_publicacion_del", "fecha_de_ultima_publicaci", "fecha_de_recepcion_de",
        "fecha_de_apertura_de_respuesta", "fecha_de_apertura_efectiva", "precio_base",
        "modalidad_de_contratacion", "tipo_de_contrato", "codigo_principal_de_categoria",
        "estado_del_procedimiento", "urlproceso", "adjudicado", "fecha_adjudicacion",
        "valor_total_adjudicacion", "conteo_de_respuestas_a_ofertas", "proveedores_unicos_con", "numero_de_lotes",
    )),
    "jbjy-vk9h": ",".join((
        "id_contrato", "proceso_de_compra", "nombre_entidad", "departamento", "ciudad",
        "descripcion_del_proceso", "tipo_de_contrato", "modalidad_de_contratacion", "codigo_de_categoria_principal",
        "estado_contrato", "valor_del_contrato", "fecha_de_firma", "fecha_de_inicio_del_contrato",
        "fecha_de_fin_del_contrato", "urlproceso",
    )),
}


class DownloadError(RuntimeError):
    pass


def fetch_page(dataset, start, end, offset, limit):
    """Fetch a fixed-schema SoQL query with a validated dataset and window."""
    if (dataset not in DATASETS or not isinstance(offset, int) or isinstance(offset, bool) or offset < 0
            or not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500):
        raise ValueError("Dataset o paginación inválidos")
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except (ValueError, TypeError):
        raise ValueError("Fechas inválidas") from None
    if start != first.isoformat() or end != last.isoformat() or first >= last:
        raise ValueError("Ventana de fechas inválida")
    field = DATASETS[dataset]
    params = {"$select": DATASET_FIELDS[dataset],
              "$where": f"{field} >= '{start}T00:00:00' AND {field} < '{end}T00:00:00'",
              "$order": f"{field} ASC, :id ASC", "$offset": offset, "$limit": limit}
    url = f"https://www.datos.gov.co/resource/{dataset}.json?" + urlencode(params)
    with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=30) as response:
        rows = json.load(response)
    if not isinstance(rows, list):
        raise DownloadError("Respuesta de SECOP inesperada")
    return rows


def _read_file(path: Path) -> bytes:
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise DownloadError("La ruta no es un archivo regular")
            return handle.read()
    except OSError:
        raise DownloadError("No se puede leer un archivo seguro") from None


def _atomic_write(path: Path, data: bytes):
    if path.is_symlink():
        raise DownloadError("Ruta simbólica no permitida")
    temporary = path.with_name(path.name + "." + str(uuid4()) + ".part")
    try:
        with temporary.open("xb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary.exists():
            temporary.unlink()


def _fetch_with_retry(fetch, args, *, sleep, jitter, max_attempts):
    for attempt in range(max_attempts):
        try:
            rows = fetch(*args)
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                raise DownloadError("La página descargada no contiene registros válidos")
            return rows
        except HTTPError as error:
            if error.code != 429 and not 500 <= error.code < 600:
                raise DownloadError(f"SECOP respondió HTTP {error.code}") from error
            retry_after = error.headers.get("Retry-After", "") if error.headers else ""
            try:
                requested_delay = float(retry_after)
            except ValueError:
                try:
                    retry_time = parsedate_to_datetime(retry_after)
                    requested_delay = (retry_time - datetime.now(timezone.utc)).total_seconds()
                except (TypeError, ValueError, OverflowError):
                    requested_delay = 0
            last_error = error
        except (URLError, TimeoutError) as error:
            requested_delay = 0
            last_error = error
        if attempt + 1 == max_attempts:
            raise DownloadError("SECOP no respondió tras los reintentos") from last_error
        delay = min(60, max(requested_delay, 2 ** attempt))
        sleep(min(60, delay + jitter(delay)))
    raise DownloadError("No se pudo descargar la página")


def download_window(directory: Path, dataset: str, start: str, end: str, *, page_size=500,
                    max_pages=20, max_attempts=5, fetch=fetch_page, sleep=time.sleep,
                    jitter=lambda delay: random.uniform(0, delay * 0.2)):
    """Save pages and advance the checkpoint only after durable page and manifest writes.

    `end` is exclusive. An advisory file lock prevents concurrent local runs for
    the same window. This is a download checkpoint, not database ingestion.
    """
    if dataset not in DATASETS or directory.is_symlink() or not directory.is_dir():
        raise ValueError("Dataset o carpeta inválidos")
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except (TypeError, ValueError):
        raise ValueError("Fechas inválidas") from None
    if first >= last or start != first.isoformat() or end != last.isoformat():
        raise ValueError("Ventana de fechas inválida")
    if not isinstance(page_size, int) or not 1 <= page_size <= 500 or not isinstance(max_pages, int) or not 1 <= max_pages <= 20 or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 5:
        raise ValueError("Límites de descarga inválidos")
    key = f"{dataset}_{start}_{end}"
    checkpoint = directory / f"{key}.checkpoint.json"
    lock = directory / f"{key}.lock"
    if checkpoint.is_symlink() or lock.is_symlink():
        raise DownloadError("Rutas simbólicas no permitidas")
    try:
        lock_descriptor = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except OSError:
        raise DownloadError("No se puede abrir el bloqueo de forma segura") from None
    if not stat.S_ISREG(os.fstat(lock_descriptor).st_mode):
        os.close(lock_descriptor)
        raise DownloadError("El bloqueo no es un archivo regular")
    with os.fdopen(lock_descriptor, "a+") as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise DownloadError("Ya hay una descarga activa para esta ventana") from None
        state = {"dataset": dataset, "start": start, "end": end, "offset": 0, "complete": False}
        if checkpoint.exists():
            try:
                saved = json.loads(_read_file(checkpoint))
                if any(saved.get(field) != state[field] for field in ("dataset", "start", "end")):
                    raise ValueError("checkpoint incompatible")
                if not isinstance(saved.get("offset"), int) or saved["offset"] < 0 or not isinstance(saved.get("complete"), bool):
                    raise ValueError("checkpoint inválido")
                state = saved
            except (ValueError, OSError, json.JSONDecodeError):
                raise DownloadError("No se pudo leer el checkpoint") from None
        written = 0
        for _ in range(max_pages):
            if state["complete"]:
                break
            offset = state["offset"]
            rows = _fetch_with_retry(fetch, (dataset, start, end, offset, page_size),
                                     sleep=sleep, jitter=jitter, max_attempts=max_attempts)
            if len(rows) > page_size:
                raise DownloadError("La fuente devolvió una página mayor al límite")
            raw = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
            digest = sha256(raw).hexdigest()
            stem = f"{key}_{offset}_{digest}"
            raw_path = directory / f"{stem}.json"
            manifest_path = directory / f"{stem}.manifest.json"
            if not raw_path.exists():
                _atomic_write(raw_path, raw)
            elif raw_path.is_symlink() or sha256(_read_file(raw_path)).hexdigest() != digest:
                raise DownloadError("El lote existente no coincide con su hash")
            manifest = {"dataset": dataset, "coverage": "full", "start": start, "endExclusive": end, "offset": offset,
                        "limit": page_size, "count": len(rows), "sha256": digest, "file": raw_path.name,
                        "retrievedAt": datetime.now(timezone.utc).isoformat(),
                        "source": f"https://www.datos.gov.co/resource/{dataset}.json"}
            _atomic_write(manifest_path, json.dumps(manifest, sort_keys=True).encode("utf-8"))
            state = {**state, "offset": offset + len(rows), "complete": len(rows) < page_size,
                     "updatedAt": datetime.now(timezone.utc).isoformat(), "lastManifest": manifest_path.name}
            _atomic_write(checkpoint, json.dumps(state, sort_keys=True).encode("utf-8"))
            written += 1
        return {**state, "pagesWritten": written}


def page_state(directory: Path, dataset: str, start: str, end: str, page_size: int) -> dict:
    """Read the next page cursor without fetching from the source."""
    if dataset not in DATASETS or directory.is_symlink() or not directory.is_dir():
        raise ValueError("Dataset o carpeta inválidos")
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except (TypeError, ValueError):
        raise ValueError("Fechas inválidas") from None
    if first >= last or start != first.isoformat() or end != last.isoformat():
        raise ValueError("Ventana de fechas inválida")
    if not isinstance(page_size, int) or isinstance(page_size, bool) or not 1 <= page_size <= 500:
        raise ValueError("Tamaño de página inválido")
    checkpoint = directory / f"{dataset}_{start}_{end}.checkpoint.json"
    if checkpoint.is_symlink():
        raise DownloadError("Checkpoint simbólico no permitido")
    state = {"dataset": dataset, "start": start, "end": end, "offset": 0, "complete": False}
    if checkpoint.exists():
        try:
            saved = json.loads(_read_file(checkpoint))
            if any(saved.get(field) != state[field] for field in ("dataset", "start", "end")):
                raise ValueError("checkpoint incompatible")
            if not isinstance(saved.get("offset"), int) or saved["offset"] < 0 or not isinstance(saved.get("complete"), bool):
                raise ValueError("checkpoint inválido")
            state = saved
        except (ValueError, OSError, json.JSONDecodeError):
            raise DownloadError("No se pudo leer el checkpoint") from None
    return {**state, "pageSize": page_size, "dateField": DATASETS[dataset]}


def accept_page(directory: Path, dataset: str, start: str, end: str, page_size: int,
                expected_offset: int, rows: list[dict]) -> dict:
    """Commit an n8n-fetched page if its cursor remains current under the window lock."""
    page_state(directory, dataset, start, end, page_size)
    if not isinstance(expected_offset, int) or isinstance(expected_offset, bool) or expected_offset < 0:
        raise ValueError("Cursor inválido")
    if not isinstance(rows, list) or len(rows) > page_size or any(not isinstance(row, dict) for row in rows):
        raise ValueError("La página no es válida")
    def accept(_dataset, _start, _end, offset, _limit):
        if offset != expected_offset:
            raise ValueError("El cursor cambió mientras se consultaba SECOP")
        return rows
    result = download_window(directory, dataset, start, end, page_size=page_size, max_pages=1, fetch=accept)
    if result["pagesWritten"] == 0 and result["offset"] != expected_offset:
        raise ValueError("El cursor cambió mientras se consultaba SECOP")
    return result
