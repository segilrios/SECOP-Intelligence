"""SECOP Intelligence UI. Business services are accessed through n8n only."""
import os
import base64
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4

import requests
import streamlit as st
import pandas as pd
import re
from processing.dashboard_visualizations import chart_from_evidence

from processing.documents import (render_extraction_report,
                                  render_internal_scenario_xlsx, render_partial_draft_pdf,
                                  render_partial_draft_docx, render_internal_draft_zip,
                                  render_proposal_packet_xlsx)
from processing.submission_bundle import build_submission_bundle, submission_checks


BASE_URL = os.environ.get("N8N_BASE_URL", "http://n8n:5678/webhook/v1").rstrip("/")
TOKEN = os.environ.get("INTERNAL_WEBHOOK_TOKEN", "")
TIMEOUT = int(os.environ.get("CHAT_TIMEOUT_SECONDS", "120"))


def call(method, path, **kwargs):
    try:
        response = requests.request(method, BASE_URL + path, headers={"X-Internal-Token": TOKEN},
                                    timeout=TIMEOUT, **kwargs)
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


st.set_page_config(page_title="SECOP Intelligence", layout="wide")
st.title("SECOP Intelligence")
st.caption("Encuentra oportunidades, revisa evidencias y prepara propuestas en un solo lugar.")
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid4())
    st.session_state.messages = []


def clear_draft():
    st.session_state.pop("draft", None)
    st.session_state.pop("registration", None)
    st.session_state.pop("registration_key", None)
    st.session_state.pop("registration_receipt", None)


def clear_reviewer():
    for key in ("review_auth", "review_expires_at", "registration", "registration_key",
                "registration_receipt", "saved_registrations"):
        st.session_state.pop(key, None)


def reviewer_login(form_key):
    with st.form(form_key, clear_on_submit=True):
        password = st.text_input("Contraseña del aprobador local", type="password")
        submitted = st.form_submit_button("Iniciar sesión")
    if submitted:
        result = call("POST", "/aprobacion-login", json={
            "sessionId": st.session_state.session_id, "password": password})
        if result and result.get("token"):
            st.session_state.review_auth = result["token"]
            st.session_state.review_expires_at = result.get("expiresAt")
            st.rerun()


def reviewer_logout():
    result = call("POST", "/aprobacion-salir", json={
        "sessionId": st.session_state.session_id, "sessionToken": st.session_state.review_auth})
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
            "sessionId": st.session_state.session_id, "sessionToken": token})
        revoked = bool(result and result.get("signedOut"))
    for key in list(st.session_state):
        del st.session_state[key]
    st.session_state.session_id = str(uuid4())
    st.session_state.messages = []
    if not revoked:
        st.session_state.logout_unconfirmed = True


expires_at = st.session_state.get("review_expires_at")
if expires_at and datetime.fromisoformat(expires_at) <= datetime.now(timezone.utc):
    clear_reviewer()

if st.session_state.get("chat_offer_handoff"):
    st.session_state.offer_process_id = st.session_state.pop("chat_offer_handoff")

home_tab, chat_tab, radar_tab, alert_tab, offer_tab, scenario_tab, company_tab, documents_tab, records_tab = st.tabs(
    ["Inicio", "Asistente", "Oportunidades", "Alertas", "Propuestas", "Escenarios", "Empresa", "Documentos", "Registros"])
