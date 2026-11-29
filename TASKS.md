# TASKS — Orden de ejecución y evidencia

Todas pendientes. T00–T08 garantizan el MVP académico; T09–T20 completan el alcance aprobado; T21–T22 cierran entrega. No saltar dependencias salvo ADR. AC12 puede quedar bloqueado con evidencia y fallback AC13 obligatorio.

| Estado/ID | Tarea | Dependencias | Entregable | AC | Evidencia de cierre |
|---|---|---|---|---|---|
| [ ] T00 | Alcance y fuentes | — | SPEC/PLAN/DECISIONS, inventario de fuentes, commit curso y pendientes | AC30 | Revisión en README y validación paquete; lista de bloqueos |
| [ ] T01 | Infraestructura | T00 | Compose, .env, proxy, DB, migraciones, permisos y versiones fijadas | AC28,29 | docker compose config/ps; HTTPS e interno comprobados |
| [ ] T02 | Contrato SECOP real | T01 | Metadatos, muestras y diccionario exacto de campos, joins, ofertas disponibles | AC08,11,12 | curl/HTTP status y JSON real, cardinalidad y cobertura |
| [ ] T03 | Agente y contrato base | T01 | WF07 principal importable, OpenRouter temp 0, memoria, webhook y tool API | AC01–03 | POST real, 2 turnos y sesión nueva, ejecución tool |
| [ ] T04 | CSV empresarial | T01 | Parser/mapeo, snapshot y read tools, fixtures y real si disponible | AC06,15 | hash original, ingestión válida/inválida, respuesta real |
| [ ] T05 | UI mínima académica | T03,T04 | Streamlit chat, historial, grounding, estados, DNS interno | AC02,25,27,28 | capturas y respuestas real/timeout/sesión nueva |
| [ ] T06 | Escritura comercial segura | T03,T04,T05 | acción pendiente, formulario, WF12, roles y idempotencia | AC21–23,32 | conteo antes/después, sin POST, replay, sesión ajena |
| [ ] T07 | Reporte básico | T05,T06 | PDF generado en app con evidencia y registro | AC24,25 | PDF descargado y verificado; datos reales |
| [ ] T08 | MVP académico integrado | T02–T07 | flujo funcional mínimo y matriz de cumplimiento | AC01–03,08,21–25,27–30 | demo breve real, pruebas HTTP, import y build |
| [ ] T09 | Descarga automática histórica y vigente | T02,T01 | WF01/02, schedules, pagination, raw manifest, checkpoints | AC04,07 | arranque vacío, lotes, 429/caída y reanudación |
| [ ] T10 | Monitor automático | T04,T09 | WF03/04, hash, upsert, cuarentena, permisos, no manual | AC05–07,32 | archivo nuevo, duplicado, parcial, CSV inválido |
| [ ] T11 | Comparables y patrones | T09,T10 | WF05, SQL/Python, clasificación semántica y versionamiento | AC09–11 | fixture estadístico y cohorte real con IDs |
| [ ] T12 | Radar y vigencia | T11,T03 | WF06 filtros, ranking, estado y afinidad con CSV | AC08,09 | consulta bajo demanda y ejecución automática |
| [ ] T13 | Pliegos/adendas | T12,T05 | WF08 extractor app, requisitos con página, versionado | AC14,20,32 | PDF textual, ilegible, adenda, inyección |
| [ ] T14 | Viabilidad y caja | T04,T13 | WF09 matriz, stock, costos, histórico vs proyección y brechas | AC15,16 | fixture de recursos y caja; falta saldo/experiencia |
| [ ] T15 | Predicción y fallback | T11,T02 | dataset ofertas, modelo, validación temporal, ficha; fallback si bloqueado | AC12,13 | splits, métricas reales o justificación ausencia + fallback probado |
| [ ] T16 | Optimización | T14,T15 | WF10 motor decimal, escenarios y estrategias, constraints | AC16,17 | tests de cálculos, restricciones y ranking |
| [ ] T17 | Formulación | T16,T13 | WF11 prompt estructurado, validación y borrador versionado | AC18,20 | propuesta con trazabilidad; cifra inconsistente rechazada |
| [ ] T18 | Alertas y propuestas autónomas | T12,T17 | WF06/13/14, alertas dedupe, borradores parciales y stale | AC19,20 | ingesta->alerta visible; cambio/close invalida |
| [ ] T19 | Dashboard completo | T05,T18 | inicio intuitivo, secciones, chat contextual, gráficas y alertas | AC19,25–27 | recorrido <=2 interacciones, errores español |
| [ ] T20 | Documentos finales | T17,T19,T06 | PDF/DOCX/XLSX/ZIP, manifiesto, separación interno/externo | AC24,25 | abrir descargas, verificar contenido/hash y no fuga |
| [ ] T21 | QA integral | T09–T20 | tests, seguridad, restauración, rendimiento y limpieza de secretos | AC01–30,32 | pytest, smoke, restart, backup y matriz con resultados |
| [ ] T22 | Entrega y defensa | T21 | README reproducible, presentación y fuente, demo <=10 min | AC30,31 | repositorio, slides <=10, ensayo cronometrado y links |

## Definición de terminado
Por tarea: código/JSON revisado, pruebas ejecutadas, evidencia bajo evidencias/TXX, docs y contratos actualizados, no secretos, resultado real y limitaciones. No marcar cierre por existencia de archivos. Si integración falta, registrar BLOQUEADA y pruebas offline separadas.
