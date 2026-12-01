"""Internal deterministic processing API, accessed through n8n."""
import hmac
import json
import os
import re
import time
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from processing.company import CompanyError, MappingError, SourceChangedError, read_company
from processing.optimization import evaluate_scenario
from processing.secop import (
    RESOURCE,
    SecopError,
    extract_company_unspsc_codes,
    latest_processes,
    present_processes,
    process_by_id,
    search_processes,
)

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
    metadata = snapshot.get("companyData", {}).get("metadatos", [])
    snapshot["synthetic"] = filename == "empresa_dummy.csv" or (
        len(metadata) == 1 and metadata[0]["data"].get("synthetic") is True
    )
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


def _summarize_company_sections(sections: dict) -> dict:
    from processing.company_fit import _count_people, _months, _records, _string_range

    perfil_rows = _records(sections, "perfil")
    perfil_raw = perfil_rows[0] if perfil_rows else {}
    company_profile = {
        key: perfil_raw[key]
        for key in (
            "razon_social",
            "servicios_principales",
            "departamentos_admitidos",
            "ciudades_admitidas",
            "codigos_unspsc",
            "certificaciones",
            "anios_experiencia",
        )
        if perfil_raw.get(key) not in (None, "")
    }
    finance = _records(sections, "finanzas")
    finance_months = _months(finance)
    finance_latest = finance_months[-1] if finance_months else None
    current_finance = [row for row in finance if finance_latest and str(row.get("periodo_mes", ""))[:7] == finance_latest]
    capacity = _records(sections, "ejecucion")
    capacity_months = _months(capacity)
    capacity_latest = capacity_months[-1] if capacity_months else None
    current_capacity = [row for row in capacity if capacity_latest and str(row.get("periodo_mes", ""))[:7] == capacity_latest]
    roles = sorted({str(row.get("rol_competencia")).strip() for row in current_capacity if row.get("rol_competencia")})
    experience = _records(sections, "experiencia")
    exp_codes = sorted({str(row.get("codigo_unspsc")).strip() for row in experience if row.get("codigo_unspsc")})
    return {
        "companyProfile": company_profile,
        "financeSummary": {
            "latestPeriod": finance_latest,
            "recordCount": len(current_finance),
            "projectLimitCopRange": _string_range(current_finance, "cuantia_maxima_proyecto_cop"),
            "liquidityCopRange": _string_range(current_finance, "liquidez_disponible_cop"),
            "note": "Los cortes financieros no equivalen a saldo de caja disponible.",
        },
        "capacitySummary": {
            "latestPeriod": capacity_latest,
            "recordCount": len(current_capacity),
            "declaredPeople": _count_people(current_capacity),
            "roles": roles[:10],
        },
        "experienceSummary": {
            "totalRecords": len(experience),
            "unspscCodes": exp_codes[:15],
            "examples": [
                {
                    "service": str(row.get("servicio_ejecutado") or "")[:140],
                    "unspsc": row.get("codigo_unspsc"),
                    "actStatus": row.get("estado_acta"),
                }
                for row in experience[:5]
            ],
        },
    }


def _inventory_sample(inventory: list, query: str | None) -> tuple[list, list]:
    def format_item(item):
        return {
            "sku": item.get("sku"),
            "description": str(item.get("description") or "")[:140],
            "unit": item.get("unit"),
            "quantity": item.get("quantity"),
            "unitCostCop": item.get("unitCostCop"),
        }

    # Pick diverse representative items by first two words when no query is given.
    sample = []
    seen_prefixes = set()
    for item in inventory:
        prefix = " ".join(str(item.get("description") or "").casefold().split()[:2])
        if prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            sample.append(format_item(item))
            if len(sample) >= 10:
                break
    if not sample:
        sample = [format_item(item) for item in inventory[:10]]
    q_clean = re.sub(r"\s+", " ", str(query or "").strip())[:80]
    if not q_clean:
        return sample, []
    from processing.relevance import _normalize_text, _tokens
    query_tokens = set(_tokens(q_clean)) or {tok for tok in _normalize_text(q_clean).split() if tok}
    matches = []
    for item in inventory:
        desc = str(item.get("description") or "")
        item_tokens = set(_tokens(desc))
        if (query_tokens & item_tokens) or (_normalize_text(q_clean) in _normalize_text(desc)):
            matches.append(format_item(item))
            if len(matches) >= 15:
                break
    return sample, matches


