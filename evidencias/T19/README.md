# T19 — Dashboard del expediente y escenarios

Estado: recorrido funcional probado; revisión visual en Chrome headless completada.

## Expediente

El tab Radar acepta un ID manual y una oportunidad de la consulta. El botón de expediente llama `POST /webhook/v1/borrador-orquestado`; una acción separada solicita secciones narrativas de demostración. El dashboard muestra el estado del gate, motivos, secciones y fuentes, y ofrece descargas PDF/DOCX/XLSX/ZIP.

La definición del workflow `SECOP oportunidades, radar y borradores v4` agrupa radar, afinidad, expediente y la rama narrativa. En el modo de demostración, la empresa sintética y su hash deben coincidir; el resultado se identifica como ficticio, requiere revisión humana y conserva `submissionAllowed=false`. La ruta ordinaria mantiene los requisitos oficiales de vigencia, pliegos versionados y empresa real.

Prueba integrada registrada: la rama demo respondió HTTP 200, invocó el modelo y devolvió cinco secciones con fuentes; la ruta ordinaria del mismo caso devolvió HTTP 200 bloqueado, `modelInvoked=false` y `submissionAllowed=false`. El dashboard HTTPS respondió HTTP 200.

## Escenarios

El tab de escenarios permite ajustar contingencia, presupuesto, margen mínimo, liquidez conocida, estrategia, riesgo y cantidad de precios. Resume la fila mejor posicionada cuando el ranking está habilitado y aclara que no estima una probabilidad de adjudicación. La evidencia de fórmula, límites y pruebas está en `evidencias/T16/README.md`.

## Límites

La inspección visual confirmó el encabezado, navegación por pestañas y formulario de escenarios en Chrome. La interfaz también se verifica con AppTest. La prueba de propuesta es una demostración sintética, no una oferta, y no demuestra elegibilidad. Para probar la ruta ordinaria con redacción hacen falta pliegos oficiales versionados y datos empresariales reales.

## Rediseño del panel — 2026-11-30

Se incorporó una vista Inicio con actualización explícita de oportunidades y alertas vía n8n, indicadores por sesión, búsqueda por texto y tabla seleccionable. Las métricas muestran un guion antes de consultar y están limitadas a la muestra devuelta. El asistente dibuja una gráfica de presupuestos únicamente cuando la pregunta solicita visualización de valores y hay filas estructuradas con fuente dentro de evidencia; si faltan datos, informa la ausencia. No utiliza cifras del texto generado por el modelo. Se conserva autorización explícita antes de generar una propuesta.

Prueba focalizada: `.venv/bin/python -m pytest -q tests/test_dashboard_visualizations.py tests/test_ui.py` → **13 aprobadas**. Cubre filtros sobre respuestas fixture de n8n, selección y autorización previa ya existente, e invariantes de fuente y valores para gráficas. `impeccable detect --json --changed` → `[]`; no equivale a una auditoría visual exhaustiva.

Vista aislada Streamlit 1.45.1 en Chrome headless: nueve pestañas seleccionadas y mostradas sin excepción visible. Capturas: `inicio-desktop.png` (1366 × 1100) e `inicio-movil.png` (390 × 844). El ancho de documento móvil fue 390 px; las pestañas adicionales requieren desplazamiento horizontal. Se revisó la presentación vacía, no todos los resultados ni gestos con datos reales. Falta prueba con usuario, comprobación visual de los estados poblados y accesibilidad asistiva, y ampliación de gráficos basados en otras estructuras de evidencia. No se ejecutó una generación OpenRouter en esta revisión.

## Búsqueda personalizada por inventario

El inicio y la búsqueda del asistente consultan el workflow de afinidad; sus coincidencias se ordenan frente al inventario empresarial y presentan términos compartidos, estado y aviso de que no acreditan habilitación. La búsqueda del asistente permite elegir explícitamente todos los procesos recientes. Los datos sintéticos producen un aviso; no se generan propuestas sin el botón de autorización. El workflow fuente aumenta la muestra acotada de 20 a 100 registros SECOP recientes. La comparación sigue siendo léxica sobre inventario, no una búsqueda exhaustiva ni una evaluación de experiencia, pliegos o elegibilidad. Se excluyen palabras genéricas de contratación para reducir coincidencias engañosas.

Pruebas en fixtures: `.venv/bin/python -m pytest -q tests/test_ui.py tests/test_relevance.py tests/test_workflows.py` → **29 aprobadas**. La definición actualizada requiere importación/despliegue y verificación live antes de afirmar que la instancia aplica el límite de 100 registros.

## Búsqueda dirigida por UNSPSC, afinidad multicriterio y UX unificada — 2026-11-30

