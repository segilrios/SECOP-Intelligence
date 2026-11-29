# SPEC — SECOP Intelligence

## Objetivo y alcance
Reducir búsqueda manual y preparación de propuestas para proveedor de electrónica y electricidad mediante agente de contratación pública. Usuarios: analista comercial y responsable de aprobación. Decisiones: qué oportunidades evaluar, qué recursos y caja se requieren, qué estrategia/precio conviene y qué borradores aprobar. NLP central: clasificación semántica, extracción de requisitos y formulación con grounding. No sustituye asesoría jurídica, no firma ni presenta ofertas; no acredita experiencia/personal ausentes. Ver DECISIONS.md y contexto/LINEAMIENTOS_ACADEMICOS.md.

## Historias de usuario
| HU | Como usuario quiero | Criterios |
|---|---|---|
| HU01 | iniciar chat web y hacer seguimiento en lenguaje natural | AC01–03 |
| HU02 | recibir histórico y CSV sincronizados automáticamente | AC04–07 |
| HU03 | detectar oportunidades vigentes compatibles | AC08–09 |
| HU04 | comprender cómo se adjudicaron procesos comparables | AC10–11 |
| HU05 | estimar adjudicación con límites claros | AC12–13 |
| HU06 | analizar requisitos, recursos y caja | AC14–15 |
| HU07 | comparar escenarios y formular propuestas | AC16–18 |
| HU08 | recibir alertas y borradores automáticos | AC19–20 |
| HU09 | revisar, aprobar y guardar con seguridad | AC21–23 |
| HU10 | descargar reportes y evidencias | AC24–25 |
| HU11 | navegar fácilmente, conocer errores/estado | AC26–28 |
| HU12 | desplegar y demostrar de manera reproducible | AC29–32 |

## Criterios de aceptación verificables (todos pendientes)
| ID | Criterio de aceptación |
|---|---|
| AC01 | POST producción con sessionId y chatInput válidos responde 200 y output string; entrada inválida 400/422 en español. |
| AC02 | Dos turnos misma sesión resuelven referencia previa; una UUID distinta no hereda datos conversacionales; recargar interfaz conserva sesión activa cuando corresponde. |
| AC03 | Ejecución real muestra AI Agent + OpenRouter temp 0 + memoria y al menos tres capacidades (lectura CSV/DB, API externa, escritura confirmada). |
| AC04 | Arranque sin historial inicia descarga automática sin botón; paginación, reanudación y checkpoint comprobados. |
| AC05 | Archivo completo nuevo en carpeta detectado dentro de intervalo configurado; reingesta idéntica no duplica filas. |
| AC06 | CSV modificado activa nueva versión empresarial; inválido va a cuarentena y conserva versión válida anterior; checksum del original no cambia. |
| AC07 | Simular 429/timeout, archivo parcial, caída/reinicio; backoff, estado de error y recuperación sin pérdida de páginas. |
| AC08 | Búsqueda real con filtros y resultados con IDs, fecha, enlace y datos crudos; distinguir cerrado, vigente potencial y desconocido. |
| AC09 | Clasificación semántica identifica descripción relevante sin palabra literal y explica brechas; no descarta por falta de campo sin marcar desconocido. |
| AC10 | Estadísticos de conjunto conocido coinciden con cálculo independiente, incluyen n, periodo, criterios, mediana/percentiles. |
| AC11 | Comparables restringidos por modalidad/categoría/alcance, referencias verificables; sin cruzar indebidamente contrato y proceso. |
| AC12 | Modelo candidato entrenado con corte temporal, etiquetas de oferta válidas, grupos de proceso sin fuga, métricas y calibración en prueba no usada para selección. |
| AC13 | Si faltan datos/validación, probability=null y score no probabilístico o no evaluable; UI muestra motivo y no usa signo %. |
| AC14 | Extrae requisitos de PDF textual con página/fragmento; PDF ilegible informa limitación; adenda invalida versión previa. |
| AC15 | Inventario/caja consultados realmente; costos faltantes, experiencia y certificaciones desconocidas no aparecen como cumplidas; flujos reales/proyectados separados. |
| AC16 | Costos y margen de fixture reproducibles; escenario sin liquidez o que incumple tope/margen excluido; COP y supuestos trazables. |
| AC17 | Tres estrategias configurables devuelven ranking de escenarios factibles y explicación; cambios de chat recalculan. |
| AC18 | Propuesta incluye alcance, requisitos, cronograma, costos, estrategia, riesgos, evidencias y estado borrador; sin montos inventados. |
| AC19 | Nueva oportunidad relevante produce borrador automático o borrador parcial/alerta de brecha y alerta visible; repetición no duplica alerta. |
| AC20 | Cambio de pliego/cierre/CSV relevante marca borrador desactualizado e impide confirmación obsoleta. |
| AC21 | Sin checkbox no hay POST de confirmación ni modificación del registro comercial; mensaje «confirmo» en chat no tiene efecto definitivo. |
| AC22 | Confirmación válida asociada a sesión/versión/hash produce exactamente un registro y recibo consultable; replay idempotente. |
| AC23 | Token vencido, otra sesión, propuesta alterada, acción no válida se rechazan; log de intentos sin secretos. |
| AC24 | Descarga desde Streamlit de PDF y propuesta económica XLSX; Word y ZIP con manifiesto y separación interno/público. |
| AC25 | Panel muestra JSON crudo de herramientas, IDs, fecha, fuente, filtros, datos y versión del cálculo/modelo; nunca reconstruido por LLM. |
| AC26 | Inicio ofrece chat, alertas, radar y borradores; abrir propuesta y confirmar en <=2 acciones de navegación desde inicio para una propuesta destacada. |
| AC27 | Estados vacío/cargando/error en español; 404, timeout y falla API manejados sin inventar resultados. |
| AC28 | Interfaz HTTPS; Streamlit invoca DNS interno n8n; no SQL/LLM directo desde app; solo variables de entorno/credenciales. |
| AC29 | Compose reproducible, workflows importables y activos; app inicia, pruebas pasan, no secretos versionados. |
| AC30 | SPEC/PLAN/TASKS/AGENTS, >=2 skills, evidencia por tarea, repo con estructura exigida. |
| AC31 | Presentación <=10 diapositivas y fuente, demo <=10 minutos cubre 5 puntos obligatorios. |
| AC32 | Instrucciones externas maliciosas, SQL libre y rutas fuera de carpeta no ejecutables; evidencia de rechazo. |

AC12 es objetivo de predicción condicionado a disponibilidad de etiquetas; AC13 es fallback obligatorio y debe demostrarse aunque AC12 no pueda cerrarse. Los criterios avanzados se mantienen como pendientes si faltan datos reales, sin bloquear indebidamente el MVP académico.