@app.get("/v1/empresa-asistente")
def assistant_company(q: str | None = None, x_internal_token: str | None = Header(default=None)):
    """Return a bounded summary only for the explicitly designated synthetic snapshot."""
    snapshot = company(x_internal_token)
    permitted_hash = os.environ.get("ASSISTANT_SYNTHETIC_COMPANY_SHA256", "")
    if not snapshot["synthetic"] or not permitted_hash or not hmac.compare_digest(snapshot["sha256"], permitted_hash):
        raise HTTPException(status_code=403, detail="La versión empresarial no está habilitada para el asistente")
    inventory = snapshot.get("inventory", [])
    sections = snapshot.get("companyData", {})
    sample_items, matching_items = _inventory_sample(inventory, q)
    summary = _summarize_company_sections(sections)
    return {
        "synthetic": True,
        "source": "CSV empresarial sintético",
        "sha256": snapshot["sha256"],
        "availableItems": len(inventory),
        "query": q.strip()[:80] if isinstance(q, str) and q.strip() else None,
        "sampleInventory": sample_items,
        "matchingInventory": matching_items,
        "sectionCounts": {name: len(rows) for name, rows in sections.items()},
        "cashBalanceCop": snapshot.get("cashBalanceCop"),
        "limitations": snapshot.get("limitations", []),
        "warning": "Muestra parcial con datos sintéticos; no extrapolar existencias ni inferir habilitación.",
        **summary,
    }


def _agent_evidence_database():
    database_url = os.environ.get("INGEST_DATABASE_URL", "")
    if not database_url:
        raise HTTPException(status_code=503, detail="No está disponible el registro de evidencia")
    return database_url


@app.get("/v1/asistente/empresa")
def assistant_company_tool(sessionId: UUID, requestId: UUID, q: str | None = None,
                           x_internal_token: str | None = Header(default=None)):
    from processing.agent_evidence import store_evidence

    result = assistant_company(q=q, x_internal_token=x_internal_token)
    try:
        store_evidence(_agent_evidence_database(), sessionId, requestId, "empresa", result["source"], result)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible registrar la evidencia empresarial") from exc
    return result


@app.get("/v1/asistente/radar")
def assistant_radar_tool(sessionId: UUID, requestId: UUID, q: str | None = None,
                         department: str | None = None, onlyVigente: str | None = None,
                         x_internal_token: str | None = Header(default=None)):
    from urllib.parse import urlencode
    from urllib.request import Request, urlopen
    from processing.agent_evidence import store_evidence

    authorize(x_internal_token)
    params = {"compact": "1"}
    if isinstance(q, str) and q.strip():
        params["q"] = re.sub(r"[\x00-\x1f\x7f]+", " ", q.strip())[:80]
    if isinstance(department, str) and department.strip():
        params["department"] = re.sub(r"[\x00-\x1f\x7f]+", " ", department.strip())[:60]
    if isinstance(onlyVigente, str) and onlyVigente.strip():
        params["onlyVigente"] = onlyVigente.strip()[:10]
    # The dashboard uses the same n8n workflow. Its compact mode omits raw records.
    request = Request("http://n8n:5678/webhook/v1/afinidad-orquestada?" + urlencode(params),
                      headers={"X-Internal-Token": x_internal_token})
    try:
        with urlopen(request, timeout=40) as response:
            result = json.load(response)
        expected_hash = os.environ.get("ASSISTANT_SYNTHETIC_COMPANY_SHA256", "")
        if not result.get("synthetic") or not expected_hash or not hmac.compare_digest(result.get("companySha256", ""), expected_hash):
            raise ValueError("Versión empresarial no autorizada para el asistente")
        store_evidence(_agent_evidence_database(), sessionId, requestId, "radar", result["source"], result)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible consultar y registrar el radar") from exc
    return result