Se corrigió la consulta SECOP SODA (`p6dx-8zbt`) que ordenaba por `fecha_de_publicacion_del DESC` sin filtrar nulos (`NULLS FIRST`), lo que devolvía borradores y cancelados antiguos. Se añadió el nodo `Preparar consulta SECOP` en `radar_orquestado.json` para filtrar `fecha_de_publicacion_del IS NOT NULL AND estado_del_procedimiento = 'Publicado'` y priorizar los códigos UNSPSC del perfil y experiencia empresarial (además de filtros opcionales `q`, `department` y `onlyVigente`), y se actualizó `Oportunidades · Consultar SECOP` con `fecha_de_publicacion_del IS NOT NULL`. `processing/relevance.py` incorporó vocabulario TI/electrónica/redes/UPS/impresión/soporte/software y afinidad multicriterio (`0–100`, etiqueta `Alta`/`Media`/`Baja` y `matchReasons` en español), priorizando procesos vigentes sin crear falsos positivos por región sola. En `app/app.py`, se añadió formulario de búsqueda personalizada en `Oportunidades`, tabla enriquecida en `Inicio`, y se unificó el flujo de revisión, descargas y confirmación controlada en `Propuestas`.

Verificación live 2026-11-30 tras desplegar workflows y reconstruir `processing` y `streamlit`:
- `GET http://n8n:5678/webhook/v1/afinidad-orquestada` → HTTP 200, `100` procesos analizados, `37` procesos **vigentes** con afinidad > 0 (ej. `CO1.REQ.11438852` con `Alta 90`, `CO1.REQ.11439143` con `Alta 75`, `CO1.REQ.11437393` con `Alta 72`).
- `GET http://n8n:5678/webhook/v1/afinidad-orquestada?q=portatiles&onlyVigente=1` → HTTP 200, `1` resultado (`CO1.REQ.11434585`; el parámetro `$q` de SODA distingue tildes como `portátiles` vs `portatiles`).
- `https://localhost:8443` → HTTP 200 tras reconstruir `streamlit`.
- Suite completa: `.venv/bin/python -m pytest -q` → **162 aprobadas, 1 advertencia de deprecación**.

## Rediseño gráfico amigable y verificación visual — 2026-11-30

Se actualizó el tema en `app/.streamlit/config.toml` y la capa visual en `app/app.py` (modo Operate): cabecera con isotipo SVG geométrico, chip discreto de sesión activa, barra lateral con estado en tiempo real y guía en 3 pasos, tarjetas delimitadas, numerales tabulares, botones redondeados de alto contraste y badges semánticos de vigencia.

Inspección visual en Google Chrome headless (`https://localhost:8443`) tras el último despliegue:
- `evidencias/T19/inicio-desktop.png` (`1440×960`): barra lateral, cabecera SVG, pestañas en píldora, tarjeta principal con CTA, cuatro métricas y bloques de oportunidades/alertas/propuesta renderizados sin superposiciones.
- `evidencias/T19/inicio-movil.png` (`390×844`): cabecera adaptada, icono SVG fijo (`flex-shrink: 0`), botón principal a ancho completo y métricas apiladas verticalmente.

## Consolidación a 4 pestañas, análisis ejecutivo de propuestas y corrección DOM — 2026-11-30

Se resolvieron dos incidentes reportados en el uso real:
1. **Error React `NotFoundError: removeChild` y transferencia `Asistente -> Propuestas` (`app/app.py`)**: se eliminaron las llamadas `st.rerun()` dentro de `st.chat_message` y `chat_authorize_proposal`, manteniendo la propagación directa de `st.session_state.draft` y `st.session_state.offer_process_id` antes de renderizar la pestaña `Propuestas` y removiendo restricciones que ocultaban la propuesta activa o anidaban expansores (`st.expander`). Además, `Propuestas` ahora renderiza un panel ejecutivo con 4 KPIs, diagnóstico financiero/operativo/experiencia en lenguaje claro, brechas por verificar, tarjetas formateadas para las 5 secciones y herramientas integradas de escenarios y pliegos PDF.
2. **Consolidación de 9 pestañas a 4 (`Oportunidades`, `Asistente`, `Propuestas`, `Empresa y Registros`)**: preserva el 100% de las funcionalidades con menos navegación entre vistas.

Verificación ejecutada tras los cambios:
- Suite completa: `.venv/bin/python -m pytest -q` → **166 aprobadas, 1 advertencia de deprecación** (incluye nuevas pruebas de las 4 pestañas, transferencia directa a `Propuestas`, parseo de JSON con cercos markdown en `radar_orquestado` y ausencia de diccionarios crudos en PDF/DOCX/XLSX).
- Probe live `POST http://n8n:5678/webhook/v1/borrador-orquestado` (`CO1.REQ.11438852`, `includeProposalSections=true`, `syntheticDemo=true`) → HTTP `200`, `narrativeStatus=needs_human_review`, 5/5 secciones redactadas (`81–92` palabras c/u) con fuentes verificadas; exportación verificada en PDF (`12.696` B), DOCX (`6.160` B) y XLSX (`14.905` B).
- Google Chrome headless CDP (`https://localhost:8443`): 4 pestañas (`['Oportunidades', 'Asistente', 'Propuestas', 'Empresa y Registros']`) renderizadas y recorridas sin errores JS/DOM (`window.__secopErrors == []`), recarga preservando `?session=` y capturas actualizadas en `inicio-desktop.png` e `inicio-movil.png`.

