"""Internal deterministic processing API, accessed through n8n."""
import hmac
import json
import os
import time
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from processing.company import CompanyError, MappingError, SourceChangedError, read_company
from processing.optimization import evaluate_scenario
from processing.secop import SecopError, latest_processes, present_processes

app = FastAPI(title="SECOP processing", docs_url=None, redoc_url=None)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"error": {"code": "entrada_invalida",
        "message": "La solicitud contiene datos inválidos o incompletos.", "retryable": False,
        "requestId": str(uuid4())}})


@app.exception_handler(HTTPException)
def http_error(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": f"http_{exc.status_code}",
        "message": str(exc.detail), "retryable": exc.status_code in {429, 502, 503, 504},
        "requestId": str(uuid4())}})


def authorize(token: str | None):
    expected = os.environ.get("INTERNAL_WEBHOOK_TOKEN", "")
    if not expected or not token or not hmac.compare_digest(expected, token):
        raise HTTPException(status_code=401, detail="Acceso interno no autorizado")


class ChatRequest(BaseModel):
    sessionId: UUID
    chatInput: str = Field(min_length=1, max_length=10000)
    requestId: UUID | None = None

    @field_validator("chatInput")
    @classmethod
    def nonempty_message(cls, value):
        if not value.strip():
            raise ValueError("El mensaje no puede estar vacío")
        return value


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/chat")
def chat(payload: ChatRequest, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    return {"output": "El agente conversacional aún no está conectado. Puede consultar la información empresarial desde el panel.",
            "requestId": str(payload.requestId or uuid4()), "evidence": [], "opportunities": [],
            "proposal": None, "pendingAction": None, "visualizations": [], "jobId": None,
            "warnings": ["Conexión OpenRouter y memoria conversacional pendientes de configurar"]}


@app.get("/v1/empresa")
def company(x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    root = Path(os.environ.get("COMPANY_DIR", "/data/empresa"))
    filename = os.environ.get("COMPANY_FILE", "empresa.csv")
    if filename not in {"empresa.csv", "empresa_dummy.csv"}:
        raise HTTPException(status_code=400, detail="Nombre de CSV no permitido")
    mapping = None
    mapping_path = Path(os.environ.get("COMPANY_MAPPING_FILE", "/config/company_mapping.json"))
    if filename == "empresa.csv" and (mapping_path.exists() or mapping_path.is_symlink()):
        try:
            if mapping_path.is_symlink() or not mapping_path.is_file():
                raise ValueError("Archivo de mapeo inválido")
            mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
            if not isinstance(mapping, dict):
                raise ValueError("El mapeo debe ser un objeto JSON")
        except (OSError, ValueError):
            raise HTTPException(status_code=503, detail="No fue posible leer el mapeo empresarial") from None
    try:
        snapshot = read_company(root / filename, mapping)
    except MappingError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    except SourceChangedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except CompanyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    snapshot["synthetic"] = filename == "empresa_dummy.csv"
    return snapshot


class Scenario(BaseModel):
    direct: str = Field(max_length=128)
    indirect: str = Field(max_length=128)
    contingencyRate: str = Field(max_length=128)
    price: str = Field(max_length=128)
    minMargin: str = Field(max_length=128)
    cash: str | None = Field(default=None, max_length=128)


@app.post("/v1/escenario")
def scenario(payload: Scenario, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    try:
        return evaluate_scenario(payload.direct, payload.indirect, payload.contingencyRate,
                                 payload.price, payload.minMargin, payload.cash)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@app.get("/v1/oportunidades")
def opportunities(limit: int = 20, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    try:
        return latest_processes(limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except SecopError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None


@app.get("/v1/empresa-demo")
def demo_company(x_internal_token: str | None = Header(default=None)):
    snapshot = company(x_internal_token)
    if not snapshot["synthetic"] or snapshot["sha256"] != "dcc8e677bae44023d2485944e0c378925cb1d6162e7522ae6e99e0555f399d43":
        raise HTTPException(status_code=403, detail="Solo se permite el fixture ficticio verificado para el modelo")
    return snapshot


@app.post("/v1/empresa/sincronizar")
def synchronize_company(x_worker_token: str | None = Header(default=None)):
    authorize_worker(x_worker_token)
    service_token = os.environ.get("INTERNAL_WEBHOOK_TOKEN")
    database_url = os.environ.get("INGEST_DATABASE_URL", "")
    if not database_url:
        raise HTTPException(status_code=503, detail="La conexión de ingesta aún no está configurada")
    root = Path(os.environ.get("COMPANY_DIR", "/data/empresa"))
    filename = os.environ.get("COMPANY_FILE", "empresa.csv")
    if filename not in {"empresa.csv", "empresa_dummy.csv"}:
        raise HTTPException(status_code=400, detail="Nombre de CSV no permitido")
    path = root / filename
    if path.is_symlink():
        raise HTTPException(status_code=422, detail="El CSV no puede ser un enlace simbólico")
    try:
        before = path.stat()
        if time.time() - before.st_mtime < 30:
            raise HTTPException(status_code=409, detail="El archivo aún puede estar en escritura")
        try:
            snapshot = company(service_token)
        except HTTPException as exc:
            if exc.status_code == 422 and path.is_file() and not path.is_symlink():
                current = path.stat()
                if (before.st_size, before.st_mtime_ns) != (current.st_size, current.st_mtime_ns):
                    raise HTTPException(status_code=409, detail="El archivo cambió durante la lectura") from None
                from processing.quarantine import quarantine_company
                try:
                    quarantine_company(path, Path(os.environ.get("REJECTED_DIR", "/data/rejected")), str(exc.detail))
                except (OSError, ValueError):
                    raise HTTPException(status_code=503, detail="No se pudo guardar la copia de cuarentena") from None
            raise
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise HTTPException(status_code=409, detail="El archivo cambió durante la lectura")
    except FileNotFoundError:
        raise HTTPException(status_code=422, detail="No se encuentra el CSV empresarial") from None
    try:
        from processing.ingestion import persist_company_snapshot
        return persist_company_snapshot(database_url, snapshot, filename, verify_current=lambda: company(service_token))
    except Exception:
        raise HTTPException(status_code=503, detail="No fue posible guardar la versión empresarial") from None


@app.post("/v1/secop/muestra")
def sample_secop(x_worker_token: str | None = Header(default=None)):
    authorize_worker(x_worker_token)
    from processing.secop_samples import collect_sample
    try:
        return collect_sample(Path(os.environ.get("SECOP_SAMPLE_DIR", "/data/raw/secop/procesos")))
    except (SecopError, ValueError, OSError):
        raise HTTPException(status_code=503, detail="No fue posible guardar la muestra SECOP") from None


@app.get("/v1/caja")
def cash(x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    from processing.cashflow import cash_calendar
    snapshot = company(x_internal_token)
    opening = next((event for event in snapshot["cashEvents"] if event["kind"] == "saldo_inicial"), None)
    events = [event for event in snapshot["cashEvents"] if event["kind"] != "saldo_inicial"]
    try:
        params = (opening["amountCop"], opening["date"], events) if opening else (None, None, events)
        return {"actual": cash_calendar(*params), "projected": cash_calendar(*params, include_projected=True),
                "sha256": snapshot["sha256"], "synthetic": snapshot["synthetic"]}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


class Scenarios(BaseModel):
    direct: str = Field(max_length=128)
    indirect: str = Field(max_length=128)
    contingencyRate: str = Field(max_length=128)
    budget: str = Field(max_length=128)
    minMargin: str = Field(max_length=128)
    cash: str | None = Field(default=None, max_length=128)
    strategy: str = "equilibrado"
    count: int = 20
    risk: str | None = Field(default=None, max_length=128)
    priceCompetitiveness: bool = False


@app.post("/v1/escenarios")
def scenarios(payload: Scenarios, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    from processing.scenarios import generate_scenarios
    try:
        return generate_scenarios(payload.direct, payload.indirect, payload.contingencyRate,
                                  payload.budget, payload.minMargin, payload.cash,
                                  strategy=payload.strategy, count=payload.count, risk=payload.risk,
                                  price_competitiveness=payload.priceCompetitiveness)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


class PdfExtraction(BaseModel):
    contentBase64: str = Field(min_length=1, max_length=14000000)


@app.post("/v1/documentos/extraer")
def extract_document(payload: PdfExtraction, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    import base64
    import binascii
    from processing.documents import DocumentError, extract_pdf
    try:
        return extract_pdf(base64.b64decode(payload.contentBase64, validate=True))
    except (binascii.Error, DocumentError):
        raise HTTPException(status_code=422, detail="No fue posible leer el PDF") from None


@app.get("/v1/afinidad")
def affinity(x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    from processing.relevance import rank_opportunities
    from processing.alerts import build_alert_candidates
    snapshot = company(x_internal_token)
    try:
        recent = latest_processes(20)
        result = rank_opportunities(recent["items"], snapshot["inventory"])
        threshold = float(os.environ.get("AFFINITY_THRESHOLD", "70")) / 100
        result["alerts"] = build_alert_candidates(result, snapshot, recent, threshold)
    except SecopError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    result.update({"source": recent["source"], "retrievedAt": recent["retrievedAt"],
                   "filters": recent["filters"], "companySha256": snapshot["sha256"],
                   "companyMappingHash": snapshot["mappingHash"],
                   "synthetic": snapshot["synthetic"]})
    return result


class DraftRequest(BaseModel):
    processId: str = Field(min_length=1, max_length=128)


@app.post("/v1/borrador")
def draft(payload: DraftRequest, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    from processing.drafts import partial_draft
    snapshot = company(x_internal_token)
    try:
        recent = latest_processes(20)
    except SecopError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
    opportunity = next((item for item in recent["items"] if item.get("processId") == payload.processId), None)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="El proceso no aparece en la muestra reciente; actualice el radar")
    return partial_draft(opportunity, snapshot, recent)


def authorize_worker(token: str | None):
    expected = os.environ.get("INGEST_WORKER_TOKEN", "")
    if not expected or expected == os.environ.get("INTERNAL_WEBHOOK_TOKEN") or not token or not hmac.compare_digest(expected, token):
        raise HTTPException(status_code=401, detail="Acceso del proceso automático no autorizado")


class RadarSync(BaseModel):
    manifestFile: str = Field(min_length=1, max_length=255)


@app.post("/v1/radar/sincronizar")
def synchronize_radar(payload: RadarSync | None = None, x_worker_token: str | None = Header(default=None)):
    authorize_worker(x_worker_token)
    database_url = os.environ.get("INGEST_DATABASE_URL", "")
    if not database_url:
        raise HTTPException(status_code=503, detail="La conexión de ingesta aún no está configurada")
    from processing.alerts import build_alert_candidates, persist_alert_candidates
    from processing.relevance import rank_opportunities
    service_token = os.environ.get("INTERNAL_WEBHOOK_TOKEN")
    snapshot = company(service_token)
    try:
        if payload:
            from processing.secop_ingestion import read_manifest
            manifest, rows, _ = read_manifest(Path(os.environ.get("SECOP_SAMPLE_DIR", "/data/raw/secop/procesos")),
                                              payload.manifestFile)
            if manifest["dataset"] != "p6dx-8zbt":
                raise ValueError("El radar requiere un lote de procesos")
            recent = present_processes(rows, retrieved_at=manifest["retrievedAt"], filters=manifest.get("filters", {}))
        else:
            recent = latest_processes(20)
        ranking = rank_opportunities(recent["items"], snapshot["inventory"])
        threshold = float(os.environ.get("AFFINITY_THRESHOLD", "70")) / 100
        candidates = build_alert_candidates(ranking, snapshot, recent, threshold)
        persisted = persist_alert_candidates(database_url, candidates, snapshot)
    except SecopError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=503, detail="No fue posible sincronizar el radar") from None
    return {"candidates": len(candidates), **persisted, "retrievedAt": recent["retrievedAt"]}


class IngestManifest(BaseModel):
    manifestFile: str = Field(min_length=1, max_length=255)


@app.post("/v1/secop/ingestar")
def ingest_secop(payload: IngestManifest, x_worker_token: str | None = Header(default=None)):
    authorize_worker(x_worker_token)
    database_url = os.environ.get("INGEST_DATABASE_URL", "")
    if not database_url:
        raise HTTPException(status_code=503, detail="La conexión de ingesta aún no está configurada")
    from processing.secop_ingestion import ingest_manifest
    try:
        result = ingest_manifest(database_url, Path(os.environ.get("SECOP_SAMPLE_DIR", "/data/raw/secop/procesos")),
                                 payload.manifestFile)
        return {**result, "manifestFile": payload.manifestFile}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=503, detail="No fue posible importar el lote SECOP") from None


@app.get("/v1/alertas")
def alerts(limit: int = 50, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    database_url = os.environ.get("READ_DATABASE_URL", "")
    if not database_url:
        raise HTTPException(status_code=503, detail="La lectura de alertas aún no está configurada")
    from processing.alert_reader import list_alerts
    try:
        return {"items": list_alerts(database_url, limit)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=503, detail="No fue posible consultar las alertas") from None