@app.get("/v1/asistente/oportunidades")
def assistant_opportunities_tool(sessionId: UUID, requestId: UUID, q: str | None = None,
                                 processId: str | None = None, department: str | None = None,
                                 onlyVigente: str | None = None,
                                 x_internal_token: str | None = Header(default=None)):
    """Read official opportunities (by ID or filtered query) and attach bounded evidence."""
    from datetime import datetime, timezone
    from processing.agent_evidence import store_evidence

    authorize(x_internal_token)
    clean_pid = processId.strip() if isinstance(processId, str) and processId.strip() else None
    try:
        if clean_pid:
            if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", clean_pid):
                raise ValueError("El identificador del proceso no es válido")
            item = process_by_id(clean_pid)
            result = {
                "items": [item] if item else [],
                "retrievedAt": datetime.now(timezone.utc).isoformat(),
                "source": RESOURCE,
                "filters": {"id_del_proceso": clean_pid, "$limit": 1},
                "warning": "Consulta puntual al registro público; verificar pliegos y vigencia.",
            }
        else:
            vigente_flag = str(onlyVigente or "").strip().casefold() in {"1", "true", "si", "sí"}
            if not (q and q.strip()) and not (department and department.strip()) and not vigente_flag:
                result = latest_processes(10)
            else:
                result = search_processes(
                    limit=10,
                    query=q,
                    department=department,
                    only_published=True,
                    only_vigente=vigente_flag,
                )
        # Retain public source fields including location/UNSPSC without sending unbounded raw rows.
        compact_items = []
        for row in result["items"]:
            raw = row.get("raw") if isinstance(row.get("raw"), dict) else {}
            item = {k: v for k, v in row.items() if k != "raw"}
            item["department"] = raw.get("departamento_entidad")
            item["city"] = raw.get("ciudad_entidad")
            item["unspsc"] = raw.get("codigo_principal_de_categoria")
            compact_items.append(item)
        result["items"] = compact_items
        store_evidence(_agent_evidence_database(), sessionId, requestId, "oportunidades", result["source"], result)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SecopError as exc:
        raise HTTPException(status_code=502, detail="No fue posible consultar oportunidades en SECOP") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible registrar la evidencia de oportunidades") from exc
    return result


@app.get("/v1/asistente/preparar-registro")
def assistant_registration_guidance(sessionId: UUID, requestId: UUID, processId: str | None = None,
                                    x_internal_token: str | None = Header(default=None)):
    """Explain the authorized review path without creating a business action or a record."""
    from processing.agent_evidence import store_evidence

    authorize(x_internal_token)
    clean_pid = processId.strip() if isinstance(processId, str) and processId.strip() else None
    if clean_pid is not None and not re.fullmatch(r"CO1\.REQ\.[0-9]{1,20}", clean_pid, re.I):
        raise HTTPException(status_code=422, detail="El ID del proceso no es válido")
    intent = ({"type": "prepare_registration", "processId": clean_pid.upper(), "persisted": False,
               "requiresAuthentication": True, "requiresHumanConfirmation": True} if clean_pid else None)
    result = {"source": "SECOP Intelligence — procedimiento de aprobación local",
              "action": "Elige el proceso en Oportunidades y abre Propuestas para preparar la revisión.",
              "confirmation": "Autentícate, revisa el contenido y marca la casilla antes de confirmar el registro interno.",
              "pendingAction": intent,
              "businessWritePerformed": False,
              "limitations": "Este mensaje no crea una acción pendiente, no aprueba ni presenta ofertas en SECOP."}
    try:
        store_evidence(_agent_evidence_database(), sessionId, requestId, "guia_registro", result["source"], result)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible registrar la evidencia de la guía") from exc
    return result