## Corrección definitiva de `removeChild`, flujo directo a Propuestas y formato oficial SECOP II — 2026-11-30

1. **Parche de raíz contra `NotFoundError: removeChild`**: `app/patch_streamlit_index.py` (ejecutado en `app/Dockerfile`) fija `<html lang="es" translate="no" class="notranslate">`, `<meta name="google" content="notranslate" />` e inyecta `<!-- secop-dom-guard -->` en el `index.html` de Streamlit para evitar que traductores automáticos muten el DOM de React o lancen `NotFoundError`.
2. **Traspaso directo y enfoque automático a Propuestas**: desde `Oportunidades` (`home_prepare`, botones manuales y de radar) y desde `Asistente` (mensajes con IDs `CO1.REQ.*` respaldados por evidencia, acciones pendientes y búsqueda guiada) la generación actualiza `draft` + `offer_process_id` y cambia automáticamente a la pestaña `Propuestas`.
3. **Estructura oficial SECOP II en UI**: `Propuestas` presenta la tabla de bloques SECOP II (`Formato 1`, `Bloques A1–A4`, `Bloque B` sin valores económicos y `Bloque C`), el borrador editable de **Formato 1 – Carta de Presentación de la Oferta** con descarga `.txt`, diagnóstico financiero/operativo/experiencia (corrigiendo escape de `$` para evitar render LaTeX y ajuste de KPIs) y simulador con presupuesto de referencia.

Verificación tras el último build (`processing` + `streamlit`):
- `.venv/bin/python -m pytest -q` → **169 aprobadas, 1 advertencia de deprecación**.
- HTML servido en `https://localhost:8443`: `LANG_ES=True`, `META=True`, `GUARD=True`.
- Auditoría live en Chrome headless CDP (`https://localhost:8443`): prueba simulada de reparenting `<font>` + `removeChild` superada (`{'survived': True}`), generación en vivo de `CO1.REQ.11438852` (`syntheticDemo=true`) completada con `Formato 1` y secciones en pantalla (`window.__secopErrors == []`), recarga preservando `?session=` (`window.__secopErrors == []`) y capturas verificadas en `inicio-desktop.png`, `propuestas-desktop.png` (`1440×1750`) e `inicio-movil.png`.

## Gráficos de margen, escalado al presupuesto y organización de Propuestas — 2026-12-01

1. **Gráficos Altair en el simulador (`processing/dashboard_visualizations.py`, `app/app.py`)**:
   - `proposal_margin_breakdown` y `render_proposal_margin_charts`: muestran 4 métricas con delta frente al margen mínimo (`pp vs. mín.`) y dos gráficos de barras lado a lado: **Margen de la propuesta vs. mínimo (%)** (con línea punteada de umbral y semántica de cumplimiento) y **Composición del precio ofertado (COP)** (costos directos, indirectos, contingencia y utilidad), además de persistir el último resultado en `st.session_state` entre recargas.
   - `scenarios_margin_chart_rows` y `render_scenarios_comparison_charts`: gráfico de barras **Margen (%) por nivel de precio comparado** diferenciando `Mejor estrategia`, `Factible` y `Revisar`, junto con tabla en español.
2. **Escalado automático de costos al proyecto activo (`estimate_project_cost_baseline`)**: al cargar un proceso con presupuesto oficial (por ejemplo `$125.538.258 COP`) o pulsar **«Usar presupuesto y liquidez del proceso activo»**, el simulador y el comparador precargan costos directos (`72%`), indirectos (`10%`), contingencia (`5%`), precio, presupuesto y liquidez proporcionales como base editable con aviso explícito (evitando márgenes distorsionados por montos por defecto pequeños).
3. **Reorganización de `Propuestas` e histórico de mercado interpretable**:
   - Barra horizontal de acceso rápido `.secop-subnav` con 5 anclas (`Resumen y Diagnóstico`, `Simulador y Margen`, `Propuesta SECOP II`, `Pliegos PDF`, `Entrega y Registro`), barra superior de descargas rápidas (`DOCX`, `PDF`, `XLSX`, `ZIP`), grillas de 3 columnas en formularios y `Formato 1` colapsable por defecto.
   - En `render_comparables`, las tablas usan columnas en español (`Proveedor adjudicado`, `Contratos ganados`, `Valor mediano por contrato (COP)`, `Monto total adjudicado (COP)`) y la evolución mensual reemplaza `st.line_chart` por un gráfico Altair con ejes explícitos (**X**: `Mes de firma del contrato (AAAA-MM)` · **Y**: `Cantidad de contratos adjudicados`) y tooltips con montos en COP.
4. **Verificación**:
   - Suite completa `.venv/bin/python -m pytest -q` → **181 aprobadas, 2 advertencias** (incluye pruebas en `tests/test_dashboard_visualizations.py` y `tests/test_ui.py`).
   - Contenedor `streamlit` reconstruido e inspeccionado en Chrome headless (`https://localhost:8443`): `3` gráficos Vega-Lite/Altair renderizados y `0` excepciones DOM.
