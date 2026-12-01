"""SECOP Intelligence UI. Business services are accessed through n8n only."""
import base64
from datetime import datetime, timezone
from hashlib import sha256
import html
import os
import re
from urllib.parse import urlencode
from uuid import uuid4

import altair as alt
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

from processing.dashboard_visualizations import (
    chart_from_evidence,
    estimate_project_cost_baseline,
    format_comparables_monthly_rows,
    format_comparables_suppliers_rows,
    proposal_margin_breakdown,
    scenarios_margin_chart_rows,
)
from processing.documents import (
    build_secop_checklist_rows,
    build_secop_presentation_letter,
    render_extraction_report,
    render_internal_draft_zip,
    render_internal_scenario_xlsx,
    render_partial_draft_docx,
    render_partial_draft_pdf,
    render_proposal_packet_xlsx,
)
from processing.secop_templates import (
    render_secop_formato1_docx,
    render_secop_formato1_pdf,
    render_secop_formato3_experiencia_docx,
    render_secop_formato4_financiero_docx,
    render_secop_formato5_parafiscales_docx,
    render_secop_oferta_economica_xlsx,
    render_secop_propuesta_tecnica_docx,
    render_secop_propuesta_tecnica_pdf,
    render_secop_upload_kit_zip,
)
from processing.submission_bundle import build_submission_bundle, submission_checks


BASE_URL = os.environ.get("N8N_BASE_URL", "http://n8n:5678/webhook/v1").rstrip("/")
TOKEN = os.environ.get("INTERNAL_WEBHOOK_TOKEN", "")
TIMEOUT = int(os.environ.get("CHAT_TIMEOUT_SECONDS", "120"))
_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

_BRAND_SVG = (
    '<svg width="36" height="36" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<rect width="36" height="36" rx="10" fill="#0F4C81"/>'
    '<path d="M18 7L27 11.5V18.5C27 23.8 23.1 28.4 18 29.8C12.9 28.4 9 23.8 9 18.5V11.5L18 7Z" '
    'stroke="#E2E8F0" stroke-width="1.8" stroke-linejoin="round"/>'
    '<path d="M14.2 18.3L16.9 21L22.2 15.4" stroke="#2DD4BF" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>'
)