with home_tab:
    st.header("Tu espacio de trabajo")
    st.write("Consulta oportunidades, revisa alertas y continúa la preparación de tu propuesta.")
    if st.button("Actualizar oportunidades y alertas", key="home_refresh", type="primary"):
        with st.spinner("Consultando información en n8n y SECOP…"):
            home_opportunities = call("GET", "/oportunidades-orquestadas")
            home_alerts = call("GET", "/alertas")
        if home_opportunities is not None:
            st.session_state.home_opportunities = home_opportunities
        if home_alerts is not None:
            st.session_state.home_alerts = home_alerts
    home_opportunities = st.session_state.get("home_opportunities")
    home_alerts = st.session_state.get("home_alerts")
    draft = st.session_state.get("draft")
    metrics = st.columns(3)
    metrics[0].metric("Procesos consultados", len(home_opportunities.get("items", [])) if home_opportunities else "—")
    metrics[1].metric("Alertas consultadas", len(home_alerts.get("items", [])) if home_alerts else "—")
    metrics[2].metric("Propuesta en sesión", "Disponible" if draft else "Sin preparar")
    st.caption("Los indicadores corresponden a los datos consultados en esta sesión; no representan todo SECOP.")
    left, right = st.columns([1.7, 1])
    with left:
        st.subheader("Oportunidades recientes")
        if home_opportunities is None:
            st.info("Actualiza el panel para consultar los procesos recientes de SECOP.")
        else:
            st.caption("Fuente: " + str(home_opportunities.get("source") or "SECOP") + " · Consulta: " + str(home_opportunities.get("retrievedAt") or "No informada"))
            items = [item for item in home_opportunities.get("items", []) if isinstance(item, dict) and item.get("processId")]
            term = st.text_input("Filtrar procesos", placeholder="Entidad, descripción o ID", key="home_filter")
            filtered = [item for item in items if term.casefold().strip() in " ".join(str(item.get(k) or "") for k in ("title", "entity", "processId")).casefold()]
            if filtered:
                rows = [{"ID": i["processId"], "Oportunidad": i.get("title") or "Sin título", "Entidad": i.get("entity") or "No informada", "Presupuesto COP": i.get("budgetCop"), "Estado": i.get("sourceStatus") or "No informado"} for i in filtered]
                selected = st.dataframe(rows, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row", key="home_table")
                chosen = selected.selection.rows
                if chosen and chosen[0] < len(filtered):
                    selected_item = filtered[chosen[0]]
                    st.write("**Proceso seleccionado:**", selected_item.get("processId"), "—", selected_item.get("title") or "Sin título")
                    st.caption("Cierre: " + str(selected_item.get("deadlineAt") or "No informado"))
                    if st.button("Preparar esta oportunidad", key="home_prepare"):
                        clear_draft()
                        st.session_state.offer_process_id = str(selected_item["processId"])
                        st.info("Proceso seleccionado. Abre Propuestas para revisarlo y autorizar su preparación.")
            else:
                st.info("No hay coincidencias en los procesos consultados. Prueba otro filtro.")
    with right:
        st.subheader("Alertas para revisar")
        if home_alerts is None:
            st.info("Actualiza el panel para consultar las alertas registradas.")
        elif not home_alerts.get("items"):
            st.info("No hay alertas registradas.")
        else:
            for alert in home_alerts["items"][:5]:
                if isinstance(alert, dict):
                    st.write("**" + str(alert.get("processId") or "Proceso sin ID") + "**")
                    st.caption("Estado: " + str(alert.get("status") or "No informado") + " · Fecha: " + str(alert.get("createdAt") or "No informada"))
        st.subheader("Propuesta en curso")
        if draft:
            st.write("**" + str(draft.get("processId") or "Proceso sin ID") + "**")
            st.caption("Estado: " + str(draft.get("status") or "Pendiente de revisión"))
            if draft.get("syntheticCompany") or draft.get("syntheticDemo"):
                st.warning("La propuesta usa datos ficticios de demostración.")
            st.caption("Abre Propuestas para revisar y descargar los archivos.")
        else:
            st.info("Aún no has preparado una propuesta en esta sesión. Usa Asistente o Propuestas para comenzar.")
with offer_tab:
    st.header("Prepara tu oferta")
    st.caption("Consulta el proceso, revisa el contenido y reúne los archivos que vas a presentar.")
    st.subheader("1. Consulta el proceso")
    offer_id = st.text_input("ID del proceso SECOP", placeholder="Ejemplo: CO1.REQ.4431013", key="offer_process_id")
    offer_demo = st.checkbox("Usar datos ficticios para una demostración", key="offer_demo")
    if st.button("Consultar y preparar propuesta", type="primary", key="offer_generate"):
        if not offer_id.strip():
            st.warning("Escribe el ID del proceso.")
        else:
            clear_draft()
            with st.spinner("Consultando SECOP y preparando la propuesta…"):
                result = call("POST", "/borrador-orquestado", json={
                    "processId": offer_id.strip(), "includeProposalSections": True,
                    "syntheticDemo": offer_demo})
            if result:
                st.session_state.draft = result

    offer = st.session_state.get("draft")
    if offer and offer.get("processId") == offer_id.strip():
        st.subheader("2. Revisa la propuesta")
        st.write(f"**Proceso:** {offer.get('processId')} · **Entidad:** {offer.get('entity') or 'No informada'}")
        if offer.get("syntheticCompany") or offer.get("syntheticDemo"):
            st.warning("Demostración con datos ficticios. No acredita la capacidad de una empresa real.")
        sections = offer.get("proposalSections") or []
        if sections:
            with st.expander("Ver contenido y fuentes", expanded=True):
                for section in sections:
                    st.markdown("**" + str(section.get("title") or "Sección") + "**")
                    st.write(section.get("content") or section.get("reason") or "Pendiente")
                    if section.get("sources"):
                        st.caption("Fuentes: " + "; ".join(str(s.get("source") or s.get("recordId") or "Fuente")
                                                           for s in section["sources"] if isinstance(s, dict)))
        else:
            st.info("Aún no hay contenido generado. Revisa el estado del proceso y los pliegos.")
        st.download_button("Descargar contenido editable DOCX", render_partial_draft_docx(offer),
                           file_name="propuesta_para_revisar.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           key="offer_download_docx")
        st.subheader("3. Reúne tus archivos")
        st.caption("Adjunta la propuesta revisada y los soportes exigidos por el pliego. Máximo 30 archivos, 10 MB por archivo y 40 MB en total.")
        offer_version = str(offer.get("draftId") or offer.get("processId"))
        uploaded = st.file_uploader("Archivos de la oferta", type=["pdf", "docx", "xlsx", "csv"],
                                    accept_multiple_files=True, key="offer_files_" + offer_version)
        reviewed = st.checkbox("Revisé los requisitos del proceso, anexos, cifras, formatos y firmas.",
                               key="offer_reviewed_" + offer_version)
        files = [(item.name, item.getvalue()) for item in uploaded]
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
                st.download_button("Descargar archivos de la oferta ZIP", bundle, file_name="archivos_oferta.zip",
                                   mime="application/zip", key="offer_download_zip")
                st.caption("El ZIP incluye los archivos adjuntos y un índice con sus huellas. No envía la oferta a SECOP.")
            except ValueError as exc:
                st.error(str(exc))
    elif offer:
        st.info("Consulta el ID indicado para preparar sus archivos.")
with chat_tab:
    st.header("Asistente inteligente")
    st.caption("Pregunta por oportunidades y consulta las fuentes utilizadas para responder.")
    st.button("Nueva conversación", on_click=new_conversation,
              help="Inicia una sesión nueva y borra el contexto mostrado en esta pestaña.")
    st.caption("La conversación se conserva mientras esta pestaña permanezca abierta; al recargar se inicia una nueva sesión.")
    if st.session_state.get("logout_unconfirmed"):
        st.warning("No se confirmó el cierre de aprobación anterior en el servidor. El token anterior vencerá automáticamente.")
    with st.expander("Buscar una oportunidad y preparar propuesta", expanded=True):
        st.caption("Busca en los procesos recientes consultados en SECOP. Selecciona uno y autoriza la generación cuando estés listo.")
        with st.form("chat_opportunity_search"):
            chat_search = st.text_input("¿Qué oportunidad buscas?", placeholder="Ejemplo: vigilancia, salud o ID del proceso")
            search_submitted = st.form_submit_button("Buscar oportunidades")
        if search_submitted:
            with st.spinner("Consultando oportunidades recientes…"):
                search_result = call("GET", "/oportunidades-orquestadas")
            if search_result is not None:
                term = chat_search.strip().casefold()
                items = search_result.get("items", [])
                st.session_state.chat_opportunities = [item for item in items if isinstance(item, dict)
                    and item.get("processId") and (not term or term in " ".join(str(item.get(key) or "")
                    for key in ("title", "entity", "processId", "description")).casefold())]
                st.session_state.chat_search_term = chat_search.strip()
                st.session_state.pop("chat_generated_id", None)
                st.session_state.chat_search_warning = search_result.get("warning")
        if "chat_opportunities" in st.session_state:
            if st.session_state.get("chat_search_warning"):
                st.caption(str(st.session_state.chat_search_warning))
            found = st.session_state.chat_opportunities
            if not found:
                st.info("No hay coincidencias en los procesos recientes consultados. Prueba otro término o usa un ID en Preparar oferta.")
            else:
                options = {str(item["processId"]): item for item in found}
                selected_id = st.selectbox("Elige una oportunidad", list(options), key="chat_selected_opportunity",
                    format_func=lambda value: value + " · " + str(options[value].get("title") or "Sin título"))
                selected = options[selected_id]
                st.write("Entidad:", selected.get("entity") or "No informada", "· Presupuesto COP:", selected.get("budgetCop") or "No informado")
                st.write("Estado:", selected.get("sourceStatus") or "No informado", "· Cierre:", selected.get("deadlineAt") or "No informado")
                demo = st.checkbox("Generar como demostración con datos ficticios", key="chat_proposal_demo")
                st.caption("La generación consultará de nuevo el proceso y puede consumir saldo de OpenRouter. Requiere tu autorización.")
                if st.button("Autorizo generar la propuesta", key="chat_authorize_proposal", type="primary"):
                    clear_draft()
                    with st.spinner("Verificando el proceso y preparando la propuesta…"):
                        proposal = call("POST", "/borrador-orquestado", json={
                            "processId": selected_id, "includeProposalSections": True, "syntheticDemo": demo})
                    if proposal:
                        st.session_state.draft = proposal
                        st.session_state.chat_generated_id = selected_id
                        st.session_state.chat_offer_handoff = selected_id
                        st.rerun()
                if st.session_state.get("chat_generated_id") == selected_id and st.session_state.get("draft"):
                    generated = st.session_state.draft
                    if generated.get("syntheticDemo") or generated.get("syntheticCompany"):
                        st.warning("Resultado con datos ficticios: demostración que requiere revisión humana.")
                    st.success("Solicitud completada. Abre Preparar oferta para revisar el resultado y reunir tus archivos.")
                    if generated.get("status") == "blocked" or not generated.get("modelInvoked", False):
                        st.info("La generación puede estar bloqueada por vigencia, pliegos o datos. Revisa los motivos en Preparar oferta.")
    for message_index, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"]):
            st.write(message["content"])
            chart = message.get("chart")
            if chart:
                st.subheader(chart["title"])
                st.bar_chart(pd.DataFrame(chart["rows"]).set_index("Proceso"))
                st.caption("Fuente: " + chart["source"] + " · Consultado: " + chart["retrievedAt"])
            if message.get("warnings"):
                st.warning(" · ".join(message["warnings"]))
            if message.get("evidence"):
                with st.expander("Evidencia"):
                    st.json(message["evidence"])
            pending = message.get("pendingAction")
            if (isinstance(pending, dict) and pending.get("type") == "prepare_registration"
                    and isinstance(pending.get("processId"), str)
                    and re.fullmatch(r"CO1\.REQ\.[0-9]{1,20}", pending["processId"], re.I)):
                st.caption("Esta sugerencia aún no crea ni confirma un registro. Debes revisarlo y confirmar por separado.")
                if st.button("Revisar este proceso en Propuestas", key=f"chat_pending_{message_index}"):
                    clear_draft()
                    st.session_state.chat_offer_handoff = pending["processId"].upper()
                    st.session_state.chat_pending_notice = True
                    st.rerun()
    if st.session_state.pop("chat_pending_notice", False):
        st.info("Proceso seleccionado. Abre Propuestas para revisarlo; no se ha creado ni confirmado ningún registro.")
    prompt = st.chat_input("Escribe tu consulta")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Consultando…"):
                result = call("POST", "/chat-control", json={"sessionId": st.session_state.session_id,
                                                      "chatInput": prompt, "requestId": str(uuid4())})
            if result:
                output = result.get("output", "Respuesta incompleta")
                st.write(output)
                chart = chart_from_evidence(prompt, result.get("evidence", []))
                if chart:
                    st.subheader(chart["title"])
                    st.bar_chart(pd.DataFrame(chart["rows"]).set_index("Proceso"))
                    st.caption("Fuente: " + chart["source"] + " · Consultado: " + chart["retrievedAt"])
                elif any(word in prompt.casefold() for word in ("gráfic", "grafic", "visualiz", "compar", "diagrama", "distribución", "distribucion")):
                    st.info("No puedo generar esa gráfica con los datos estructurados disponibles. Pide una comparación de presupuestos de oportunidades con evidencia de SECOP.")
                st.session_state.messages.append({"role": "assistant", "content": output,
                                                  "warnings": result.get("warnings", []),
                                                  "evidence": result.get("evidence", []), "chart": chart,
                                                  "pendingAction": result.get("pendingAction")})
                if result.get("warnings"):
                    st.warning(" · ".join(result["warnings"]))
                if result.get("evidence"):
                    with st.expander("Evidencia"):
                        st.json(result["evidence"])
                st.rerun()
with alert_tab:
    st.write("Alertas generadas para revisión")
    if st.button("Consultar alertas"):
        with st.spinner("Consultando…"):
            data = call("GET", "/alertas")
        if data:
            if not data.get("items"):
                st.info("No hay alertas registradas.")
            for alert in data.get("items", []):
                with st.expander(f"{alert.get('processId') or 'Proceso'} · {alert.get('createdAt') or ''}"):
                    state = {"unread": "Sin leer", "read": "Leída"}.get(alert.get("status"), "Desconocido")
                    st.write("Estado:", state)
                    st.json(alert.get("payload", {}))
with radar_tab:
    st.write("Últimos procesos publicados en SECOP II")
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
                    st.write("Presupuesto COP:", item.get("budgetCop") or "No informado")
                    st.write("Estado en fuente:", item.get("sourceStatus") or "Desconocido")
                    st.write("Vigencia:", item.get("vigency") or "Indeterminada")
                    st.write("Fecha de recepción:", item.get("deadlineAt") or "No informada")
                    if item.get("sourceUrl"):
                        st.write(item["sourceUrl"])
                    st.json(item.get("raw", {}))
            if not data.get("items"):
                st.info("La consulta no devolvió resultados.")
    manual_process_id = st.text_input("O consultar un proceso por ID", key="manual_process_id",
                                      placeholder="Ejemplo: CO1.REQ.4431013")
    if st.button("Verificar y preparar expediente interno", key="prepare_by_process_id"):
        if not manual_process_id.strip():
            st.warning("Escribe el ID del proceso SECOP.")
        else:
            with st.spinner("Verificando el estado oficial, comparables y datos empresariales…"):
                result = call("POST", "/borrador-orquestado", json={"processId": manual_process_id.strip()})
            if result:
                st.session_state.draft = result
    if st.button("Preparar secciones narrativas para revisión", key="prepare_narrative_by_process_id"):
        if not manual_process_id.strip():
            st.warning("Escribe el ID del proceso SECOP.")
        else:
            with st.spinner("Comprobando vigencia, pliegos versionados y datos empresariales reales…"):
                result = call("POST", "/borrador-orquestado", json={
                    "processId": manual_process_id.strip(), "includeProposalSections": True})
            if result:
                st.session_state.draft = result
    st.caption("Para ensayar con la empresa ficticia, genera una demostración identificada en los archivos descargables.")
    if st.button("Generar propuesta de demostración sintética", key="prepare_synthetic_demo"):
        if not manual_process_id.strip():
            st.warning("Escribe el ID del proceso SECOP.")
        else:
            with st.spinner("Preparando demostración con datos sintéticos…"):
                result = call("POST", "/borrador-orquestado", json={
                    "processId": manual_process_id.strip(), "includeProposalSections": True,
                    "syntheticDemo": True})
            if result:
                st.session_state.draft = result
    opportunities = st.session_state.get("radar_items", [])
    choices = {f"{item.get('processId')} · {item.get('title') or 'Sin título'}": item.get("processId")
               for item in opportunities if item.get("processId")}
    if choices:
        selection = st.selectbox("Selecciona un proceso de la última consulta", list(choices), on_change=clear_draft)
        if st.button("Preparar borrador parcial"):
            result = call("POST", "/borrador-orquestado", json={"processId": choices[selection]})
            if result:
                st.session_state.draft = result
        if st.button("Preparar secciones narrativas para revisión", key="prepare_narrative_from_radar"):
            result = call("POST", "/borrador-orquestado", json={
                "processId": choices[selection], "includeProposalSections": True})
            if result:
                st.session_state.draft = result
    if st.session_state.get("draft"):
        with st.container():
            st.subheader("Borrador parcial")
            if st.session_state.draft.get("syntheticDemo"):
                st.error("DEMOSTRACIÓN: los datos empresariales son ficticios. Este documento no acredita elegibilidad ni constituye una oferta.")
            if st.session_state.draft.get("vigency") != "vigente":
                st.error("SECOP no confirma una oportunidad vigente. Este expediente es interno y no se puede presentar.")
            else:
                st.warning("Expediente interno; pliegos, habilitación y aprobación humana requieren revisión.")
            with st.expander("Ver datos y trazabilidad completos"):
                st.json(st.session_state.draft)
            market = st.session_state.draft.get("historicalComparables") or {}
            if market.get("status") == "ok":
                contracts = market.get("contracts", {})
                suppliers = contracts.get("topAwardedSuppliers", {})
                monthly = contracts.get("monthlyAwards", {})
                with st.expander("Adjudicatarios anteriores y evolución mensual", expanded=False):
                    st.caption("Resumen SECOP agrupado por código UNSPSC y tipo de contrato. Es histórico descriptivo; no es recomendación ni predicción.")
                    supplier_period = suppliers.get("period", {})
                    st.write("Top adjudicatarios · período:", supplier_period.get("startInclusive"), "a", supplier_period.get("endExclusive"))
                    st.caption("Fuente: " + str(suppliers.get("source") or "No informada"))
                    if suppliers.get("aggregateRows"):
                        st.dataframe(suppliers["aggregateRows"], hide_index=True, use_container_width=True)
                    else:
                        st.info("No hay adjudicatarios agregados para esta cohorte.")
                    monthly_period = monthly.get("period", {})
                    st.write("Serie mensual por fecha de firma · período:", monthly_period.get("startInclusive"), "a", monthly_period.get("endExclusive"))
                    st.caption("Fuente: " + str(monthly.get("source") or "No informada"))
                    if monthly.get("aggregateRows"):
                        st.line_chart({row["month"]: row["contractCount"] for row in monthly["aggregateRows"]})
                        st.dataframe(monthly["aggregateRows"], hide_index=True, use_container_width=True)
                    else:
                        st.info("No hay contratos con fecha de firma en el período.")
            if "proposalSections" in st.session_state.draft:
                st.subheader("Secciones narrativas para revisión")
                narrative_status = st.session_state.draft.get("narrativeStatus", "pendiente")
                if narrative_status == "blocked":
                    st.warning("Generación bloqueada. Se muestra una plantilla vacía y no se invocó el modelo.")
                else:
                    st.warning("Contenido de apoyo; cada sección requiere revisión humana y no se puede enviar desde aquí.")
                for section in st.session_state.draft.get("proposalSections", []):
                    with st.expander(section.get("title") or section.get("id") or "Sección", expanded=True):
                        if section.get("content"):
                            st.write(section["content"])
                        else:
                            st.caption("Plantilla vacía; no se generó contenido.")
                        if section.get("reason"):
                            st.info(section["reason"])
                        if section.get("sources"):
                            st.write("Fuentes:", section["sources"])
                        st.caption("Revisión humana: obligatoria")
            st.download_button("Descargar borrador parcial PDF", render_partial_draft_pdf(st.session_state.draft),
                               file_name="borrador_parcial_interno.pdf", mime="application/pdf")
            st.download_button("Descargar borrador parcial DOCX", render_partial_draft_docx(st.session_state.draft),
                               file_name="borrador_parcial_interno.docx",
                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            st.download_button("Descargar evaluación interna XLSX", render_proposal_packet_xlsx(st.session_state.draft),
                               file_name="evaluacion_interna.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            st.download_button("Descargar paquete interno ZIP", render_internal_draft_zip(st.session_state.draft),
                               file_name="expediente_interno_preparacion.zip", mime="application/zip")
            st.subheader("Registrar para seguimiento")
            st.caption("El registro conserva las brechas y no presenta una oferta en SECOP.")
            if "review_auth" not in st.session_state:
                reviewer_login("approval_login")
            else:
                if st.button("Cerrar sesión del aprobador"):
                    reviewer_logout()
                if "registration" not in st.session_state:
                    if st.button("Preparar registro para revisión"):
                        prepare_id = st.session_state.setdefault("registration_key", str(uuid4()))
                        result = call("POST", "/aprobacion-preparar", json={
                            "sessionId": st.session_state.session_id,
                            "sessionToken": st.session_state.review_auth,
                            "prepareId": prepare_id, "processId": st.session_state.draft["processId"]})
                        if result:
                            st.session_state.registration = result
                            st.rerun()
                else:
                    registration = st.session_state.registration
                    st.info("Revisa esta versión y sus datos faltantes antes de registrar.")
                    st.json(registration["draft"])
                    st.caption("La acción vence: " + registration["expiresAt"])
                    if "registration_receipt" in st.session_state:
                        st.success("Registro confirmado para seguimiento.")
                        st.json(st.session_state.registration_receipt)
                    else:
                        checked = st.checkbox("He revisado el borrador parcial y confirmo su registro para seguimiento.")
                        if st.button("Confirmar registro", disabled=not checked) and checked:
                            result = call("POST", "/aprobacion-confirmar", json={
                                "sessionId": st.session_state.session_id,
                                "sessionToken": st.session_state.review_auth,
                                "actionId": registration["actionId"], "proposalId": registration["proposalId"],
                                "version": registration["version"], "contentHash": registration["contentHash"],
                                "idempotencyKey": registration["idempotencyKey"], "confirmed": True})
                            if result:
                                st.session_state.registration_receipt = result
                                st.session_state.pop("saved_registrations", None)
                                st.rerun()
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
            for alert in data.get("alerts", []):
                st.warning(f"Posible afinidad · {alert.get('title') or alert.get('processId')} · {alert.get('warning')}")
            with st.expander("Filtros de la consulta"):
                st.json(data.get("filters", {}))
            for item in data.get("items", []):
                with st.expander(f"{item.get('title') or 'Proceso sin título'} · {item.get('processId') or 'ID no disponible'}"):
                    st.write("Entidad:", item.get("entity") or "Desconocida")
                    st.write("Estado en fuente:", item.get("sourceStatus") or "Desconocido")
                    st.write("Vigencia:", item.get("vigency") or "Indeterminada")
                    st.write("Fecha de recepción:", item.get("deadlineAt") or "No informada")
                    if item.get("sourceUrl"):
                        st.write(item["sourceUrl"])
                    st.write("Afinidad relativa:", item.get("score") if item.get("score") is not None else "Desconocida")
                    st.write("Términos coincidentes:", ", ".join(item.get("sharedTerms", [])) or "Ninguno")
                    st.write("Evaluación financiera, operativa y de experiencia (preliminar)")
                    st.json(item.get("companyAssessment", {}))
                    st.json(item.get("raw", {}))
with company_tab:
    st.write("Consulta del CSV empresarial configurado")
    if st.button("Consultar empresa"):
        with st.spinner("Consultando…"):
            data = call("GET", "/empresa")
        if data:
            if data.get("synthetic"):
                st.warning("Datos ficticios para pruebas")
            st.caption(f"Archivo SHA-256: {data.get('sha256', '')} · Mapeo SHA-256: {data.get('mappingHash', '')}")
            st.subheader("Inventario")
            st.dataframe(data.get("inventory", []), hide_index=True, use_container_width=True)
            st.subheader("Caja")
            st.write("Saldo real calculado:", data.get("cashBalanceCop") or "Desconocido")
            st.dataframe(data.get("cashEvents", []), hide_index=True, use_container_width=True)
            sections = data.get("companyData", {})
            labels = {"perfil": "Perfil empresarial", "inventario": "Inventario original completo",
                      "finanzas": "Registros financieros", "ejecucion": "Capacidad de ejecución",
                      "experiencia": "Experiencia", "registro_propuestas": "Registro de propuestas",
                      "secop_procesos_bandeja": "Bandeja SECOP", "secop_contratos_referencia": "Contratos de referencia"}
            for section, label in labels.items():
                records = sections.get(section, [])
                if records:
                    with st.expander(f"{label} · {len(records)} registros"):
                        st.dataframe([item["data"] for item in records], hide_index=True, use_container_width=True)
            if sections.get("metadatos"):
                st.caption("Fuente: " + str(sections["metadatos"][0]["data"].get("sourceFile", "")))
            for limitation in data.get("limitations", []):
                st.info(limitation)
    if st.button("Consultar calendario de caja"):
        data = call("GET", "/caja")
        if data:
            if data.get("synthetic"):
                st.warning("Datos ficticios para pruebas")
            st.subheader("Movimientos reales")
            st.json(data.get("actual", {}))
            st.subheader("Escenario con proyecciones")
            st.json(data.get("projected", {}))
with scenario_tab:
    st.write("Simulación simplificada de costos y liquidez")
    with st.form("scenario"):
        direct = st.number_input("Costos directos COP", min_value=0, value=1000000, step=10000)
        indirect = st.number_input("Costos indirectos COP", min_value=0, value=100000, step=10000)
        contingency = st.number_input("Contingencia", min_value=0.0, max_value=1.0, value=0.05, step=0.01)
        price = st.number_input("Precio COP", min_value=1, value=1400000, step=10000)
        margin = st.number_input("Margen mínimo", min_value=0.0, max_value=0.99, value=0.1, step=0.01)
        cash_known = st.checkbox("Conozco la caja disponible")
        cash = st.number_input("Caja disponible COP", min_value=0, value=800000, step=10000)
        submitted = st.form_submit_button("Calcular")
    if submitted:
        result = call("POST", "/escenario", json={"direct": str(direct), "indirect": str(indirect),
            "contingencyRate": str(contingency), "price": str(price), "minMargin": str(margin),
            "cash": str(cash) if cash_known else None})
        if result:
            st.json(result)
            st.download_button("Descargar escenario interno XLSX", render_internal_scenario_xlsx(result),
                               file_name="escenario_interno.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    st.subheader("Comparar precios")
    st.caption("La competitividad por precio es un supuesto que debe estar respaldado por las reglas del proceso.")
    with st.form("scenarios"):
        comparison_direct = st.number_input("Costos directos para comparación COP", min_value=0, value=1000000, step=10000)
        comparison_indirect = st.number_input("Costos indirectos para comparación COP", min_value=0, value=100000, step=10000)
        comparison_contingency = st.number_input("Contingencia para comparación", min_value=0.0, max_value=1.0, value=0.05, step=0.01,
                                                 help="Proporción aplicada al costo directo e indirecto.")
        comparison_budget = st.number_input("Presupuesto máximo COP", min_value=1, value=1600000, step=10000)
        comparison_margin = st.number_input("Margen mínimo requerido", min_value=0.0, max_value=0.99, value=0.10, step=0.01)
        comparison_cash_known = st.checkbox("Conozco la caja para comparar")
        comparison_cash = st.number_input("Caja para comparación COP", min_value=0, value=2000000, step=10000)
        comparison_strategy = st.selectbox("Estrategia", ["equilibrado", "rentabilidad", "competitividad"])
        price_criterion = st.checkbox("El proceso permite comparar competitividad por precio",
                                      help="Activa un ranking indicativo solo si también indicas el riesgo.")
        risk_known = st.checkbox("Tengo una valoración de riesgo", help="Sin una valoración de riesgo no se calcula ranking.")
        risk = st.number_input("Riesgo asumido entre 0 y 1", min_value=0.0, max_value=1.0, value=0.5, step=0.1)
        comparison_count = st.slider("Cantidad de precios a comparar", min_value=5, max_value=50, value=20, step=5)
        compare = st.form_submit_button("Comparar escenarios")
    if compare:
        data = call("POST", "/escenarios-orquestados", json={"direct": str(comparison_direct), "indirect": str(comparison_indirect),
            "contingencyRate": str(comparison_contingency), "budget": str(comparison_budget), "minMargin": str(comparison_margin),
            "cash": str(comparison_cash) if comparison_cash_known else None, "strategy": comparison_strategy,
            "risk": str(risk) if risk_known else None, "priceCompetitiveness": price_criterion,
            "count": comparison_count})
        if data:
            if data.get("reason"):
                st.warning(data["reason"])
            scenarios = data.get("scenarios", [])
            if scenarios:
                st.subheader("Resultados de la comparación")
                if data.get("ranked"):
                    best = scenarios[0]
                    st.success("Mejor posición según los pesos de esta estrategia. No representa una probabilidad de adjudicación.")
                    metrics = st.columns(4)
                    metrics[0].metric("Precio", f"COP {float(best['priceCop']):,.0f}")
                    metrics[1].metric("Utilidad", f"COP {float(best['profitCop']):,.0f}")
                    metrics[2].metric("Margen", f"{float(best['margin']):.1%}")
                    metrics[3].metric("Liquidez", "Suficiente" if best["financialFeasible"] else "Insuficiente")
                else:
                    st.info("Se muestran escenarios factibles y no factibles; falta evidencia para ordenarlos por competitividad.")
                st.dataframe(scenarios, hide_index=True, use_container_width=True)
            with st.expander("Cómo se calculan y límites"):
                st.caption("La estrategia pondera margen, posición del precio dentro del rango y riesgo informado. No incorpora pliegos, costos no declarados ni probabilidad de ganar.")
                for assumption in data.get("assumptions", []):
                    st.write("• " + assumption)

with documents_tab:
    st.write("Extraer texto de un PDF para revisión")
    uploaded = st.file_uploader("Documento PDF", type=["pdf"], help="Máximo 10 MB y 100 páginas")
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
        if result:
            extraction = result["extraction"]
            st.caption("SHA-256: " + extraction["sha256"])
            if extraction["warning"]:
                st.warning(extraction["warning"])
            for page in extraction["pages"]:
                with st.expander(f"Página {page['page']}"):
                    st.text(page["text"] or "Sin texto extraíble")
            if st.button("Buscar posibles requisitos"):
                candidates = result["requirements"]
                st.warning(candidates["warning"])
                if candidates["candidates"]:
                    st.dataframe(candidates["candidates"], hide_index=True, use_container_width=True)
                else:
                    st.info("No se encontraron coincidencias con las reglas disponibles.")
            st.download_button("Descargar informe PDF", render_extraction_report(extraction),
                               file_name="informe_extraccion.pdf", mime="application/pdf")
            process_id = st.text_input("ID del proceso importado", key="document_process_id")
            if st.button("Registrar documento o adenda"):
                if not process_id.strip():
                    st.error("Indica el ID del proceso importado")
                else:
                    version = call("POST", "/documentos-versionar", json={
                        "processId": process_id.strip(), "contentBase64": base64.b64encode(content).decode("ascii")})
                    if version:
                        if version.get("changed"):
                            st.success(f"Documento registrado con versión {version['version']}. Los borradores anteriores requieren revisión.")
                        else:
                            st.info(f"El documento ya estaba registrado con versión {version['version']}.")

with records_tab:
    st.write("Borradores registrados para seguimiento")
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
                draft = record.get("draft", {})
                title = draft.get("title") or draft.get("processId") or "Borrador"
                with st.expander(f"{title} · {record.get('persistedAt', '')}"):
                    st.caption("Recibo: " + str(record.get("receiptId", "")))
                    st.json(draft)
                    st.download_button("Descargar PDF", render_partial_draft_pdf(draft),
                                       file_name="borrador_registrado.pdf", mime="application/pdf",
                                       key="record-pdf-" + str(record.get("receiptId", "")))