@app.get("/v1/asistente/evidencia")
def assistant_evidence(sessionId: UUID, requestId: UUID, x_internal_token: str | None = Header(default=None)):
    from processing.agent_evidence import read_evidence

    authorize(x_internal_token)
    try:
        return {"evidence": read_evidence(_agent_evidence_database(), sessionId, requestId)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible recuperar la evidencia") from exc


@app.get("/v1/asistente/escenarios")
def assistant_scenarios_tool(
    sessionId: UUID,
    requestId: UUID,
    budget: str = "",
    direct: str | None = None,
    indirect: str = "0",
    contingencyRate: str = "0.05",
    minMargin: str = "0.10",
    strategy: str = "equilibrado",
    cash: str | None = None,
    risk: str | None = None,
    priceCompetitiveness: str | None = None,
    count: int = 10,
    x_internal_token: str | None = Header(default=None),
):
    """Run deterministic financial scenarios for the chat assistant without inventing costs."""
    from processing.agent_evidence import store_evidence
    from processing.scenarios import generate_scenarios

    authorize(x_internal_token)
    clean_budget = budget.strip()
    clean_direct = direct.strip() if isinstance(direct, str) and direct.strip() else None
    if not clean_budget or clean_direct is None:
        result = {
            "source": "Motor determinista de escenarios SECOP",
            "needsUserCosts": True,
            "budgetCop": clean_budget or None,
            "directCop": clean_direct,
            "probability": None,
            "message": "Para simular escenarios necesito el presupuesto oficial y tu costo directo estimado en COP; no invento costos ni probabilidades.",
        }
        try:
            store_evidence(_agent_evidence_database(), sessionId, requestId, "escenarios", result["source"], result)
        except Exception as exc:
            raise HTTPException(status_code=503, detail="No fue posible registrar la evidencia del escenario") from exc
        return result

    clean_cash = cash.strip() if isinstance(cash, str) and cash.strip() else None
    cash_source = "usuario" if clean_cash is not None else "desconocida"
    if clean_cash is None:
        try:
            snap = company(x_internal_token)
            if snap.get("cashBalanceCop") not in (None, ""):
                clean_cash = str(snap["cashBalanceCop"])
                cash_source = "empresa_sintetica" if snap.get("synthetic") else "empresa"
        except HTTPException:
            pass

    clean_indirect = indirect.strip() if isinstance(indirect, str) and indirect.strip() else "0"
    clean_contingency = contingencyRate.strip() if isinstance(contingencyRate, str) and contingencyRate.strip() else "0.05"
    clean_margin = minMargin.strip() if isinstance(minMargin, str) and minMargin.strip() else "0.10"
    clean_strategy = (strategy.strip().lower() if isinstance(strategy, str) and strategy.strip() else "equilibrado")
    clean_risk = risk.strip() if isinstance(risk, str) and risk.strip() else None
    price_comp = str(priceCompetitiveness or "").strip().casefold() in {"1", "true", "si", "sí"}

    try:
        generated = generate_scenarios(
            clean_direct,
            clean_indirect,
            clean_contingency,
            clean_budget,
            clean_margin,
            clean_cash,
            strategy=clean_strategy,
            count=max(2, min(int(count), 20)),
            risk=clean_risk,
            price_competitiveness=price_comp,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None

    scenarios_list = generated.get("scenarios") or []
    result = {
        "source": "Motor determinista de escenarios SECOP",
        "needsUserCosts": False,
        "budgetCop": clean_budget,
        "strategy": generated.get("strategy", clean_strategy),
        "ranked": generated.get("ranked", False),
        "reason": generated.get("reason"),
        "cashSource": cash_source,
        "bestScenario": scenarios_list[0] if scenarios_list else None,
        "scenarios": scenarios_list[:5],
        "assumptions": generated.get("assumptions", []),
        "eligibility": "por_verificar",
        "probability": None,
    }
    try:
        store_evidence(_agent_evidence_database(), sessionId, requestId, "escenarios", result["source"], result)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible registrar la evidencia del escenario") from exc
    return result


class ApprovalLoginInput(BaseModel):
    sessionId: UUID
    password: str = Field(min_length=1, max_length=256)


class ApprovalPrepareInput(BaseModel):
    sessionId: UUID
    sessionToken: str = Field(min_length=32, max_length=100)
    prepareId: UUID
    processId: str = Field(min_length=1, max_length=160)


class ApprovalSessionInput(BaseModel):
    sessionId: UUID
    sessionToken: str = Field(min_length=32, max_length=100)


class ApprovalConfirmInput(BaseModel):
    sessionId: UUID
    sessionToken: str = Field(min_length=32, max_length=100)
    actionId: UUID
    proposalId: UUID
    version: int = Field(ge=1, strict=True)
    contentHash: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirmed: bool = Field(strict=True)
    idempotencyKey: UUID


def _approval_settings():
    database_url = os.environ.get("APPROVAL_DATABASE_URL", "")
    password_hash = os.environ.get("APPROVER_PASSWORD_HASH", "")
    if not database_url or not password_hash:
        raise HTTPException(status_code=503, detail="El aprobador local aún no está configurado")
    return database_url, password_hash


@app.post("/v1/aprobacion/login")
def approval_login(payload: ApprovalLoginInput, x_internal_token: str | None = Header(default=None)):
    from processing.approval import login

    authorize(x_internal_token)
    database_url, password_hash = _approval_settings()
    try:
        result = login(database_url, password_hash, payload.sessionId, payload.password)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="El acceso de aprobación no está disponible") from exc
    if result is None:
        raise HTTPException(status_code=401, detail="Contraseña incorrecta o acceso temporalmente bloqueado")
    return result


@app.post("/v1/aprobacion/preparar")
def approval_prepare(payload: ApprovalPrepareInput, x_internal_token: str | None = Header(default=None)):
    from processing.approval import ApprovalError, prepare_registration

    authorize(x_internal_token)
    database_url, password_hash = _approval_settings()
    snapshot = company(x_internal_token)
    try:
        return prepare_registration(database_url, password_hash, payload.sessionId, payload.sessionToken,
                                    payload.prepareId, payload.processId, snapshot)
    except ApprovalError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible preparar el registro") from exc


@app.post("/v1/aprobacion/verificar")
def approval_verify(payload: ApprovalPrepareInput, x_internal_token: str | None = Header(default=None)):
    from processing.approval import ApprovalError, check_registration_access

    authorize(x_internal_token)
    database_url, password_hash = _approval_settings()
    try:
        return check_registration_access(database_url, password_hash, payload.sessionId, payload.sessionToken,
                                         payload.processId)
    except ApprovalError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible verificar la sesión") from exc


@app.post("/v1/aprobacion/registros")
def approval_registrations(payload: ApprovalSessionInput, x_internal_token: str | None = Header(default=None)):
    from processing.approval import ApprovalError, list_registrations

    authorize(x_internal_token)
    database_url, password_hash = _approval_settings()
    try:
        return {"items": list_registrations(database_url, password_hash, payload.sessionId, payload.sessionToken)}
    except ApprovalError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible consultar los registros") from exc


@app.post("/v1/aprobacion/salir")
def approval_logout(payload: ApprovalSessionInput, x_internal_token: str | None = Header(default=None)):
    from processing.approval import ApprovalError, logout

    authorize(x_internal_token)
    database_url, _ = _approval_settings()
    try:
        return logout(database_url, payload.sessionId, payload.sessionToken)
    except ApprovalError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible cerrar la sesión") from exc


@app.post("/v1/aprobacion/confirmar")
def approval_confirm(payload: ApprovalConfirmInput, x_internal_token: str | None = Header(default=None)):
    from processing.approval import ApprovalError, confirm_registration

    authorize(x_internal_token)
    database_url, password_hash = _approval_settings()
    try:
        return confirm_registration(database_url, password_hash, payload.sessionId, payload.sessionToken,
                                    payload.actionId, payload.proposalId, payload.version, payload.contentHash,
                                    payload.confirmed, payload.idempotencyKey,
                                    read_company=lambda: company(x_internal_token))
    except ApprovalError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=409, detail="La acción venció, fue modificada o ya no es válida") from exc