_APP_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: #0F172A;
}
[data-testid="stAppViewContainer"] {
    background-color: #F7F9FC;
}
[data-testid="stSidebar"] {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}
.block-container {
    max-width: 1280px;
    padding-top: 1.5rem;
    padding-bottom: 3rem;
}
[data-testid="stAppDeployButton"], footer {
    display: none;
}
[data-testid="stMetricValue"], [data-testid="stDataFrame"] {
    font-variant-numeric: tabular-nums;
}
[data-testid="stMetricValue"] {
    font-size: 1.3rem !important;
    line-height: 1.25 !important;
}
[data-testid="stMetricValue"] > div {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
}
[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    padding: 0.9rem 1.05rem;
}
[data-testid="stMetricLabel"] {
    color: #475569;
    font-weight: 600;
    font-size: 0.82rem;
}
.secop-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 16px;
    padding: 1rem 1.25rem;
    margin-bottom: 0.85rem;
}
.secop-brand {
    display: flex;
    align-items: center;
    gap: 0.85rem;
}
.secop-brand svg {
    flex-shrink: 0;
}
.secop-brand h1 {
    margin: 0 !important;
    padding: 0 !important;
    font-size: 1.45rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #0F172A;
    line-height: 1.2;
}
.secop-brand p {
    margin: 0.18rem 0 0 0;
    font-size: 0.92rem;
    color: #475569;
}
.secop-session-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    background: #F1F5F9;
    border: 1px solid #CBD5E1;
    color: #1E293B;
    border-radius: 999px;
    padding: 0.35rem 0.78rem;
    font-size: 0.8rem;
    font-weight: 600;
    white-space: nowrap;
}
.secop-dot {
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: #0D9488;
    display: inline-block;
}
.secop-badge {
    display: inline-block;
    border-radius: 999px;
    padding: 0.22rem 0.65rem;
    font-size: 0.78rem;
    font-weight: 600;
    border: 1px solid transparent;
}
.secop-badge-ok { background: #DCFCE7; color: #166534; border-color: #BBF7D0; }
.secop-badge-warn { background: #FEF3C7; color: #92400E; border-color: #FDE68A; }
.secop-badge-muted { background: #F1F5F9; color: #334155; border-color: #CBD5E1; }
.secop-section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    flex-wrap: wrap;
    margin-bottom: 0.4rem;
}
.secop-section-title {
    font-size: 1.04rem;
    font-weight: 700;
    color: #0F172A;
}
.secop-side-card {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.8rem 0.9rem;
    margin-bottom: 0.75rem;
    font-size: 0.86rem;
    color: #1E293B;
}
.secop-side-card strong { color: #0F172A; }
.stTabs [data-baseweb="tab-list"] {
    gap: 0.35rem;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.3rem;
    overflow-x: auto;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 9px;
    padding: 0.5rem 1rem;
    font-weight: 600;
    font-size: 0.9rem;
    color: #334155;
    transition: background-color 180ms ease, color 180ms ease;
}
.stTabs [aria-selected="true"] {
    background: #0F4C81 !important;
    color: #FFFFFF !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    display: none;
}
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
    border-radius: 10px;
    font-weight: 600;
    transition: background-color 160ms ease, border-color 160ms ease;
}
.secop-subnav {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.45rem 0.65rem;
    margin: 0.35rem 0 1rem 0;
}
.secop-subnav-label {
    font-size: 0.78rem;
    font-weight: 600;
    color: #475569;
    margin-right: 0.25rem;
}
.secop-subnav a {
    display: inline-flex;
    align-items: center;
    padding: 0.32rem 0.75rem;
    border-radius: 999px;
    border: 1px solid #E2E8F0;
    background: #F8FAFC;
    color: #1E293B;
    font-size: 0.82rem;
    font-weight: 600;
    text-decoration: none;
    transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
}
.secop-subnav a:hover {
    background: #EFF6FF;
    border-color: #93C5FD;
    color: #0F4C81;
}
.secop-subnav a:focus-visible {
    outline: 2px solid #0F4C81;
    outline-offset: 2px;
}
.secop-anchor {
    display: block;
    scroll-margin-top: 1.25rem;
    height: 1px;
}
.secop-module-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    flex-wrap: wrap;
    margin: 0.9rem 0 0.45rem 0;
    padding-bottom: 0.35rem;
    border-bottom: 1px solid #E2E8F0;
}
.secop-module-title {
    font-size: 1.12rem;
    font-weight: 700;
    color: #0F172A;
    letter-spacing: -0.01em;
}
.secop-module-tag {
    font-size: 0.78rem;
    font-weight: 600;
    color: #0F4C81;
    background: #EFF6FF;
    border: 1px solid #BFDBFE;
    border-radius: 999px;
    padding: 0.18rem 0.65rem;
}
@media (max-width: 768px) {
    .secop-header { flex-direction: column; align-items: flex-start; }
    .block-container { padding-top: 2.2rem; padding-left: 0.85rem; padding-right: 0.85rem; }
}
</style>
"""


def _is_valid_uuid(value) -> bool:
    return isinstance(value, str) and bool(_UUID_RE.fullmatch(value.strip()))


def _read_query_session() -> str | None:
    try:
        raw = st.query_params.get("session")
    except Exception:
        return None
    if isinstance(raw, list):
        raw = raw[0] if raw else None
    return raw.strip().lower() if _is_valid_uuid(raw) else None


def _write_query_session(session_id: str):
    try:
        if _read_query_session() != session_id:
            st.query_params["session"] = session_id
    except Exception:
        pass


def load_persisted_history(session_id: str):
    """Fetch persisted chat turns for a valid sessionId on page reload."""
    if not _is_valid_uuid(session_id):
        return None
    try:
        response = requests.request(
            "GET",
            BASE_URL + "/chat-historial",
            params={"sessionId": session_id},
            headers={"X-Internal-Token": TOKEN},
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return None
    rows = payload.get("messages") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return None
    restored = []
    for row in rows:
        if (
            isinstance(row, dict)
            and row.get("role") in ("user", "assistant")
            and isinstance(row.get("content"), str)
            and row["content"].strip()
        ):
            restored.append({"role": row["role"], "content": row["content"]})
    return restored


def _to_number(value):
    if value in (None, ""):
        return None
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def format_cop(value):
    if value in (None, ""):
        return "No informado"
    amount = _to_number(value)
    if amount is None:
        return str(value)
    return f"${amount:,.0f} COP".replace(",", ".")


def format_cop_range(rng):
    if not isinstance(rng, dict):
        return "No informado"
    low = rng.get("min")
    high = rng.get("max")
    if low in (None, "") and high in (None, ""):
        return "No informado"
    if str(low) == str(high):
        return format_cop(low)
    return f"{format_cop(low)} a {format_cop(high)}"


def format_days_range(rng):
    if not isinstance(rng, dict):
        return "No informado"
    low = rng.get("min")
    high = rng.get("max")
    if low in (None, "") and high in (None, ""):
        return "No informado"
    if str(low) == str(high):
        return f"{low} días"
    return f"{low} a {high} días"


def vigencia_label(value):
    mapping = {
        "vigente": "Vigente",
        "plazo_vencido": "Plazo vencido",
        "no_publicado": "Borrador (no publicado)",
        "cerrado": "Cerrado",
        "indeterminada": "Por confirmar",
    }
    return mapping.get(str(value or "").strip().casefold(), str(value or "Por confirmar"))


def vigencia_badge_html(value):
    label = vigencia_label(value)
    key = str(value or "").strip().casefold()
    css_class = "secop-badge-ok" if key == "vigente" else ("secop-badge-warn" if key in ("indeterminada", "") else "secop-badge-muted")
    return f'<span class="secop-badge {css_class}" translate="no">{html.escape(label)}</span>'


def section_status_badge_html(status):
    key = str(status or "").strip().casefold()
    mapping = {
        "borrador_para_revision_humana": ("secop-badge-ok", "Lista para revisión humana"),
        "ready_for_review": ("secop-badge-ok", "Lista para revisión"),
        "blocked": ("secop-badge-warn", "Requiere requisitos previos"),
        "empty_needs_review": ("secop-badge-muted", "Pendiente de completar"),
    }
    css_class, label = mapping.get(key, ("secop-badge-muted", "Por revisar"))
    return f'<span class="secop-badge {css_class}" translate="no">{html.escape(label)}</span>'


def affinity_display(item):
    points = item.get("affinityPoints")
    fit_label = item.get("fitLabel")
    if isinstance(points, int):
        return f"{fit_label} ({points}/100)" if fit_label else f"{points}/100"
    score = item.get("score")
    if isinstance(score, (int, float)):
        return f"{round(score * 100)}/100"
    return "Sin calcular"


def _format_section_source(source):
    src = str(source.get("source") or "Fuente")
    if src.startswith("empresa:"):
        src = "Empresa (" + src.split(":", 1)[1] + ")"
    elif src == "pliego_versionado":
        src = "Pliego oficial"
    parts = [src]
    if source.get("page") is not None:
        parts.append(f"pág. {source['page']}")
    if source.get("recordId"):
        parts.append(str(source["recordId"]))
    return " · ".join(parts)


def call(method, path, **kwargs):
    try:
        response = requests.request(
            method,
            BASE_URL + path,
            headers={"X-Internal-Token": TOKEN},
            timeout=TIMEOUT,
            **kwargs,
        )
        response.raise_for_status()
        return response.json()
    except requests.Timeout:
        st.error("La solicitud tardó demasiado. Inténtalo nuevamente.")
    except requests.HTTPError as exc:
        message = "El servicio no pudo completar la solicitud."
        try:
            detail = exc.response.json().get("error", {})
            if isinstance(detail, dict) and isinstance(detail.get("message"), str):
                message = detail["message"]
        except (ValueError, AttributeError):
            pass
        st.error(message)
    except (requests.RequestException, ValueError):
        st.error("No fue posible consultar el servicio. Verifica que los workflows estén activos.")
    return None


st.set_page_config(page_title="SECOP Intelligence", layout="wide", initial_sidebar_state="expanded")
st.markdown(_APP_CSS, unsafe_allow_html=True)

if "session_id" not in st.session_state:
    existing_sid = _read_query_session()
    if existing_sid:
        st.session_state.session_id = existing_sid
        restored = load_persisted_history(existing_sid)
        st.session_state.messages = restored if isinstance(restored, list) else []
        if restored:
            st.session_state.session_restored = True
    else:
        fresh_sid = str(uuid4())
        st.session_state.session_id = fresh_sid
        st.session_state.messages = []
        _write_query_session(fresh_sid)
else:
    _write_query_session(st.session_state.session_id)

short_session = html.escape(str(st.session_state.session_id)[:8])
st.markdown(
    f'<div class="secop-header" translate="no">'
    f'  <div class="secop-brand">'
    f'    {_BRAND_SVG}'
    f'    <div>'
    f'      <h1>SECOP Intelligence</h1>'
    f'      <p>Encuentra oportunidades afines a tu empresa, analiza evidencias y prepara propuestas con control humano.</p>'
    f'    </div>'
    f'  </div>'
    f'  <div class="secop-session-chip"><span class="secop-dot"></span>Sesión · {short_session}</div>'
    f'</div>',
    unsafe_allow_html=True,
)


def clear_draft():
    st.session_state.pop("draft", None)
    st.session_state.pop("draft_outdated_by_addendum", None)
    st.session_state.pop("registration", None)
    st.session_state.pop("registration_key", None)
    st.session_state.pop("registration_receipt", None)
    st.session_state.pop("last_scenario_result", None)
    st.session_state.pop("last_scenario_inputs", None)
    st.session_state.pop("last_scenarios_comparison", None)
    st.session_state.pop("sim_synced_process_id", None)
    st.session_state.pop("sim_using_baseline_estimate", None)


def _apply_active_project_to_simulator(offer) -> dict | None:
    """Scale simulator cost, price, budget, and liquidity fields to the active process."""
    if not isinstance(offer, dict):
        return None
    baseline = estimate_project_cost_baseline(offer.get("budgetCop"))
    if not baseline:
        return None
    st.session_state["sim_direct"] = baseline["directCop"]
    st.session_state["sim_indirect"] = baseline["indirectCop"]
    st.session_state["sim_contingency"] = baseline["contingencyRate"]
    st.session_state["sim_price"] = baseline["priceCop"]
    st.session_state["sim_comp_direct"] = baseline["directCop"]
    st.session_state["sim_comp_indirect"] = baseline["indirectCop"]
    st.session_state["sim_comp_contingency"] = baseline["contingencyRate"]
    st.session_state["sim_budget"] = baseline["budgetCop"]

    liq_max_num = _to_number(
        (((offer.get("companyAssessment") or {}).get("dimensions") or {}).get("finances") or {})
        .get("liquidityCopRange", {})
        .get("max")
    )
    if liq_max_num is not None and liq_max_num >= 0:
        liq_int = int(round(liq_max_num))
        st.session_state["sim_cash"] = liq_int
        st.session_state["sim_cash_known"] = True
        st.session_state["sim_comp_cash"] = liq_int
        st.session_state["sim_comp_cash_known"] = True

    st.session_state["sim_synced_process_id"] = str(offer.get("processId") or offer.get("draftId") or "__active__")
    st.session_state["sim_using_baseline_estimate"] = True
    st.session_state.pop("last_scenario_result", None)
    st.session_state.pop("last_scenario_inputs", None)
    st.session_state.pop("last_scenarios_comparison", None)
    return baseline


def render_compliance_matrix(matrix, title="Matriz de cumplimiento Pliego ↔ Empresa"):
    """Render per-requirement coverage against declared company records."""
    if not isinstance(matrix, dict):
        return
    rows = matrix.get("rows") or []
    summary = matrix.get("summary") or {}
    st.subheader(title)
    if matrix.get("warning"):
        st.caption(str(matrix["warning"]))
    k = st.columns(3)
    k[0].metric("Requisitos detectados", summary.get("total", len(rows)))
    k[1].metric("Con respaldo declarado", summary.get("withDeclaredSupport", 0))
    k[2].metric(
        "Soporte externo / por verificar",
        int(summary.get("externalDocumentRequired", 0)) + int(summary.get("toVerify", 0)),
    )
    if rows:
        coverage_labels = {
            "respaldo_parcial_declarado": "Respaldo parcial declarado",
            "requiere_soporte_externo": "Requiere soporte externo",
            "por_verificar": "Por verificar",
        }
        formatted = [
            {
                "Pág.": r.get("page"),
                "Categoría": r.get("category"),
                "Cobertura": coverage_labels.get(r.get("coverage"), r.get("coverage")),
                "Evidencia empresarial": r.get("companyEvidence"),
                "Requisito / fragmento": r.get("fragment"),
            }
            for r in rows
        ]
        st.dataframe(formatted, hide_index=True, use_container_width=True)
    else:
        st.info("No se detectaron requisitos estructurados para cruzar en este documento.")


def _grounded_process_ids_from_message(message: dict) -> list[str]:
    """Extract unique valid CO1.REQ.* process IDs backed by structured tool evidence."""
    found: list[str] = []
    pattern = re.compile(r"^CO1\.REQ\.[0-9]{1,20}$", re.I)

    def _add(candidate):
        if isinstance(candidate, str):
            clean = candidate.strip().upper()
            if pattern.fullmatch(clean) and clean not in found:
                found.append(clean)

    for ev in message.get("evidence") or []:
        if not isinstance(ev, dict):
            continue
        _add(ev.get("processId"))
        for container in (ev, ev.get("raw")):
            if not isinstance(container, dict):
                continue
            _add(container.get("processId"))
            for item in container.get("items") or []:
                if isinstance(item, dict):
                    _add(item.get("processId"))
        if len(found) >= 3:
            break
    return found[:3]


def clear_reviewer():
    for key in (
        "review_auth",
        "review_expires_at",
        "registration",
        "registration_key",
        "registration_receipt",
        "saved_registrations",
    ):
        st.session_state.pop(key, None)


def reviewer_login(form_key):
    with st.form(form_key, clear_on_submit=True):
        password = st.text_input("Contraseña del aprobador local", type="password")
        submitted = st.form_submit_button("Iniciar sesión")
    if submitted:
        result = call("POST", "/aprobacion-login", json={
            "sessionId": st.session_state.session_id,
            "password": password,
        })
        if result and result.get("token"):
            st.session_state.review_auth = result["token"]
            st.session_state.review_expires_at = result.get("expiresAt")
            st.rerun()


def reviewer_logout():
    result = call("POST", "/aprobacion-salir", json={
        "sessionId": st.session_state.session_id,
        "sessionToken": st.session_state.review_auth,
    })
    clear_reviewer()
    if result is None:
        st.session_state.logout_unconfirmed = True
    st.rerun()


def new_conversation():
    """Start an isolated session and discard the previous session's UI context."""
    revoked = True
    token = st.session_state.get("review_auth")
    if token:
        result = call("POST", "/aprobacion-salir", json={
            "sessionId": st.session_state.session_id,
            "sessionToken": token,
        })
        revoked = bool(result and result.get("signedOut"))
    for key in list(st.session_state):
        del st.session_state[key]
    fresh_sid = str(uuid4())
    st.session_state.session_id = fresh_sid
    st.session_state.messages = []
    _write_query_session(fresh_sid)
    if not revoked:
        st.session_state.logout_unconfirmed = True


def render_comparables(draft):
    market = draft.get("historicalComparables") or {}
    if market.get("status") != "ok":
        return
    contracts = market.get("contracts", {})
    suppliers = contracts.get("topAwardedSuppliers", {})
    monthly = contracts.get("monthlyAwards", {})
    with st.expander("Adjudicatarios anteriores y evolución mensual", expanded=False):
        st.caption("Resumen histórico de SECOP filtrado por código UNSPSC y tipo de contrato. Es descriptivo de mercado; no es recomendación ni probabilidad de adjudicación.")
        supplier_period = suppliers.get("period", {})
        st.markdown(f"**Top adjudicatarios anteriores** · período {supplier_period.get('startInclusive')} a {supplier_period.get('endExclusive')}")
        st.caption(
            "Cada fila muestra un proveedor que ya ganó contratos en esta categoría, cuántos contratos obtuvo, el valor mediano por contrato y el acumulado total adjudicado (COP). "
            f"Fuente: {suppliers.get('source') or 'No informada'}"
        )
        supplier_rows = format_comparables_suppliers_rows(suppliers.get("aggregateRows"))
        if supplier_rows:
            st.dataframe(supplier_rows, hide_index=True, use_container_width=True)
        else:
            st.info("No hay adjudicatarios agregados para esta cohorte.")

        monthly_period = monthly.get("period", {})
        st.markdown(f"**Evolución mensual de contratos firmados** · período {monthly_period.get('startInclusive')} a {monthly_period.get('endExclusive')}")
        st.caption(
            "Eje horizontal (X): mes de firma del contrato (AAAA-MM) · Eje vertical (Y): cantidad de contratos adjudicados en ese mes. "
            f"Pasa el cursor sobre cada punto para ver el valor mediano y el monto total mensual. Fuente: {monthly.get('source') or 'No informada'}"
        )
        monthly_rows = format_comparables_monthly_rows(monthly.get("aggregateRows"))
        if monthly_rows:
            monthly_df = pd.DataFrame(monthly_rows)
            base = alt.Chart(monthly_df).encode(
                x=alt.X(
                    "Mes:N",
                    title="Mes de firma del contrato (AAAA-MM)",
                    sort=alt.SortField("Periodo", order="ascending"),
                    axis=alt.Axis(labelAngle=-40, labelLimit=120),
                ),
                y=alt.Y(
                    "Contratos firmados:Q",
                    title="Cantidad de contratos adjudicados",
                    scale=alt.Scale(zero=True, nice=True),
                    axis=alt.Axis(tickMinStep=1, format="d"),
                ),
                tooltip=[
                    alt.Tooltip("Mes:N", title="Mes (AAAA-MM)"),
                    alt.Tooltip("Contratos firmados:Q", title="Contratos firmados"),
                    alt.Tooltip("Valor mediano:N", title="Valor mediano / contrato"),
                    alt.Tooltip("Monto total mensual:N", title="Monto total mensual"),
                ],
            )
            area = base.mark_area(color="#DBEAFE", opacity=0.45)
            line = base.mark_line(color="#0F4C81", strokeWidth=2.4)
            points = base.mark_circle(color="#0D9488", size=58)
            st.altair_chart(
                alt.layer(area, line, points).properties(
                    height=280,
                    title="Contratos adjudicados por mes en esta categoría UNSPSC",
                ),
                use_container_width=True,
            )
            display_monthly = [
                {
                    "Mes (AAAA-MM)": r["Mes"],
                    "Contratos firmados": r["Contratos firmados"],
                    "Valor mediano por contrato (COP)": r["Valor mediano"],
                    "Monto total mensual (COP)": r["Monto total mensual"],
                }
                for r in monthly_rows
            ]
            st.dataframe(display_monthly, hide_index=True, use_container_width=True)
        else:
            st.info("No hay contratos con fecha de firma en el período.")


def render_registration_panel(draft):
    st.subheader("Registrar para seguimiento")
    st.caption("El agente prepara la intención, pero la escritura solo ocurre tras autenticación y confirmación explícita. No presenta oferta en SECOP.")
    if "review_auth" not in st.session_state:
        reviewer_login("approval_login")
        return
    if st.button("Cerrar sesión del aprobador"):
        reviewer_logout()
    if "registration" not in st.session_state:
        if st.button("Preparar registro para revisión"):
            prepare_id = st.session_state.setdefault("registration_key", str(uuid4()))
            result = call("POST", "/aprobacion-preparar", json={
                "sessionId": st.session_state.session_id,
                "sessionToken": st.session_state.review_auth,
                "prepareId": prepare_id,
                "processId": draft["processId"],
            })
            if result:
                st.session_state.registration = result
                st.rerun()
        return
    registration = st.session_state.registration
    st.info("Revisa esta versión y sus datos faltantes antes de registrar.")
    st.json(registration["draft"])
    st.caption("La acción vence: " + registration["expiresAt"])
    if "registration_receipt" in st.session_state:
        st.success("Registro confirmado para seguimiento.")
        st.json(st.session_state.registration_receipt)
        return
    checked = st.checkbox("He revisado el borrador parcial y confirmo su registro para seguimiento.")
    if st.button("Confirmar registro", disabled=not checked) and checked:
        result = call("POST", "/chat-control", json={
            "sessionId": st.session_state.session_id,
            "requestId": str(uuid4()),
            "chatInput": "Confirmar registro revisado",
            "approval": {
                "sessionToken": st.session_state.review_auth,
                "actionId": registration["actionId"],
                "proposalId": registration["proposalId"],
                "version": registration["version"],
                "contentHash": registration["contentHash"],
                "idempotencyKey": registration["idempotencyKey"],
                "confirmed": True,
            },
        })
        receipt = result.get("registrationReceipt") if isinstance(result, dict) else None
        if (
            isinstance(receipt, dict)
            and receipt.get("receiptId")
            and receipt.get("proposalId") == registration["proposalId"]
            and receipt.get("version") == registration["version"]
        ):
            st.session_state.registration_receipt = receipt
            st.session_state.pop("saved_registrations", None)
            st.rerun()
        else:
            st.warning("No se recibió confirmación verificable. Consulta Registros antes de reintentar.")


def _escape_md_dollars(text: str) -> str:
    """Prevent paired '$' currency symbols from triggering Streamlit KaTeX math mode."""
    return re.sub(r"(?<!\\)\$", r"\\$", str(text))


def _render_module_header(title: str, tag: str | None = None, anchor_id: str | None = None):
    """Render an anchored section divider with optional status badge."""
    anchor_html = f'<span id="{html.escape(anchor_id)}" class="secop-anchor"></span>' if anchor_id else ""
    tag_html = f'<span class="secop-module-tag">{html.escape(tag)}</span>' if tag else ""
    st.markdown(
        f'{anchor_html}'
        f'<div class="secop-module-header">'
        f'  <span class="secop-module-title">{html.escape(title)}</span>'
        f'  {tag_html}'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_proposal_margin_charts(result, *, min_margin=None, direct=None, indirect=None, offer=None):
    """Render KPI metrics and Altair bar charts for the evaluated proposal margin."""
    budget_cop = offer.get("budgetCop") if isinstance(offer, dict) else None
    process_id = offer.get("processId") if isinstance(offer, dict) else None
    breakdown = proposal_margin_breakdown(
        result,
        min_margin=min_margin,
        direct=direct,
        indirect=indirect,
        budget_cop=budget_cop,
        process_id=process_id,
    )
    if not breakdown:
        st.json(result)
        return

    kpis = st.columns(4)
    kpis[0].metric("Precio ofertado", format_cop(breakdown["priceCop"]))
    kpis[1].metric("Costo total supuesto", format_cop(breakdown["costCop"]))
    kpis[2].metric("Utilidad estimada", format_cop(breakdown["profitCop"]))
    delta_label = (
        f"{breakdown['marginDeltaPp']:+.1f} pp vs. mín."
        if breakdown["marginDeltaPp"] is not None
        else None
    )
    kpis[3].metric(
        "Margen de la propuesta",
        f"{breakdown['marginPct']:.1f}%",
        delta=delta_label,
        delta_color="normal" if breakdown["meetsMinMargin"] else "inverse",
    )

    if breakdown["financialFeasible"]:
        st.success(
            f"Margen ({breakdown['marginPct']:.1f}%) y caja cumplen los supuestos declarados."
            + (
                f" El precio representa {breakdown['budgetUtilizationPct']:.1f}% del presupuesto oficial."
                if breakdown["budgetUtilizationPct"] is not None
                else ""
            )
        )
    else:
        reasons_txt = " · ".join(breakdown["reasons"]) if breakdown["reasons"] else "Requiere verificación financiera"
        st.warning(f"Observaciones del escenario: {reasons_txt}.")

    left_chart, right_chart = st.columns(2)
    with left_chart:
        margin_df = pd.DataFrame(breakdown["marginComparisonRows"])
        margin_df["Etiqueta"] = margin_df["Porcentaje"].map(lambda v: f"{v:.1f}%")
        base_margin = alt.Chart(margin_df).encode(
            x=alt.X("Indicador:N", title=None, sort=None, axis=alt.Axis(labelAngle=0, labelLimit=220)),
            y=alt.Y(
                "Porcentaje:Q",
                title="Margen (%)",
                scale=alt.Scale(zero=True, nice=True, padding=10),
            ),
            tooltip=[
                alt.Tooltip("Indicador:N"),
                alt.Tooltip("Porcentaje:Q", title="Margen (%)", format=".2f"),
                alt.Tooltip("Estado:N"),
            ],
        )
        margin_bars = base_margin.mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=56).encode(
            color=alt.Color(
                "Estado:N",
                scale=alt.Scale(
                    domain=["Cumple", "Bajo mínimo", "Referencia"],
                    range=["#0D9488", "#DC2626", "#94A3B8"],
                ),
                legend=alt.Legend(orient="bottom", title=None),
            )
        )
        margin_labels = base_margin.mark_text(dy=-8, fontWeight=700, color="#0F172A").encode(text="Etiqueta:N")
        margin_layers = [margin_bars, margin_labels]
        if breakdown["minMarginPct"] is not None:
            margin_layers.append(
                alt.Chart(pd.DataFrame([{"umbral": breakdown["minMarginPct"]}]))
                .mark_rule(color="#D97706", strokeDash=[5, 4], strokeWidth=2)
                .encode(y="umbral:Q")
            )
        st.altair_chart(
            alt.layer(*margin_layers).properties(height=255, title="Margen de la propuesta vs. mínimo (%)"),
            use_container_width=True,
        )

    with right_chart:
        cost_df = pd.DataFrame(breakdown["costBreakdownRows"])
        profit_color = "#0D9488" if breakdown["profitCop"] >= 0 else "#DC2626"
        cost_base = alt.Chart(cost_df).encode(
            y=alt.Y("Concepto:N", title=None, sort=None, axis=alt.Axis(labelLimit=160)),
            x=alt.X("Monto COP:Q", title="Valor (COP)", scale=alt.Scale(zero=True, nice=True)),
            tooltip=[
                alt.Tooltip("Concepto:N"),
                alt.Tooltip("Monto COP:Q", title="Valor COP", format=",.0f"),
                alt.Tooltip("Porcentaje precio:Q", title="% del precio", format=".1f"),
            ],
        )
        cost_bars = cost_base.mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=28).encode(
            color=alt.Color(
                "Concepto:N",
                scale=alt.Scale(
                    domain=["Costos directos", "Costos indirectos", "Costo base", "Contingencia", "Utilidad (Margen)"],
                    range=["#0F4C81", "#64748B", "#0F4C81", "#D97706", profit_color],
                ),
                legend=None,
            )
        )
        st.altair_chart(
            cost_bars.properties(height=255, title="Composición del precio ofertado (COP)"),
            use_container_width=True,
        )

    act_col, json_col = st.columns([1.2, 2])
    with act_col:
        st.download_button(
            "Descargar escenario interno XLSX",
            render_internal_scenario_xlsx(result),
            file_name="escenario_interno.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="sim_download_xlsx",
        )
    with json_col:
        with st.expander("Ver detalle técnico del cálculo (JSON)", expanded=False):
            st.json(result)


