"""SECOP Intelligence UI. Business services are accessed through n8n only."""
import os
from uuid import uuid4

import requests
import streamlit as st

from processing.documents import (DocumentError, extract_pdf, identify_candidate_requirements, render_extraction_report,
                                  render_internal_scenario_xlsx, render_partial_draft_pdf,
                                  render_partial_draft_docx, render_internal_draft_zip)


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


st.set_page_config(page_title="SECOP Intelligence", page_icon="📋", layout="wide")
st.title("SECOP Intelligence")
st.caption("Exploración de oportunidades y preparación comercial")
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid4())
    st.session_state.messages = []


def clear_draft():
    st.session_state.pop("draft", None)


chat_tab, alert_tab, radar_tab, company_tab, scenario_tab, documents_tab = st.tabs(["Chat", "Alertas", "Radar", "Empresa", "Escenario", "Documentos"])
with chat_tab:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])
    prompt = st.chat_input("Escribe tu consulta")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Consultando…"):
                result = call("POST", "/chat", json={"sessionId": st.session_state.session_id,
                                                      "chatInput": prompt, "requestId": str(uuid4())})
            if result:
                output = result.get("output", "Respuesta incompleta")
                st.write(output)
                st.session_state.messages.append({"role": "assistant", "content": output})
                if result.get("warnings"):
                    st.warning(" · ".join(result["warnings"]))
                if result.get("evidence"):
                    with st.expander("Evidencia"):
                        st.json(result["evidence"])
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
            data = call("GET", "/oportunidades")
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
                    if item.get("sourceUrl"):
                        st.write(item["sourceUrl"])
                    st.json(item.get("raw", {}))
            if not data.get("items"):
                st.info("La consulta no devolvió resultados.")
    opportunities = st.session_state.get("radar_items", [])
    choices = {f"{item.get('processId')} · {item.get('title') or 'Sin título'}": item.get("processId")
               for item in opportunities if item.get("processId")}
    if choices:
        selection = st.selectbox("Selecciona un proceso de la última consulta", list(choices), on_change=clear_draft)
        if st.button("Preparar borrador parcial"):
            result = call("POST", "/borrador", json={"processId": choices[selection]})
            if result:
                st.session_state.draft = result
    if st.session_state.get("draft"):
        with st.expander("Borrador parcial", expanded=True):
            st.warning("Requiere verificación y revisión. Este borrador se conserva durante la sesión.")
            st.json(st.session_state.draft)
            st.download_button("Descargar borrador parcial PDF", render_partial_draft_pdf(st.session_state.draft),
                               file_name="borrador_parcial_interno.pdf", mime="application/pdf")
            st.download_button("Descargar borrador parcial DOCX", render_partial_draft_docx(st.session_state.draft),
                               file_name="borrador_parcial_interno.docx",
                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            st.download_button("Descargar paquete interno ZIP", render_internal_draft_zip(st.session_state.draft),
                               file_name="borrador_parcial_interno.zip", mime="application/zip")
    if st.button("Comparar con inventario"):
        with st.spinner("Consultando SECOP y calculando afinidad…"):
            data = call("GET", "/afinidad")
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
                    if item.get("sourceUrl"):
                        st.write(item["sourceUrl"])
                    st.write("Afinidad relativa:", item.get("score") if item.get("score") is not None else "Desconocida")
                    st.write("Términos coincidentes:", ", ".join(item.get("sharedTerms", [])) or "Ninguno")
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
        comparison_budget = st.number_input("Presupuesto máximo COP", min_value=1, value=1600000, step=10000)
        comparison_cash_known = st.checkbox("Conozco la caja para comparar")
        comparison_cash = st.number_input("Caja para comparación COP", min_value=0, value=2000000, step=10000)
        comparison_strategy = st.selectbox("Estrategia", ["equilibrado", "rentabilidad", "competitividad"])
        price_criterion = st.checkbox("El proceso permite comparar competitividad por precio")
        risk_known = st.checkbox("Tengo una valoración de riesgo")
        risk = st.number_input("Riesgo asumido entre 0 y 1", min_value=0.0, max_value=1.0, value=0.5, step=0.1)
        compare = st.form_submit_button("Comparar escenarios")
    if compare:
        data = call("POST", "/escenarios", json={"direct": str(comparison_direct), "indirect": str(comparison_indirect),
            "contingencyRate": "0.05", "budget": str(comparison_budget), "minMargin": "0.10",
            "cash": str(comparison_cash) if comparison_cash_known else None, "strategy": comparison_strategy,
            "risk": str(risk) if risk_known else None, "priceCompetitiveness": price_criterion})
        if data:
            if data.get("reason"):
                st.warning(data["reason"])
            for assumption in data.get("assumptions", []):
                st.info(assumption)
            st.dataframe(data.get("scenarios", []), hide_index=True, use_container_width=True)

with documents_tab:
    st.write("Extraer texto de un PDF para revisión")
    uploaded = st.file_uploader("Documento PDF", type=["pdf"], help="Máximo 10 MB y 100 páginas")
    if uploaded:
        try:
            extraction = extract_pdf(uploaded.getvalue())
        except DocumentError as exc:
            st.error(str(exc))
        else:
            st.caption("SHA-256: " + extraction["sha256"])
            if extraction["warning"]:
                st.warning(extraction["warning"])
            for page in extraction["pages"]:
                with st.expander(f"Página {page['page']}"):
                    st.text(page["text"] or "Sin texto extraíble")
            if st.button("Buscar posibles requisitos"):
                candidates = identify_candidate_requirements(extraction)
                st.warning(candidates["warning"])
                if candidates["candidates"]:
                    st.dataframe(candidates["candidates"], hide_index=True, use_container_width=True)
                else:
                    st.info("No se encontraron coincidencias con las reglas disponibles.")
            st.download_button("Descargar informe PDF", render_extraction_report(extraction),
                               file_name="informe_extraccion.pdf", mime="application/pdf")