class AssistantApprovalConfirmInput(ApprovalConfirmInput):
    requestId: UUID


@app.post("/v1/asistente/confirmar-registro")
def assistant_confirm_registration(payload: AssistantApprovalConfirmInput,
                                   x_internal_token: str | None = Header(default=None)):
    """Execute only the pre-authorized human-reviewed action; store no authentication data in evidence."""
    from processing.agent_evidence import store_evidence

    # Validate before invoking the existing transactional backend. A model message cannot provide approval.
    authorize(x_internal_token)
    if payload.confirmed is not True:
        raise HTTPException(status_code=409, detail="La confirmación explícita es obligatoria")
    result = approval_confirm(payload, x_internal_token)
    public = {key: result[key] for key in ("ok", "receiptId", "proposalId", "version", "persistedAt")
              if key in result}
    if not public.get("receiptId"):
        raise HTTPException(status_code=502, detail="No se obtuvo un recibo; consulta Registros antes de reintentar")
    try:
        store_evidence(_agent_evidence_database(), payload.sessionId, payload.requestId,
                       "registro_confirmado", "Registro comercial local confirmado",
                       {**public, "actionId": str(payload.actionId), "idempotencyKey": str(payload.idempotencyKey)})
    except Exception:
        # The transaction has already committed. A failed evidence write must never claim it did not.
        return {**public, "evidenceRecorded": False,
                "warning": "Registro confirmado; consulta Registros para recuperar el recibo."}
    return {**public, "evidenceRecorded": True}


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
        persisted = persist_company_snapshot(database_url, snapshot, filename, verify_current=lambda: company(service_token))
        return {**persisted, "unspscCodes": extract_company_unspsc_codes(snapshot.get("companyData"))[:25]}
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