def render_scenarios_comparison_charts(data, *, min_margin=None):
    """Render ranked strategy highlights, Altair bar chart of scenario margins, and table."""
    if not isinstance(data, dict):
        return
    if data.get("reason"):
        st.warning(data["reason"])
    scenarios = data.get("scenarios", [])
    if scenarios:
        st.subheader("Resultados de la comparación")
        if data.get("ranked"):
            best = scenarios[0]
            st.success("Mejor posición según los pesos de esta estrategia. No representa una probabilidad de adjudicación.")
            metrics = st.columns(4)
            metrics[0].metric("Precio", format_cop(best.get("priceCop")))
            metrics[1].metric("Utilidad", format_cop(best.get("profitCop")))
            metrics[2].metric("Margen", f"{float(best['margin']):.1%}")
            metrics[3].metric("Liquidez", "Suficiente" if best.get("financialFeasible") else "Insuficiente")
        else:
            st.info("Se muestran escenarios factibles y no factibles; falta evidencia para ordenarlos por competitividad.")

        chart_rows = scenarios_margin_chart_rows(
            scenarios,
            min_margin=min_margin,
            ranked=bool(data.get("ranked")),
        )
        if chart_rows:
            comp_df = pd.DataFrame(chart_rows)
            comp_base = alt.Chart(comp_df).encode(
                x=alt.X(
                    "Precio:N",
                    title="Precio ofertado (COP)",
                    sort=alt.SortField("Orden", order="ascending"),
                    axis=alt.Axis(labelAngle=-28),
                ),
                y=alt.Y("Margen (%):Q", title="Margen (%)", scale=alt.Scale(zero=True)),
                tooltip=[
                    alt.Tooltip("Precio COP:Q", title="Precio COP", format=",.0f"),
                    alt.Tooltip("Costo COP:Q", title="Costo COP", format=",.0f"),
                    alt.Tooltip("Utilidad COP:Q", title="Utilidad COP", format=",.0f"),
                    alt.Tooltip("Margen (%):Q", title="Margen (%)", format=".2f"),
                    alt.Tooltip("Liquidez:N"),
                    alt.Tooltip("Estado:N"),
                ],
            )
            comp_bars = comp_base.mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
                color=alt.Color(
                    "Estado:N",
                    scale=alt.Scale(
                        domain=["Mejor estrategia", "Factible", "Revisar"],
                        range=["#0F4C81", "#0D9488", "#CBD5E1"],
                    ),
                    legend=alt.Legend(orient="top", title=None),
                )
            )
            comp_layers = [comp_bars]
            min_num = _to_number(min_margin)
            if min_num is not None and 0 <= min_num < 1:
                comp_layers.append(
                    alt.Chart(pd.DataFrame([{"umbral": round(min_num * 100, 2)}]))
                    .mark_rule(color="#D97706", strokeDash=[5, 4], strokeWidth=2)
                    .encode(y="umbral:Q")
                )
            st.altair_chart(
                alt.layer(*comp_layers).properties(height=275, title="Margen (%) por nivel de precio comparado"),
                use_container_width=True,
            )
            display_cols = ["Precio COP", "Costo COP", "Utilidad COP", "Margen (%)", "Liquidez", "Estado", "Puntaje"]
            st.dataframe(comp_df[display_cols], hide_index=True, use_container_width=True)
        else:
            st.dataframe(scenarios, hide_index=True, use_container_width=True)

    with st.expander("Cómo se calculan y límites", expanded=False):
        st.caption("La estrategia pondera margen, posición del precio dentro del rango y riesgo informado. No incorpora pliegos, costos no declarados ni probabilidad de ganar.")
        for assumption in data.get("assumptions", []):
            st.write("• " + assumption)