class SourceSample(BaseModel):
    records: list[dict] = Field(max_length=100)
    filters: dict[str, str | int] | None = None


@app.post("/v1/secop/guardar-muestra")
def save_secop_sample(payload: SourceSample, x_worker_token: str | None = Header(default=None)):
    authorize_worker(x_worker_token)
    from datetime import datetime, timezone
    from processing.secop_samples import save_sample
    filters = payload.filters or {"$order": "fecha_de_publicacion_del DESC", "$limit": 100}
    result = present_processes(payload.records, retrieved_at=datetime.now(timezone.utc).isoformat(), filters=filters)
    try:
        return save_sample(Path(os.environ.get("SECOP_SAMPLE_DIR", "/data/raw/secop/procesos")), result)
    except (ValueError, OSError):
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


class ExtractedPage(BaseModel):
    page: int = Field(ge=1, le=100)
    text: str = Field(max_length=500000)


class RequirementInput(BaseModel):
    pages: list[ExtractedPage] = Field(max_length=100)


@app.post("/v1/documentos/requisitos")
def document_requirements(payload: RequirementInput, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    from processing.documents import identify_candidate_requirements
    return identify_candidate_requirements({"pages": [page.model_dump() for page in payload.pages]})


class ComplianceMatrixInput(BaseModel):
    candidates: list[dict] | None = Field(default=None, max_length=100)
    pages: list[ExtractedPage] | None = Field(default=None, max_length=100)


@app.post("/v1/documentos/matriz-cumplimiento")
def document_compliance_matrix(payload: ComplianceMatrixInput, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    from processing.documents import identify_candidate_requirements, match_requirements_against_company
    snapshot = company(x_internal_token)
    candidates = payload.candidates
    if candidates is None:
        pages = [page.model_dump() for page in (payload.pages or [])]
        candidates = identify_candidate_requirements({"pages": pages}).get("candidates", [])
    return match_requirements_against_company(candidates, snapshot)


class DocumentVersionInput(PdfExtraction):
    processId: str = Field(min_length=1, max_length=128)


@app.post("/v1/documentos/versionar")
def version_document(payload: DocumentVersionInput, x_worker_token: str | None = Header(default=None)):
    authorize_worker(x_worker_token)
    import base64
    import binascii
    from processing.documents import DocumentError, extract_pdf
    from processing.document_versions import register_document
    database_url = os.environ.get("INGEST_DATABASE_URL", "")
    if not database_url:
        raise HTTPException(status_code=503, detail="La conexión de ingesta aún no está configurada")
    try:
        content = base64.b64decode(payload.contentBase64, validate=True)
        extract_pdf(content)
        return register_document(database_url, Path(os.environ.get("DOCUMENTS_DIR", "/data/documents")),
                                 payload.processId, content)
    except (binascii.Error, DocumentError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except Exception:
        raise HTTPException(status_code=503, detail="No fue posible registrar la versión del documento") from None


@app.get("/v1/afinidad")
def affinity(x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    from processing.relevance import rank_opportunities
    from processing.company_fit import attach_company_assessments
    from processing.alerts import build_alert_candidates
    snapshot = company(x_internal_token)
    try:
        company_data = snapshot.get("companyData") or None
        unspsc_codes = extract_company_unspsc_codes(company_data)
        recent = search_processes(limit=50, unspsc_codes=unspsc_codes) if unspsc_codes else latest_processes(20)
        result = rank_opportunities(recent["items"], snapshot["inventory"], company_data=company_data)
        attach_company_assessments(result, snapshot)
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


class AffinityInput(BaseModel):
    records: list[dict] = Field(max_length=100)
    inventory: list[dict] = Field(max_length=10000)
    companyData: dict = Field(default_factory=dict)
    synthetic: bool = False
    companySha256: str | None = Field(default=None, max_length=64)
    companyMappingHash: str | None = Field(default=None, max_length=64)
    cashBalanceCop: str | None = Field(default=None, max_length=64)


@app.post("/v1/analisis/afinidad")
def analyze_affinity(payload: AffinityInput, x_internal_token: str | None = Header(default=None)):
    """Calculate ranking for the records selected by the n8n workflow."""
    authorize(x_internal_token)
    from processing.relevance import rank_opportunities
    from processing.company_fit import attach_company_assessments
    recent = present_processes(payload.records, retrieved_at="", filters={})
    try:
        company_snapshot = {"inventory": payload.inventory, "companyData": payload.companyData,
                            "synthetic": payload.synthetic, "sha256": payload.companySha256,
                            "mappingHash": payload.companyMappingHash, "cashBalanceCop": payload.cashBalanceCop}
        ranked = rank_opportunities(recent["items"], payload.inventory, company_data=payload.companyData)
        return attach_company_assessments(ranked, company_snapshot)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


class CandidateInput(BaseModel):
    ranking: dict
    company: dict
    source: dict
    threshold: float = Field(ge=0, le=1)


@app.post("/v1/analisis/candidatos")
def analyze_candidates(payload: CandidateInput, x_internal_token: str | None = Header(default=None)):
    authorize(x_internal_token)
    from processing.alerts import build_alert_candidates
    try:
        return {"alerts": build_alert_candidates(payload.ranking, payload.company, payload.source, payload.threshold)}
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Faltan datos para preparar las alertas") from None


class DraftRequest(BaseModel):
    processId: str = Field(min_length=1, max_length=128)


class PreparedDraftInput(BaseModel):
    record: dict
    company: dict
    retrievedAt: str = Field(min_length=1, max_length=128)


@app.post("/v1/analisis/borrador")
def prepared_draft(payload: PreparedDraftInput, x_internal_token: str | None = Header(default=None)):
    """Generate an internal proposal-preparation packet from the record selected in n8n."""
    authorize(x_internal_token)
    from processing.proposal_packet import build_packet_from_opportunity
    recent = present_processes([payload.record], retrieved_at=payload.retrievedAt,
                               filters={"id_del_proceso": payload.record.get("id_del_proceso"), "$limit": 1})
    try:
        return build_packet_from_opportunity(recent["items"][0], payload.company, payload.retrievedAt,
                                             database_url=os.environ.get("READ_DATABASE_URL", ""),
                                             documents_dir=Path(os.environ.get("DOCUMENTS_DIR", "/data/documents")))
    except HTTPException:
        raise
    except (KeyError, ValueError):
        raise HTTPException(status_code=422, detail="Faltan datos para preparar el expediente interno") from None
    except Exception:
        raise HTTPException(status_code=503, detail="No fue posible preparar el expediente interno") from None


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
    from processing.company_fit import attach_company_assessments
    service_token = os.environ.get("INTERNAL_WEBHOOK_TOKEN")
    snapshot = company(service_token)
    try:
        company_data = snapshot.get("companyData") or None
        if payload:
            from processing.secop_ingestion import read_manifest
            manifest, rows, _ = read_manifest(Path(os.environ.get("SECOP_SAMPLE_DIR", "/data/raw/secop/procesos")),
                                              payload.manifestFile)
            if manifest["dataset"] != "p6dx-8zbt":
                raise ValueError("El radar requiere un lote de procesos")
            recent = present_processes(rows, retrieved_at=manifest["retrievedAt"], filters=manifest.get("filters", {}))
        else:
            unspsc_codes = extract_company_unspsc_codes(company_data)
            recent = search_processes(limit=50, unspsc_codes=unspsc_codes) if unspsc_codes else latest_processes(20)
        ranking = attach_company_assessments(
            rank_opportunities(recent["items"], snapshot["inventory"], company_data=company_data),
            snapshot,
        )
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


class HistoricalWindow(BaseModel):
    dataset: str = Field(min_length=1, max_length=32)
    start: str = Field(min_length=10, max_length=10)
    end: str = Field(min_length=10, max_length=10)
    pageSize: int = Field(ge=1, le=500)


class HistoricalPage(HistoricalWindow):
    expectedOffset: int = Field(ge=0)
    records: list[dict] = Field(max_length=500)


@app.post("/v1/historico/estado")
def historical_state(payload: HistoricalWindow, x_worker_token: str | None = Header(default=None)):
    authorize_worker(x_worker_token)
    from processing.historical import DownloadError, page_state
    try:
        return page_state(Path(os.environ.get("SECOP_SAMPLE_DIR", "/data/raw/secop/procesos")),
                          payload.dataset, payload.start, payload.end, payload.pageSize)
    except (ValueError, DownloadError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@app.post("/v1/historico/guardar-pagina")
def historical_save_page(payload: HistoricalPage, x_worker_token: str | None = Header(default=None)):
    authorize_worker(x_worker_token)
    from processing.historical import DownloadError, accept_page
    try:
        return accept_page(Path(os.environ.get("SECOP_SAMPLE_DIR", "/data/raw/secop/procesos")),
                           payload.dataset, payload.start, payload.end, payload.pageSize,
                           payload.expectedOffset, payload.records)
    except (ValueError, DownloadError) as exc:
        raise HTTPException(status_code=409 if "cursor cambió" in str(exc) else 422, detail=str(exc)) from None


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