def render_proposal_executive_view(offer):
    """Render an easy-to-scan executive summary, KPIs, exports, and company readiness check."""
    official = offer.get("officialCheck") or {}
    assessment = offer.get("companyAssessment") or {}
    dims = assessment.get("dimensions", {}) if isinstance(assessment, dict) else {}
    finance = dims.get("finances", {})
    capacity = dims.get("operationalCapacity", {})
    experience = dims.get("experience", {})
    docs_info = offer.get("documentRequirements") or {}

    if offer.get("syntheticCompany") or offer.get("syntheticDemo"):
        st.warning("Demostración con datos ficticios. No acredita la capacidad de una empresa real.")

    with st.container(border=True):
        title = html.escape(str(offer.get("title") or "Proceso sin título"))
        pid = html.escape(str(offer.get("processId") or "Sin ID"))
        badge = vigencia_badge_html(offer.get("vigency") or official.get("status"))
        st.markdown(f"### {pid} — {title} {badge}", unsafe_allow_html=True)
        deadline = official.get("deadlineAt") or offer.get("deadlineAt") or "No informada"
        entity = offer.get("entity") or "No informada"
        st.caption(f"Entidad: {entity} · Cierre oficial: {deadline} · Estado en SECOP: {offer.get('sourceStatus') or official.get('sourceStatus') or 'No informado'}")
        if offer.get("sourceUrl"):
            st.caption("Enlace oficial SECOP: " + str(offer["sourceUrl"]))

    budget_val = _to_number(offer.get("budgetCop"))
    limit_max = _to_number((finance.get("projectLimitCopRange") or {}).get("max"))
    liq_max = _to_number((finance.get("liquidityCopRange") or {}).get("max"))
    if budget_val is not None and limit_max is not None:
        if limit_max >= budget_val and (liq_max is None or liq_max >= budget_val * 0.25):
            fin_fit = "Límite cubre presupuesto"
        elif limit_max >= budget_val:
            fin_fit = "Límite ok · liq. ajustada"
        else:
            fin_fit = "Supera límite"
    else:
        fin_fit = "Por verificar"

    exact_exp = experience.get("declaredRecordsWithExactUnspsc", 0)
    people = capacity.get("declaredPeopleAcrossRows", 0)

    kpis = st.columns(4)
    kpis[0].metric("Presupuesto oficial", format_cop(offer.get("budgetCop")))
    kpis[1].metric("Vigencia oficial", vigencia_label(offer.get("vigency") or official.get("status")))
    kpis[2].metric("Capacidad financiera", fin_fit)
    kpis[3].metric("Respaldo técnico", f"{exact_exp} exp. · {people} pers.")

    st.caption("Exportables rápidos del expediente interno (para revisión antes de cargar al portal SECOP II):")
    dl_cols = st.columns(4)
    dl_cols[0].download_button(
        "Descargar contenido editable DOCX",
        render_partial_draft_docx(offer),
        file_name="propuesta_para_revisar.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        key="offer_download_docx",
        use_container_width=True,
    )
    dl_cols[1].download_button(
        "Descargar borrador PDF",
        render_partial_draft_pdf(offer),
        file_name="borrador_parcial_interno.pdf",
        mime="application/pdf",
        key="offer_download_pdf",
        use_container_width=True,
    )
    dl_cols[2].download_button(
        "Descargar evaluación XLSX",
        render_proposal_packet_xlsx(offer),
        file_name="evaluacion_interna.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="offer_download_xlsx",
        use_container_width=True,
    )
    dl_cols[3].download_button(
        "Descargar expediente ZIP",
        render_internal_draft_zip(offer),
        file_name="expediente_interno_preparacion.zip",
        mime="application/zip",
        key="offer_download_internal_zip",
        use_container_width=True,
    )

    scenario_ctx = st.session_state.get("last_scenario_result")
    proc_slug = re.sub(r"[^A-Za-z0-9._-]+", "_", str(offer.get("processId") or "SECOP")).strip("_") or "SECOP"
    with st.container(border=True):
        st.markdown("**Plantillas profesionales listas para diligenciar y cargar en SECOP II (Colombia Compra Eficiente)**")
        st.caption(
            "Separadas estrictamente por sobres de SECOP II: Sobre 1 Jurídico (Formatos 1, 3, 4 y 5), Sobre 1 Técnico (sin precios) y Sobre 2 Económico (Excel con fórmulas e IVA)."
        )
        st.download_button(
            "Descargar Kit Completo SECOP II (ZIP por Sobres)",
            render_secop_upload_kit_zip(offer, scenario=scenario_ctx),
            file_name=f"kit_secop2_{proc_slug}.zip",
            mime="application/zip",
            key="offer_download_secop_kit_zip",
            type="primary",
            use_container_width=True,
        )
        s1_cols = st.columns(5)
        s1_cols[0].download_button(
            "Formato 1 Carta (DOCX)",
            render_secop_formato1_docx(offer),
            file_name=f"Formato_1_Carta_{proc_slug}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="offer_dl_secop_f1_docx",
            use_container_width=True,
        )
        s1_cols[1].download_button(
            "Formato 1 Carta (PDF)",
            render_secop_formato1_pdf(offer),
            file_name=f"Formato_1_Carta_{proc_slug}.pdf",
            mime="application/pdf",
            key="offer_dl_secop_f1_pdf",
            use_container_width=True,
        )
        s1_cols[2].download_button(
            "Formato 3 Experiencia (DOCX)",
            render_secop_formato3_experiencia_docx(offer),
            file_name=f"Formato_3_Experiencia_{proc_slug}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="offer_dl_secop_f3_docx",
            use_container_width=True,
        )
        s1_cols[3].download_button(
            "Formato 4 Financiero (DOCX)",
            render_secop_formato4_financiero_docx(offer),
            file_name=f"Formato_4_Financiero_RUP_{proc_slug}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="offer_dl_secop_f4_docx",
            use_container_width=True,
        )
        s1_cols[4].download_button(
            "Formato 5 Parafiscales (DOCX)",
            render_secop_formato5_parafiscales_docx(offer),
            file_name=f"Formato_5_Parafiscales_{proc_slug}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="offer_dl_secop_f5_docx",
            use_container_width=True,
        )
        s2_cols = st.columns(3)
        s2_cols[0].download_button(
            "Sobre 1 · Propuesta Técnica (DOCX)",
            render_secop_propuesta_tecnica_docx(offer),
            file_name=f"Propuesta_Tecnica_Sobre1_{proc_slug}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="offer_dl_secop_tech_docx",
            use_container_width=True,
        )
        s2_cols[1].download_button(
            "Sobre 1 · Propuesta Técnica (PDF)",
            render_secop_propuesta_tecnica_pdf(offer),
            file_name=f"Propuesta_Tecnica_Sobre1_{proc_slug}.pdf",
            mime="application/pdf",
            key="offer_dl_secop_tech_pdf",
            use_container_width=True,
        )
        s2_cols[2].download_button(
            "Sobre 2 · Oferta Económica (XLSX)",
            render_secop_oferta_economica_xlsx(offer, scenario=scenario_ctx),
            file_name=f"Oferta_Economica_Sobre2_{proc_slug}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="offer_dl_secop_econ_xlsx",
            use_container_width=True,
        )

    diag_left, diag_right = st.columns(2)
    with diag_left:
        with st.container(border=True):
            st.markdown("**Respaldo empresarial declarado**")
            st.write(_escape_md_dollars(
                f"• **Finanzas ({finance.get('latestPeriod') or 'Sin corte'}):** "
                f"liquidez {format_cop_range(finance.get('liquidityCopRange'))} · "
                f"límite por proyecto {format_cop_range(finance.get('projectLimitCopRange'))}."
            ))
            st.write(
                f"• **Capacidad operativa ({capacity.get('latestPeriod') or 'Sin corte'}):** "
                f"{people} personas en {capacity.get('currentCapacityRecords', 0)} registros · "
                f"inicio mínimo {format_days_range(capacity.get('earliestStartDaysRange'))}."
            )
            roles = [str(r) for r in (capacity.get("declaredRoles") or []) if r]
            if roles:
                st.caption("Roles principales: " + ", ".join(roles[:4]) + (f" (+{len(roles) - 4} más)" if len(roles) > 4 else ""))
            unspsc = experience.get("opportunityUnspsc") or "No identificado"
            in_profile = "Sí" if experience.get("profileDeclaresExactUnspsc") else "No"
            st.write(
                f"• **Experiencia UNSPSC ({unspsc}):** "
                f"{exact_exp} contratos exactos de {experience.get('declaredRecordsTotal', 0)} · "
                f"código en perfil: {in_profile}."
            )
            for example in (experience.get("matchingExamples") or [])[:3]:
                if isinstance(example, dict):
                    st.caption(f"  – {example.get('service')} ({example.get('start')} a {example.get('end')} · {example.get('actStatus')})")
            st.write(f"• **Pliegos oficiales:** {docs_info.get('warning') or docs_info.get('status') or 'Sin cargar'}")

    with diag_right:
        with st.container(border=True):
            st.markdown("**Brechas y verificaciones antes de ofertar**")
            gaps = list(offer.get("missingFields") or [])
            for extra in offer.get("narrativeGaps") or []:
                if extra not in gaps:
                    gaps.append(extra)
            for extra in assessment.get("missingEvidence") or []:
                if extra not in gaps:
                    gaps.append(extra)
            if gaps:
                for gap in gaps:
                    st.write("• " + str(gap))
            else:
                st.info("No se registraron vacíos adicionales; validar pliegos oficiales completos.")
            st.caption("Control de envío: expediente exclusivamente interno; nunca presenta ofertas automáticas en SECOP.")

    if isinstance(offer.get("requirementMatrix"), dict) and offer["requirementMatrix"].get("rows"):
        render_compliance_matrix(offer["requirementMatrix"], title="Cruce automático Pliegos cargados ↔ Empresa")


def render_proposal_secop_sections(offer):
    """Render SECOP II presentation structure, Formato 1 letter, drafted blocks, and comparables."""
    st.subheader("Estructura oficial de presentación SECOP II")
    st.caption("Mapa de lo que exige Colombia Compra Eficiente: Formato 1, requisitos habilitantes (Bloque A), oferta técnica (Bloque B) y oferta económica (Bloque C).")
    st.dataframe(build_secop_checklist_rows(offer), hide_index=True, use_container_width=True, key="secop_checklist_table")

    with st.expander("Formato 1 · Carta de presentación de la oferta (modelo CCE)", expanded=False):
        letter = build_secop_presentation_letter(offer)
        st.text(letter)
        st.download_button(
            "Descargar Carta Formato 1 (.txt)",
            letter.encode("utf-8"),
            file_name="formato1_carta_presentacion.txt",
            mime="text/plain",
            key="offer_download_letter",
        )

    sections = offer.get("proposalSections") or []
    ready_count = sum(1 for s in sections if str(s.get("content") or "").strip())
    _render_module_header(
        "Bloques B y C · Propuesta estructurada para revisión",
        tag=f"{ready_count}/{len(sections)} secciones con respaldo" if sections else "Sin redacción",
    )
    st.caption("En SECOP II la oferta técnica no debe incluir precios ni valores económicos para no vulnerar la reserva de la oferta económica.")
    if sections:
        for section in sections:
            with st.container(border=True):
                sec_title = html.escape(str(section.get("title") or "Sección"))
                sec_badge = section_status_badge_html(section.get("status"))
                st.markdown(
                    f'<div class="secop-section-head">'
                    f'<span class="secop-section-title">{sec_title}</span>{sec_badge}'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                content_text = str(section.get("content") or "").strip()
                if content_text:
                    st.markdown(_escape_md_dollars(content_text))
                else:
                    st.info(str(section.get("reason") or "Pendiente de redacción o verificación de requisitos previos."))
                sources = [s for s in (section.get("sources") or []) if isinstance(s, dict)]
                if sources:
                    st.caption("Fuentes verificadas: " + " | ".join(_format_section_source(s) for s in sources))
    else:
        st.info("Aún no hay secciones narrativas generadas. Pulsa «Consultar y preparar propuesta» o revisa los motivos anteriores.")

    render_comparables(offer)


expires_at = st.session_state.get("review_expires_at")
if expires_at and datetime.fromisoformat(expires_at) <= datetime.now(timezone.utc):
    clear_reviewer()

if st.session_state.get("chat_offer_handoff"):
    st.session_state.offer_process_id = st.session_state.pop("chat_offer_handoff")

with st.sidebar:
    st.subheader("Guía rápida")
    active_draft = st.session_state.get("draft")
    active_process = html.escape(str(active_draft.get("processId") or "Ninguna")) if active_draft else "Ninguna"
    approver_state = "Sesión activa" if st.session_state.get("review_auth") else "Sin iniciar sesión"
    msg_count = len(st.session_state.get("messages", []))
    st.markdown(
        f'<div class="secop-side-card" translate="no">'
        f'<strong>Estado de la sesión</strong><br/>'
        f'Conversación: {msg_count} mensajes<br/>'
        f'Propuesta activa: {active_process}<br/>'
        f'Aprobador local: {approver_state}'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="secop-side-card">'
        '<strong>Flujo en 4 pestañas</strong><br/>'
        '1. <em>Oportunidades</em>: busca licitaciones afines y alertas.<br/>'
        '2. <em>Asistente</em>: consulta en lenguaje natural o prepara propuestas.<br/>'
        '3. <em>Propuestas</em>: revisa el análisis ejecutivo, escenarios, pliegos y descargas.<br/>'
        '4. <em>Empresa y Registros</em>: perfil empresarial y seguimiento confirmado.'
        '</div>',
        unsafe_allow_html=True,
    )
    st.caption("El sistema prepara expedientes y seguimiento interno; nunca envía ofertas públicas a SECOP.")

opps_tab, chat_tab, offer_tab, company_tab = st.tabs(
    ["Oportunidades", "Asistente", "Propuestas", "Empresa y Registros"]
)

with opps_tab:
    with st.container(border=True):
        top_left, top_right = st.columns([2.2, 1])
        with top_left:
            st.subheader("Oportunidades para tu empresa")
            st.write("Consulta licitaciones compatibles con el perfil e inventario empresarial, revisa alertas y pasa directo a preparar tu propuesta.")
        with top_right:
            st.write("")
            if st.button("Buscar oportunidades para mi empresa", key="home_refresh", type="primary", use_container_width=True):
                with st.spinner("Consultando oportunidades compatibles en n8n y SECOP…"):
                    home_opportunities = call("GET", "/afinidad-orquestada")
                    home_alerts = call("GET", "/alertas")
                if home_opportunities is not None:
                    st.session_state.home_opportunities = home_opportunities
                if home_alerts is not None:
                    st.session_state.home_alerts = home_alerts

    with st.form("radar_personalized_search"):
        search_cols = st.columns([1.4, 1, 0.9, 0.9])
        with search_cols[0]:
            radar_q = st.text_input("Palabra clave (opcional)", placeholder="Ej: portátiles, redes, ups, mantenimiento", key="radar_q")
        with search_cols[1]:
            radar_dept = st.text_input("Departamento (opcional)", placeholder="Ej: Caldas, Risaralda, Bogotá", key="radar_dept")
        with search_cols[2]:
            st.write("")
            radar_vigente = st.checkbox("Solo procesos vigentes", value=True, key="radar_only_vigente")
        with search_cols[3]:
            st.write("")
            radar_personalized_submit = st.form_submit_button("Buscar recomendadas", type="primary", use_container_width=True)

    if radar_personalized_submit:
        params = {}
        if radar_q.strip():
            params["q"] = radar_q.strip()
        if radar_dept.strip():
            params["department"] = radar_dept.strip()
        if radar_vigente:
            params["onlyVigente"] = "1"
        path = "/afinidad-orquestada" + (("?" + urlencode(params)) if params else "")
        with st.spinner("Consultando SECOP y calculando afinidad con tu empresa…"):
            personalized_data = call("GET", path)
        if personalized_data is not None:
            st.session_state.radar_personalized = personalized_data
            st.session_state.home_opportunities = personalized_data

    home_opportunities = st.session_state.get("home_opportunities") or st.session_state.get("radar_personalized")
    home_alerts = st.session_state.get("home_alerts")
    draft = st.session_state.get("draft")
    items_all = [item for item in (home_opportunities or {}).get("items", []) if isinstance(item, dict) and item.get("processId")]
    vigente_matches = sum(1 for i in items_all if i.get("vigency") == "vigente" and isinstance(i.get("score"), (int, float)) and i["score"] > 0)

    metrics = st.columns(4)
    metrics[0].metric("Procesos analizados", len(items_all) if home_opportunities else "—")
    metrics[1].metric("Vigentes con afinidad", vigente_matches if home_opportunities else "—")
    metrics[2].metric("Alertas consultadas", len(home_alerts.get("items", [])) if home_alerts else "—")
    metrics[3].metric("Propuesta en sesión", draft.get("processId") if draft else "Sin preparar")
    st.caption("Los indicadores corresponden a la muestra consultada en esta sesión; no representan todo SECOP.")

    left, right = st.columns([1.75, 1])
    with left:
        with st.container(border=True):
            st.subheader("Resultados priorizados")
            if home_opportunities is None:
                st.info("Pulsa «Buscar oportunidades para mi empresa» o usa los filtros superiores para consultar procesos recientes del sector.")
            else:
                if home_opportunities.get("synthetic"):
                    st.warning("La comparación utiliza datos empresariales ficticios de demostración.")
                st.caption("Priorizadas por código UNSPSC, inventario/servicios, región y cuantía. La afinidad es orientativa; no acredita habilitación ni estima probabilidad.")
                st.caption("Fuente: " + str(home_opportunities.get("source") or "SECOP") + " · Consulta: " + str(home_opportunities.get("retrievedAt") or "No informada"))
                filter_cols = st.columns([1.5, 1, 1])
                with filter_cols[0]:
                    term = st.text_input("Filtrar procesos", placeholder="Entidad, objeto, departamento o ID", key="home_filter")
                with filter_cols[1]:
                    only_matches = st.checkbox("Mostrar solo coincidencias con el inventario", value=True, key="home_matches_only")
                with filter_cols[2]:
                    hide_closed = st.checkbox("Ocultar cerrados y vencidos", value=True, key="home_active_only")
                filtered = [
                    item for item in items_all
                    if (not only_matches or (isinstance(item.get("score"), (int, float)) and item["score"] > 0))
                    and (not hide_closed or item.get("vigency") not in ("cerrado", "plazo_vencido", "no_publicado"))
                    and term.casefold().strip() in " ".join(str(item.get(k) or "") for k in ("title", "entity", "processId", "department")).casefold()
                ]
                if filtered:
                    rows = [
                        {
                            "ID": i["processId"],
                            "Oportunidad": i.get("title") or "Sin título",
                            "Entidad": i.get("entity") or "No informada",
                            "Departamento": i.get("department") or "No informado",
                            "Presupuesto": format_cop(i.get("budgetCop")),
                            "Vigencia": vigencia_label(i.get("vigency") or i.get("sourceStatus")),
                            "Afinidad (0–100)": affinity_display(i),
                        }
                        for i in filtered
                    ]
                    selected = st.dataframe(rows, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row", key="home_table")
                    chosen = selected.selection.rows
                    if chosen and chosen[0] < len(filtered):
                        selected_item = filtered[chosen[0]]
                        st.markdown(
                            f"**Proceso seleccionado:** {selected_item.get('processId')} — {selected_item.get('title') or 'Sin título'} "
                            + vigencia_badge_html(selected_item.get("vigency") or selected_item.get("sourceStatus")),
                            unsafe_allow_html=True,
                        )
                        st.caption(
                            f"Entidad: {selected_item.get('entity') or 'No informada'} · "
                            f"Departamento: {selected_item.get('department') or 'No informado'} · "
                            f"Presupuesto: {format_cop(selected_item.get('budgetCop'))} · "
                            f"Cierre: {selected_item.get('deadlineAt') or 'No informado'}"
                        )
                        reasons = selected_item.get("matchReasons") or []
                        if reasons:
                            st.write("**Por qué encaja con tu empresa:**")
                            for reason in reasons:
                                st.write("• " + str(reason))
                        else:
                            st.caption("Coincidencias: " + (", ".join(str(x) for x in selected_item.get("sharedTerms", []) if isinstance(x, str)) or "No identificadas"))
                        if selected_item.get("sourceUrl"):
                            st.caption("Enlace SECOP: " + str(selected_item["sourceUrl"]))
                        home_demo = st.checkbox(
                            "Generar con datos ficticios de demostración",
                            value=True,
                            key="home_prepare_demo",
                        )
                        if st.button("Preparar esta oportunidad", key="home_prepare", type="primary"):
                            pid = str(selected_item["processId"])
                            clear_draft()
                            with st.spinner("Consultando SECOP y generando la propuesta completa…"):
                                generated = call("POST", "/borrador-orquestado", json={
                                    "processId": pid,
                                    "includeProposalSections": True,
                                    "syntheticDemo": home_demo,
                                })
                            st.session_state.offer_process_id = pid
                            if generated:
                                st.session_state.draft = generated
                                st.session_state.focus_offer_tab = True
                                st.success("Propuesta generada y cargada en la pestaña Propuestas.")
                            else:
                                st.session_state.focus_offer_tab = True
                                st.info("Proceso cargado. Revisa la pestaña Propuestas para consultar el expediente.")
                else:
                    st.info("No hay coincidencias con estos filtros. Ajusta el texto o desmarca algún filtro superior.")

    with right:
        with st.container(border=True):
            st.subheader("Alertas para revisar")
            if st.button("Consultar alertas", key="alert_refresh"):
                with st.spinner("Consultando alertas…"):
                    alert_data = call("GET", "/alertas")
                if alert_data is not None:
                    st.session_state.home_alerts = alert_data
                    home_alerts = alert_data
            if home_alerts is None:
                st.info("Pulsa «Consultar alertas» o actualiza las oportunidades.")
            elif not home_alerts.get("items"):
                st.info("No hay alertas registradas.")
            else:
                st.caption(f"Mostrando {min(len(home_alerts['items']), 6)} de {len(home_alerts['items'])} alertas registradas.")
                for idx, alert in enumerate(home_alerts["items"][:6]):
                    if isinstance(alert, dict):
                        payload = alert.get("payload") if isinstance(alert.get("payload"), dict) else {}
                        pid = str(alert.get("processId") or payload.get("processId") or "Proceso")
                        state = {"unread": "Sin leer", "read": "Leída"}.get(alert.get("status"), str(alert.get("status") or "Registrada"))
                        score_val = _to_number(payload.get("score"))
                        score_txt = f" · Afinidad {round(score_val * 100)}%" if score_val is not None else ""
                        with st.expander(f"{pid}{score_txt} · {state}"):
                            if payload.get("title"):
                                st.markdown(f"**{payload['title']}**")
                            st.caption("Fecha: " + str(alert.get("createdAt") or "No informada"))
                            if payload.get("warning"):
                                st.write(str(payload["warning"]))
                            if re.fullmatch(r"CO1\.REQ\.[0-9]{1,20}", pid, re.I):
                                if st.button("Preparar en Propuestas", key=f"alert_open_{idx}_{pid}"):
                                    clear_draft()
                                    st.session_state.offer_process_id = pid.upper()
                                    st.session_state.focus_offer_tab = True
                            if payload.get("draft"):
                                draft_ev = payload["draft"]
                                st.caption(
                                    "Presupuesto: "
                                    + format_cop(draft_ev.get("budgetCop"))
                                    + " · Vigencia: "
                                    + vigencia_label(draft_ev.get("vigency"))
                                )

        with st.container(border=True):
            st.subheader("Propuesta en curso")
            if draft:
                st.write("**" + str(draft.get("processId") or "Proceso sin ID") + "**")
                st.caption("Estado: " + str(draft.get("narrativeStatus") or draft.get("status") or "Pendiente de revisión"))
                if draft.get("syntheticCompany") or draft.get("syntheticDemo"):
                    st.warning("La propuesta usa datos ficticios de demostración.")
                st.caption("Abre la pestaña Propuestas para revisar el análisis ejecutivo y descargar archivos.")
            else:
                st.info("Aún no has preparado una propuesta en esta sesión.")

    with st.container(border=True):
        st.subheader("Explorar SECOP general o consultar por ID")
        if st.button("Consultar SECOP"):
            with st.spinner("Consultando fuente oficial…"):
                data = call("GET", "/oportunidades-orquestadas")
            if data:
                st.session_state.radar_items = data.get("items", [])
                clear_draft()
                st.warning(data.get("warning", ""))
                st.caption(f"Consulta: {data.get('retrievedAt', '')} · {data.get('source', '')}")
                for item in data.get("items", []):
                    with st.expander(f"{item.get('title') or 'Proceso sin título'} · {item.get('processId') or 'ID no disponible'}"):
                        st.write("Entidad:", item.get("entity") or "Desconocida")
                        st.write("Presupuesto COP:", format_cop(item.get("budgetCop")))
                        st.write("Estado en fuente:", item.get("sourceStatus") or "Desconocido")
                        st.write("Vigencia:", vigencia_label(item.get("vigency")))
                        st.write("Fecha de recepción:", item.get("deadlineAt") or "No informada")
                        if item.get("sourceUrl"):
                            st.write(item["sourceUrl"])
                        st.json(item.get("raw", {}))
                if not data.get("items"):
                    st.info("La consulta no devolvió resultados.")

        manual_process_id = st.text_input("O consultar un proceso por ID", key="manual_process_id", placeholder="Ejemplo: CO1.REQ.4431013")
        action_cols = st.columns(3)
        with action_cols[0]:
            if st.button("Verificar y preparar expediente interno", key="prepare_by_process_id"):
                if not manual_process_id.strip():
                    st.warning("Escribe el ID del proceso SECOP.")
                else:
                    with st.spinner("Verificando el estado oficial, comparables y datos empresariales…"):
                        result = call("POST", "/borrador-orquestado", json={"processId": manual_process_id.strip()})
                    if result:
                        st.session_state.draft = result
                        st.session_state.offer_process_id = str(result.get("processId") or manual_process_id.strip())
                        st.session_state.focus_offer_tab = True
        with action_cols[1]:
            if st.button("Preparar secciones narrativas para revisión", key="prepare_narrative_by_process_id"):
                if not manual_process_id.strip():
                    st.warning("Escribe el ID del proceso SECOP.")
                else:
                    with st.spinner("Comprobando vigencia, pliegos versionados y datos empresariales reales…"):
                        result = call("POST", "/borrador-orquestado", json={
                            "processId": manual_process_id.strip(),
                            "includeProposalSections": True,
                        })
                    if result:
                        st.session_state.draft = result
                        st.session_state.offer_process_id = str(result.get("processId") or manual_process_id.strip())
                        st.session_state.focus_offer_tab = True
        with action_cols[2]:
            if st.button("Generar propuesta de demostración sintética", key="prepare_synthetic_demo"):
                if not manual_process_id.strip():
                    st.warning("Escribe el ID del proceso SECOP.")
                else:
                    with st.spinner("Preparando demostración con datos sintéticos…"):
                        result = call("POST", "/borrador-orquestado", json={
                            "processId": manual_process_id.strip(),
                            "includeProposalSections": True,
                            "syntheticDemo": True,
                        })
                    if result:
                        st.session_state.draft = result
                        st.session_state.offer_process_id = str(result.get("processId") or manual_process_id.strip())
                        st.session_state.focus_offer_tab = True

        opportunities = st.session_state.get("radar_items", [])
        choices = {
            f"{item.get('processId')} · {item.get('title') or 'Sin título'}": item.get("processId")
            for item in opportunities
            if item.get("processId")
        }
        if choices:
            selection = st.selectbox("Selecciona un proceso de la última consulta", list(choices), on_change=clear_draft)
            if st.button("Preparar borrador parcial"):
                result = call("POST", "/borrador-orquestado", json={"processId": choices[selection]})
                if result:
                    st.session_state.draft = result
                    st.session_state.offer_process_id = str(result.get("processId") or choices[selection])
                    st.session_state.focus_offer_tab = True
            if st.button("Preparar secciones narrativas para revisión", key="prepare_narrative_from_radar"):
                result = call("POST", "/borrador-orquestado", json={
                    "processId": choices[selection],
                    "includeProposalSections": True,
                })
                if result:
                    st.session_state.draft = result
                    st.session_state.offer_process_id = str(result.get("processId") or choices[selection])
                    st.session_state.focus_offer_tab = True

        if st.session_state.get("draft"):
            with st.container():
                st.subheader("Borrador en sesión")
                if st.session_state.draft.get("syntheticDemo"):
                    st.error("DEMOSTRACIÓN: los datos empresariales son ficticios. Este documento no acredita elegibilidad ni constituye una oferta.")
                if st.session_state.draft.get("vigency") != "vigente":
                    st.error("SECOP no confirma una oportunidad vigente. Este expediente es interno y no se puede presentar.")
                else:
                    st.info("Expediente interno listo. Abre la pestaña Propuestas para revisar el análisis ejecutivo, descargar archivos y confirmar el registro.")
                with st.expander("Ver datos y trazabilidad completos"):
                    st.json(st.session_state.draft)

        if st.button("Comparar con inventario"):
            with st.spinner("Consultando SECOP y calculando afinidad…"):
                data = call("GET", "/afinidad-orquestada")
            if data:
                if data.get("synthetic"):
                    st.warning("La comparación usa datos empresariales ficticios")
                st.info(data.get("method", ""))
                st.warning(data.get("warning", ""))
                st.caption(f"Fuente: {data.get('source', '')} · Consulta: {data.get('retrievedAt', '')}")
                st.caption(f"Versión empresarial SHA-256: {data.get('companySha256', '')}")
                for item in data.get("items", [])[:15]:
                    with st.expander(f"{item.get('title') or 'Proceso sin título'} · {item.get('processId') or 'ID no disponible'}"):
                        st.write("Afinidad orientativa:", affinity_display(item))
                        st.write("Por qué encaja:", "; ".join(item.get("matchReasons", [])) or "Ninguno")
                        st.json(item.get("companyAssessment", {}))


with chat_tab:
    with st.container(border=True):
        st.subheader("Asistente inteligente")
        st.caption("Conversa sobre tu empresa, busca oportunidades recomendadas y prepara registros con control humano.")
        top_cols = st.columns([1.1, 3])
        with top_cols[0]:
            st.button(
                "Nueva conversación",
                on_click=new_conversation,
                help="Inicia una sesión nueva y borra el contexto mostrado en esta pestaña.",
            )
        with top_cols[1]:
            st.caption("Tu conversación se conserva al recargar esta pestaña (sesión vinculada en la URL). Pulsa «Nueva conversación» para empezar de cero.")
        st.caption("Ejemplos: «¿Qué servicios y productos tenemos?», «Busca oportunidades vigentes para nuestra empresa en Risaralda», «Quiero registrar CO1.REQ.11443762».")

    if st.session_state.get("session_restored"):
        st.info("Conversación recuperada tras recargar la página.")
    if st.session_state.get("logout_unconfirmed"):
        st.warning("No se confirmó el cierre de aprobación anterior en el servidor. El token anterior vencerá automáticamente.")

    history_container = st.container()
    status_slot = st.empty()
    prompt = st.chat_input("Escribe tu consulta")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with status_slot, st.spinner("Consultando…"):
            result = call("POST", "/chat-control", json={
                "sessionId": st.session_state.session_id,
                "chatInput": prompt,
                "requestId": str(uuid4()),
            })
        if result:
            output = result.get("output", "Respuesta incompleta")
            chart = chart_from_evidence(prompt, result.get("evidence", []))
            assistant_msg = {
                "role": "assistant",
                "content": output,
                "warnings": result.get("warnings", []),
                "evidence": result.get("evidence", []),
                "chart": chart,
                "pendingAction": result.get("pendingAction"),
            }
            if not chart and any(word in prompt.casefold() for word in ("gráfic", "grafic", "visualiz", "compar", "diagrama", "distribución", "distribucion")):
                assistant_msg["chartNotice"] = "No puedo generar esa gráfica con los datos estructurados disponibles. Pide una comparación de presupuestos de oportunidades con evidencia de SECOP."
            st.session_state.messages.append(assistant_msg)

    with history_container:
        for message_index, message in enumerate(st.session_state.messages):
            with st.chat_message(message["role"]):
                st.write(message["content"])
                chart = message.get("chart")
                if chart:
                    st.subheader(chart["title"])
                    st.bar_chart(pd.DataFrame(chart["rows"]).set_index("Proceso"))
                    st.caption("Fuente: " + chart["source"] + " · Consultado: " + chart["retrievedAt"])
                elif message.get("chartNotice"):
                    st.info(message["chartNotice"])
                if message.get("warnings"):
                    st.warning(" · ".join(message["warnings"]))
                if message.get("evidence"):
                    with st.expander("Evidencia"):
                        st.json(message["evidence"])
                pending = message.get("pendingAction")
                if (
                    isinstance(pending, dict)
                    and pending.get("type") == "prepare_registration"
                    and isinstance(pending.get("processId"), str)
                    and re.fullmatch(r"CO1\.REQ\.[0-9]{1,20}", pending["processId"], re.I)
                ):
                    st.caption("Esta sugerencia aún no crea ni confirma un registro. Debes revisarlo y confirmar por separado.")
                    if st.button("Revisar este proceso en Propuestas", key=f"chat_pending_{message_index}"):
                        clear_draft()
                        st.session_state.offer_process_id = pending["processId"].upper()
                        st.session_state.chat_pending_notice = True
                        st.session_state.focus_offer_tab = True
                grounded_pids = _grounded_process_ids_from_message(message) if message.get("role") == "assistant" else []
                if grounded_pids:
                    target_pid = grounded_pids[0]
                    msg_demo = st.checkbox(
                        "Usar datos ficticios de demostración",
                        value=True,
                        key=f"chat_msg_demo_{message_index}",
                    )
                    if st.button(f"Generar y abrir propuesta ({target_pid})", key=f"chat_msg_gen_{message_index}_{target_pid}", type="primary"):
                        clear_draft()
                        with st.spinner(f"Generando propuesta SECOP II para {target_pid}…"):
                            generated_msg_draft = call("POST", "/borrador-orquestado", json={
                                "processId": target_pid,
                                "includeProposalSections": True,
                                "syntheticDemo": msg_demo,
                            })
                        st.session_state.offer_process_id = target_pid
                        if generated_msg_draft:
                            st.session_state.draft = generated_msg_draft
                            st.session_state.focus_offer_tab = True
                            st.success(f"Propuesta {target_pid} cargada en la pestaña Propuestas.")

    if st.session_state.pop("chat_pending_notice", False):
        st.info("Proceso seleccionado. Abre Propuestas para revisarlo; no se ha creado ni confirmado ningún registro.")

    with st.expander("Buscar una oportunidad y preparar propuesta", expanded=False):
        st.caption("Busca procesos recientes y prioriza los que coinciden con el inventario. La coincidencia no garantiza habilitación.")
        with st.form("chat_opportunity_search"):
            chat_search = st.text_input("¿Qué oportunidad buscas?", placeholder="Ejemplo: portátiles, cableado o ID del proceso")
            search_mode = st.radio("Tipo de búsqueda", ["Para mi empresa", "Todos los procesos recientes"], horizontal=True, key="chat_search_mode")
            search_submitted = st.form_submit_button("Buscar oportunidades")
        if search_submitted:
            with st.spinner("Consultando oportunidades recientes…"):
                if search_mode == "Para mi empresa":
                    params = {"q": chat_search.strip()} if chat_search.strip() else {}
                    path = "/afinidad-orquestada" + (("?" + urlencode(params)) if params else "")
                else:
                    path = "/oportunidades-orquestadas"
                search_result = call("GET", path)
            if search_result is not None:
                term = chat_search.strip().casefold()
                items = search_result.get("items", [])
                st.session_state.chat_opportunities = [
                    item for item in items
                    if isinstance(item, dict)
                    and item.get("processId")
                    and (search_mode != "Para mi empresa" or (isinstance(item.get("score"), (int, float)) and item["score"] > 0))
                    and (not term or search_mode == "Para mi empresa" or term in " ".join(
                        str(item.get(key) or "") for key in ("title", "entity", "processId", "description")
                    ).casefold())
                ]
                st.session_state.chat_search_term = chat_search.strip()
                st.session_state.chat_search_synthetic = search_result.get("synthetic") is True
                st.session_state.chat_search_mode_done = search_mode
                st.session_state.pop("chat_generated_id", None)
                st.session_state.chat_search_warning = search_result.get("warning")

        if "chat_opportunities" in st.session_state:
            if st.session_state.get("chat_search_synthetic"):
                st.warning("La búsqueda personalizada utiliza datos empresariales ficticios de demostración.")
            if st.session_state.get("chat_search_warning"):
                st.caption(str(st.session_state.chat_search_warning))
            found = st.session_state.chat_opportunities
            if not found:
                st.info("No hay coincidencias en esta muestra reciente. Prueba otro término o selecciona ‘Todos los procesos recientes’.")
            else:
                options = {str(item["processId"]): item for item in found}
                selected_id = st.selectbox(
                    "Elige una oportunidad",
                    list(options),
                    key="chat_selected_opportunity",
                    format_func=lambda value: value + " · " + str(options[value].get("title") or "Sin título"),
                )
                selected = options[selected_id]
                st.write("Entidad:", selected.get("entity") or "No informada", "· Presupuesto:", format_cop(selected.get("budgetCop")))
                st.write("Vigencia:", vigencia_label(selected.get("vigency") or selected.get("sourceStatus")), "· Cierre:", selected.get("deadlineAt") or "No informado")
                if st.session_state.get("chat_search_mode_done") == "Para mi empresa":
                    st.caption("Coincidencias con el inventario: " + (", ".join(str(x) for x in selected.get("sharedTerms", []) if isinstance(x, str)) or "No identificadas"))
                    st.caption("Afinidad orientativa: " + affinity_display(selected) + "; no acredita requisitos ni vigencia.")
                demo = st.checkbox("Generar como demostración con datos ficticios", key="chat_proposal_demo")
                st.caption("La generación consultará de nuevo el proceso y puede consumir saldo de OpenRouter. Requiere tu autorización.")
                if st.button("Autorizo generar la propuesta", key="chat_authorize_proposal", type="primary"):
                    clear_draft()
                    with st.spinner("Verificando el proceso y preparando la propuesta…"):
                        proposal = call("POST", "/borrador-orquestado", json={
                            "processId": selected_id,
                            "includeProposalSections": True,
                            "syntheticDemo": demo,
                        })
                    if proposal:
                        st.session_state.draft = proposal
                        st.session_state.chat_generated_id = selected_id
                        st.session_state.offer_process_id = selected_id
                        st.session_state.focus_offer_tab = True
                if st.session_state.get("chat_generated_id") == selected_id and st.session_state.get("draft"):
                    generated = st.session_state.draft
                    ready_count = sum(1 for s in (generated.get("proposalSections") or []) if str(s.get("content") or "").strip())
                    total_count = len(generated.get("proposalSections") or [])
                    if generated.get("syntheticDemo") or generated.get("syntheticCompany"):
                        st.warning("Resultado con datos ficticios: demostración que requiere revisión humana.")
                    st.success(f"Solicitud completada ({ready_count}/{total_count} secciones con respaldo). Abre la pestaña Propuestas para ver el análisis y descargar archivos.")
                    if generated.get("status") == "blocked" or not generated.get("modelInvoked", False):
                        st.info("La generación puede estar bloqueada por vigencia, pliegos o datos. Revisa los motivos en Propuestas.")


with offer_tab:
    st.header("Propuestas y análisis del proceso")
    st.caption("Consulta el proceso, analiza el margen de tu oferta, revisa los bloques SECOP II, cruza pliegos y arma la entrega.")

    with st.container(border=True):
        st.subheader("1. Selecciona o consulta un proceso")
        id_col, demo_col, btn_col = st.columns([1.8, 1.4, 1.2])
        with id_col:
            offer_id = st.text_input("ID del proceso SECOP", placeholder="Ejemplo: CO1.REQ.11438852", key="offer_process_id")
        with demo_col:
            st.write("")
            offer_demo = st.checkbox("Usar datos ficticios para una demostración", key="offer_demo")
        with btn_col:
            st.write("")
            generate_clicked = st.button("Consultar y preparar propuesta", type="primary", key="offer_generate", use_container_width=True)

        if generate_clicked:
            if not offer_id.strip():
                st.warning("Escribe el ID del proceso.")
            else:
                clear_draft()
                with st.spinner("Consultando SECOP y preparando la propuesta…"):
                    result = call("POST", "/borrador-orquestado", json={
                        "processId": offer_id.strip(),
                        "includeProposalSections": True,
                        "syntheticDemo": offer_demo,
                    })
                if result:
                    st.session_state.draft = result

    offer = st.session_state.get("draft")
    st.markdown(
        '<nav class="secop-subnav" aria-label="Accesos rápidos de propuestas">'
        '<span class="secop-subnav-label">Ir directo a:</span>'
        '<a href="#prop-resumen">Resumen y Diagnóstico</a>'
        '<a href="#prop-simulador">Simulador y Margen</a>'
        '<a href="#prop-redaccion">Propuesta SECOP II</a>'
        '<a href="#prop-pliegos">Pliegos PDF</a>'
        '<a href="#prop-entrega">Entrega y Registro</a>'
        '</nav>',
        unsafe_allow_html=True,
    )

    _render_module_header(
        "Resumen ejecutivo y diagnóstico empresarial",
        tag=str(offer.get("processId")) if offer else "Sin proceso activo",
        anchor_id="prop-resumen",
    )
    if offer:
        outdated = st.session_state.get("draft_outdated_by_addendum")
        if isinstance(outdated, dict) and outdated.get("processId") == offer.get("processId"):
            st.warning(
                f"El borrador activo quedó desactualizado: se registró la adenda/versión {outdated.get('version')} "
                f"para {offer.get('processId')}. Regenera la propuesta antes de confirmar el seguimiento."
            )
            if st.button("Regenerar propuesta con nuevo pliego/adenda", key="regenerate_after_addendum", type="primary"):
                regen = call("POST", "/borrador-orquestado", json={
                    "processId": offer.get("processId"),
                    "includeProposalSections": True,
                    "syntheticDemo": bool(offer.get("syntheticDemo")),
                })
                if regen:
                    st.session_state.draft = regen
                    st.session_state.pop("draft_outdated_by_addendum", None)
                    st.rerun()
        if offer_id.strip() and offer.get("processId") and offer.get("processId") != offer_id.strip():
            st.info(f"Mostrando la propuesta activa en sesión ({offer.get('processId')}). Pulsa «Consultar y preparar propuesta» si deseas reemplazarla por {offer_id.strip()}.")
        render_proposal_executive_view(offer)
    else:
        if offer_id.strip():
            st.info(f"Proceso {offer_id.strip()} listo para preparar. Pulsa «Consultar y preparar propuesta» para generar su expediente completo en formato SECOP II.")
        else:
            st.info("Elige una oportunidad en «Oportunidades», genérala desde «Asistente» o ingresa el ID arriba para ver el análisis y la propuesta.")

    _render_module_header(
        "Simulador económico y análisis de margen",
        tag=f"Presupuesto {format_cop(offer.get('budgetCop'))}" if (offer and offer.get("budgetCop")) else "Cálculo determinista",
        anchor_id="prop-simulador",
    )
    with st.container(border=True):
        st.subheader("Simulador de costos, margen y escenarios de precio")
        if offer and offer.get("budgetCop") not in (None, ""):
            active_sync_key = str(offer.get("processId") or offer.get("draftId") or "__active__")
            if st.session_state.get("sim_synced_process_id") != active_sync_key:
                _apply_active_project_to_simulator(offer)
            budget_num = _to_number(offer.get("budgetCop"))
            liq_max_num = _to_number((((offer.get("companyAssessment") or {}).get("dimensions") or {}).get("finances") or {}).get("liquidityCopRange", {}).get("max"))
            ref_col, ref_btn_col = st.columns([2.2, 1.2])
            with ref_col:
                st.caption(
                    f"Referencia del proceso activo ({offer.get('processId')}): presupuesto oficial {format_cop(offer.get('budgetCop'))}"
                    + (f" · liquidez máx. declarada {format_cop(liq_max_num)}." if liq_max_num is not None else ".")
                )
            with ref_btn_col:
                if budget_num and budget_num >= 1 and st.button(
                    "Usar presupuesto y liquidez del proceso activo",
                    key="sim_use_active_process",
                    use_container_width=True,
                ):
                    _apply_active_project_to_simulator(offer)
            if st.session_state.get("sim_using_baseline_estimate"):
                baseline_info = estimate_project_cost_baseline(offer.get("budgetCop"))
                if baseline_info:
                    st.info(baseline_info["note"])

        st.markdown("**Evaluación de margen para esta propuesta**")
        with st.form("scenario"):
            s_r1 = st.columns(3)
            with s_r1[0]:
                direct = st.number_input("Costos directos COP", min_value=0, value=1000000, step=10000, key="sim_direct")
            with s_r1[1]:
                indirect = st.number_input("Costos indirectos COP", min_value=0, value=100000, step=10000, key="sim_indirect")
            with s_r1[2]:
                contingency = st.number_input("Contingencia", min_value=0.0, max_value=1.0, value=0.05, step=0.01, key="sim_contingency")
            s_r2 = st.columns(3)
            with s_r2[0]:
                price = st.number_input("Precio COP", min_value=1, value=1400000, step=10000, key="sim_price")
            with s_r2[1]:
                margin = st.number_input("Margen mínimo", min_value=0.0, max_value=0.99, value=0.1, step=0.01, key="sim_min_margin")
            with s_r2[2]:
                cash = st.number_input("Caja disponible COP", min_value=0, value=800000, step=10000, key="sim_cash")
            s_r3 = st.columns([2.2, 1])
            with s_r3[0]:
                cash_known = st.checkbox("Conozco la caja disponible", key="sim_cash_known")
            with s_r3[1]:
                submitted = st.form_submit_button("Calcular", type="primary", use_container_width=True)
        if submitted:
            st.session_state["sim_using_baseline_estimate"] = False
            result = call("POST", "/escenario", json={
                "direct": str(direct), "indirect": str(indirect), "contingencyRate": str(contingency),
                "price": str(price), "minMargin": str(margin), "cash": str(cash) if cash_known else None,
            })
            if result:
                st.session_state["last_scenario_result"] = result
                st.session_state["last_scenario_inputs"] = {
                    "minMargin": margin,
                    "direct": direct,
                    "indirect": indirect,
                }
        saved_scenario = st.session_state.get("last_scenario_result")
        if saved_scenario:
            saved_inputs = st.session_state.get("last_scenario_inputs") or {}
            render_proposal_margin_charts(
                saved_scenario,
                min_margin=saved_inputs.get("minMargin", margin),
                direct=saved_inputs.get("direct", direct),
                indirect=saved_inputs.get("indirect", indirect),
                offer=offer,
            )

        st.divider()
        st.subheader("Comparar precios")
        st.caption("La competitividad por precio es un supuesto que debe estar respaldado por las reglas del proceso.")
        with st.form("scenarios"):
            c_r1 = st.columns(3)
            with c_r1[0]:
                comparison_direct = st.number_input("Costos directos para comparación COP", min_value=0, value=1000000, step=10000, key="sim_comp_direct")
            with c_r1[1]:
                comparison_indirect = st.number_input("Costos indirectos para comparación COP", min_value=0, value=100000, step=10000, key="sim_comp_indirect")
            with c_r1[2]:
                comparison_contingency = st.number_input(
                    "Contingencia para comparación",
                    min_value=0.0,
                    max_value=1.0,
                    value=0.05,
                    step=0.01,
                    help="Proporción aplicada al costo directo e indirecto.",
                    key="sim_comp_contingency",
                )
            c_r2 = st.columns(3)
            with c_r2[0]:
                comparison_budget = st.number_input("Presupuesto máximo COP", min_value=1, value=1600000, step=10000, key="sim_budget")
            with c_r2[1]:
                comparison_margin = st.number_input("Margen mínimo requerido", min_value=0.0, max_value=0.99, value=0.10, step=0.01)
            with c_r2[2]:
                comparison_cash = st.number_input("Caja para comparación COP", min_value=0, value=2000000, step=10000, key="sim_comp_cash")
            c_r3 = st.columns(3)
            with c_r3[0]:
                comparison_strategy = st.selectbox("Estrategia", ["equilibrado", "rentabilidad", "competitividad"])
            with c_r3[1]:
                risk = st.number_input("Riesgo asumido entre 0 y 1", min_value=0.0, max_value=1.0, value=0.5, step=0.1)
            with c_r3[2]:
                comparison_count = st.slider("Cantidad de precios a comparar", min_value=5, max_value=50, value=20, step=5)
            c_r4 = st.columns(3)
            with c_r4[0]:
                comparison_cash_known = st.checkbox("Conozco la caja para comparar", key="sim_comp_cash_known")
            with c_r4[1]:
                price_criterion = st.checkbox(
                    "El proceso permite comparar competitividad por precio",
                    help="Activa un ranking indicativo solo si también indicas el riesgo.",
                )
            with c_r4[2]:
                risk_known = st.checkbox("Tengo una valoración de riesgo", help="Sin una valoración de riesgo no se calcula ranking.")
            compare = st.form_submit_button("Comparar escenarios", use_container_width=True)
        if compare:
            data = call("POST", "/escenarios-orquestados", json={
                "direct": str(comparison_direct), "indirect": str(comparison_indirect),
                "contingencyRate": str(comparison_contingency), "budget": str(comparison_budget),
                "minMargin": str(comparison_margin), "cash": str(comparison_cash) if comparison_cash_known else None,
                "strategy": comparison_strategy, "risk": str(risk) if risk_known else None,
                "priceCompetitiveness": price_criterion, "count": comparison_count,
            })
            if data:
                st.session_state["last_scenarios_comparison"] = {
                    "data": data,
                    "minMargin": comparison_margin,
                }
        saved_comp = st.session_state.get("last_scenarios_comparison")
        if isinstance(saved_comp, dict) and isinstance(saved_comp.get("data"), dict):
            render_scenarios_comparison_charts(
                saved_comp["data"],
                min_margin=saved_comp.get("minMargin", comparison_margin),
            )

    _render_module_header(
        "Estructura SECOP II y redacción técnica",
        tag="Formato 1 · Bloques A/B/C" if offer else "Esperando proceso",
        anchor_id="prop-redaccion",
    )
    if offer:
        render_proposal_secop_sections(offer)
    else:
        st.info("Consulta o genera una propuesta arriba para revisar el mapa SECOP II, Formato 1 y los bloques técnicos.")

    _render_module_header(
        "Pliegos y adendas oficiales (PDF)",
        tag="Cruce automático + Adendas",
        anchor_id="prop-pliegos",
    )
    with st.container(border=True):
        st.write("Extrae requisitos de un PDF oficial, crúzalos contra el perfil de la empresa y registra versiones de adendas.")
        pdf_left, pdf_right = st.columns([1.15, 1.35])
        with pdf_left:
            uploaded = st.file_uploader("Documento PDF", type=["pdf"], help="Máximo 10 MB y 100 páginas")
            result = None
            content = None
            if uploaded:
                content = uploaded.getvalue()
                if len(content) > 10 * 1024 * 1024:
                    st.error("El PDF supera 10 MB")
                    result = None
                else:
                    document_hash = sha256(content).hexdigest()
                    if st.session_state.get("document_hash") != document_hash:
                        st.session_state.pop("document_result", None)
                        result = call("POST", "/documentos-orquestado", json={"contentBase64": base64.b64encode(content).decode("ascii")})
                        if result:
                            st.session_state.document_result = result
                            st.session_state.document_hash = document_hash
                    result = st.session_state.get("document_result")
            if result and content is not None:
                doc_placeholder = str(offer.get("processId")) if offer and offer.get("processId") else "CO1.REQ.11438852"
                process_id = st.text_input("ID del proceso importado", placeholder="Ej: " + doc_placeholder, key="document_process_id")
                if st.button("Registrar documento o adenda", use_container_width=True):
                    if not process_id.strip():
                        st.error("Indica el ID del proceso importado")
                    else:
                        version = call("POST", "/documentos-versionar", json={
                            "processId": process_id.strip(),
                            "contentBase64": base64.b64encode(content).decode("ascii"),
                        })
                        if version:
                            if version.get("changed"):
                                if offer and offer.get("processId") == process_id.strip():
                                    st.session_state.draft_outdated_by_addendum = {
                                        "processId": process_id.strip(),
                                        "version": version["version"],
                                        "sha256": version.get("sha256", ""),
                                    }
                                    st.rerun()
                                st.success(f"Documento registrado con versión {version['version']}. Los borradores anteriores requieren revisión.")
                            else:
                                st.info(f"El documento ya estaba registrado con versión {version['version']}.")
        with pdf_right:
            if result:
                extraction = result["extraction"]
                st.caption("SHA-256: " + extraction["sha256"])
                if extraction["warning"]:
                    st.warning(extraction["warning"])
                for page in extraction["pages"]:
                    with st.expander(f"Página {page['page']}"):
                        st.text(page["text"] or "Sin texto extraíble")
                btn_req_col, btn_pdf_col = st.columns(2)
                with btn_req_col:
                    search_reqs = st.button("Buscar posibles requisitos", use_container_width=True)
                with btn_pdf_col:
                    st.download_button(
                        "Descargar informe PDF",
                        render_extraction_report(extraction),
                        file_name="informe_extraccion.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )
                if search_reqs:
                    candidates = result["requirements"]
                    st.warning(candidates["warning"])
                    if candidates["candidates"]:
                        st.dataframe(candidates["candidates"], hide_index=True, use_container_width=True)
                    else:
                        st.info("No se encontraron coincidencias con las reglas disponibles.")
                if isinstance(result.get("complianceMatrix"), dict):
                    render_compliance_matrix(result["complianceMatrix"], title="Cruce automático Pliego PDF ↔ Empresa")
            elif isinstance((st.session_state.get("document_result") or {}).get("complianceMatrix"), dict):
                render_compliance_matrix(
                    st.session_state["document_result"]["complianceMatrix"],
                    title="Último cruce Pliego PDF ↔ Empresa",
                )
            else:
                st.info("Sube el PDF oficial del pliego o adenda a la izquierda para extraer requisitos y cruzarlos contra la empresa.")

    _render_module_header(
        "Paquete de entrega y registro con control humano",
        tag="Requiere aprobación explícita",
        anchor_id="prop-entrega",
    )
    if offer:
        deliv_col, reg_col = st.columns(2)
        with deliv_col:
            with st.expander("Reunir archivos y armar paquete de entrega", expanded=True):
                st.caption("Adjunta la propuesta revisada y los soportes exigidos por el pliego. Máximo 30 archivos, 10 MB por archivo y 40 MB en total.")
                offer_version = str(offer.get("draftId") or offer.get("processId"))
                uploaded_offer = st.file_uploader(
                    "Archivos de la oferta",
                    type=["pdf", "docx", "xlsx", "csv"],
                    accept_multiple_files=True,
                    key="offer_files_" + offer_version,
                )
                reviewed = st.checkbox(
                    "Revisé los requisitos del proceso, anexos, cifras, formatos y firmas.",
                    key="offer_reviewed_" + offer_version,
                )
                files = [(item.name, item.getvalue()) for item in uploaded_offer]
                checks = submission_checks(offer, files, reviewed)
                for label, passed, action in checks:
                    if passed:
                        st.write("✅ " + label)
                    else:
                        st.write("◻️ " + label + ": " + action)
                if files:
                    try:
                        bundle, manifest = build_submission_bundle(offer, files, reviewed)
                        if manifest["status"] == "declaracion_y_controles_registrados":
                            st.info("Tu declaración de revisión quedó registrada. Los archivos no se validaron de forma independiente; confirma vigencia y condiciones en SECOP antes de presentar.")
                        else:
                            st.warning("El paquete tiene verificaciones pendientes. Completa los puntos indicados antes de presentarlo.")
                        st.download_button(
                            "Descargar archivos de la oferta ZIP",
                            bundle,
                            file_name="archivos_oferta.zip",
                            mime="application/zip",
                            key="offer_download_zip",
                        )
                        st.caption("El ZIP incluye los archivos adjuntos y un índice con sus huellas. No envía la oferta a SECOP.")
                    except ValueError as exc:
                        st.error(str(exc))
        with reg_col:
            with st.container(border=True):
                render_registration_panel(offer)
    else:
        st.info("Cuando prepares una propuesta activa se habilitarán el armador del paquete ZIP y el registro con aprobador local.")


with company_tab:
    st.header("Empresa y registros de seguimiento")
    with st.container(border=True):
        st.subheader("Datos empresariales e inventario")
        btn_cols = st.columns(2)
        with btn_cols[0]:
            load_company = st.button("Consultar empresa", type="primary")
        with btn_cols[1]:
            load_cash = st.button("Consultar calendario de caja")

        if load_company:
            with st.spinner("Consultando…"):
                data = call("GET", "/empresa")
            if data:
                st.session_state.company_view_data = data
        company_data = st.session_state.get("company_view_data")
        if company_data:
            if company_data.get("synthetic"):
                st.warning("Datos ficticios para pruebas")
            st.caption(f"Archivo SHA-256: {company_data.get('sha256', '')} · Mapeo SHA-256: {company_data.get('mappingHash', '')}")
            st.subheader("Inventario")
            st.dataframe(company_data.get("inventory", []), hide_index=True, use_container_width=True)
            st.subheader("Caja")
            st.write("Saldo real calculado:", format_cop(company_data.get("cashBalanceCop")) if company_data.get("cashBalanceCop") else "Desconocido")
            st.dataframe(company_data.get("cashEvents", []), hide_index=True, use_container_width=True)
            sections = company_data.get("companyData", {})
            labels = {
                "perfil": "Perfil empresarial",
                "inventario": "Inventario original completo",
                "finanzas": "Registros financieros",
                "ejecucion": "Capacidad de ejecución",
                "experiencia": "Experiencia",
                "registro_propuestas": "Registro de propuestas",
                "secop_procesos_bandeja": "Bandeja SECOP",
                "secop_contratos_referencia": "Contratos de referencia",
            }
            for section, label in labels.items():
                records = sections.get(section, [])
                if records:
                    with st.expander(f"{label} · {len(records)} registros"):
                        st.dataframe([item["data"] for item in records], hide_index=True, use_container_width=True)
            if sections.get("metadatos"):
                st.caption("Fuente: " + str(sections["metadatos"][0]["data"].get("sourceFile", "")))
            for limitation in company_data.get("limitations", []):
                st.info(limitation)

        if load_cash:
            data = call("GET", "/caja")
            if data:
                if data.get("synthetic"):
                    st.warning("Datos ficticios para pruebas")
                st.subheader("Movimientos reales")
                st.json(data.get("actual", {}))
                st.subheader("Escenario con proyecciones")
                st.json(data.get("projected", {}))

    with st.container(border=True):
        st.subheader("Borradores registrados para seguimiento")
        if st.session_state.pop("logout_unconfirmed", False):
            st.warning("No se confirmó el cierre en el servidor. La sesión vencerá automáticamente.")
        if "review_auth" not in st.session_state:
            reviewer_login("records_login")
        else:
            if st.button("Cerrar sesión", key="records_logout"):
                reviewer_logout()
            if st.button("Consultar registros"):
                data = call("POST", "/aprobacion-registros", json={
                    "sessionId": st.session_state.session_id,
                    "sessionToken": st.session_state.review_auth,
                })
                if data is not None:
                    st.session_state.saved_registrations = data.get("items", [])
            records = st.session_state.get("saved_registrations")
            if records is not None:
                if not records:
                    st.info("Todavía no hay borradores registrados.")
                for record in records:
                    draft_item = record.get("draft", {})
                    title = draft_item.get("title") or draft_item.get("processId") or "Borrador"
                    with st.expander(f"{title} · {record.get('persistedAt', '')}"):
                        st.caption("Recibo: " + str(record.get("receiptId", "")))
                        st.json(draft_item)
                        st.download_button(
                            "Descargar PDF",
                            render_partial_draft_pdf(draft_item),
                            file_name="borrador_registrado.pdf",
                            mime="application/pdf",
                            key="record-pdf-" + str(record.get("receiptId", "")),
                        )

if st.session_state.pop("focus_offer_tab", False):
    components.html(
        """<script>
        setTimeout(function () {
          try {
            var tabs = window.parent.document.querySelectorAll('[data-baseweb="tab"]');
            if (tabs && tabs.length > 2) {
              tabs[2].click();
              window.parent.scrollTo({top: 0, behavior: 'smooth'});
            }
          } catch (e) {}
        }, 80);
        </script>""",
        height=0,
    )
