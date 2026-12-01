# Matriz de trazabilidad académica

| Requisito | Diseño / criterio | Tarea y evidencia esperada |
|---|---|---|
| 1–2 negocio/NLP distinto de clase | SPEC HU01–12; clasificación, extracción, formulación | T00,T12,T13,T17; casos de uso y outputs |
| 3.1 agente temp 0 | AC03 | T03 export JSON y ejecución |
| 3.1 memoria sesión | AC02 | T03,T05 conversación repetida y nueva |
| 3.1 HTTP estable | AC01 | T03 smoke HTTP producción |
| 3.1 >=3 capacidades | AC03,08,15,21–23 | T03,T04,T06 API, CSV, registro |
| 3.1 herramientas restrictivas | AC32, HERRAMIENTAS | T03,T21 schemas y rechazo |
| 3.1 workflow publicado | AC29 | T03,T21 producción activa |
| 3.2 mismo entorno/URL interna | AC28 | T01,T05 Compose y request DNS |
| 3.2 cliente delgado | AC24,28 | T05,T20 código de app sin razonamiento/persistencia |
| 3.2 historial/grounding raw | AC02,25 | T05 evidencia real |
| 3.2 formulario sin confirmación sin POST | AC21–23 | T06 network/log y conteo DB |
| 3.2 estados español/seguridad | AC27,28,32 | T05,T21 capturas y análisis secretos |
| 3.3 SDD/skills/evidencia | AC30 | T00–T22 documentos y evidencias |
| 4 estructura repo | AC29–31 | T22 JSON importable, app, archivos obligatorios |
| 5 presentación <=10 slides | AC31 | T22 PDF y fuente |
| 6 demo <=10 min | AC31 | T22 ensayo, memoria, consulta real, confirmación, diferenciador, descarga |
| 7 evaluación 30/30/20/20 | negocio/sistema/SDD/defensa | T08,T21,T22 matriz final y resultados |

## Estado de evidencia — corte 2026-12-01

| Requisito | Estado actual | Evidencia / límite |
|---|---|---|
| Estado y cierre oficial antes de preparar | Parcial | Consulta puntual SECOP y workflow local v4: `GET /afinidad-orquestada?onlyVigente=1` devolvió `100` procesos vigentes recientes (`CO1.REQ.11438852` con `Alta 90`), mientras un proceso Borrador (`CO1.REQ.4431013`) queda bloqueado automáticamente. Los enlaces externos de pliegos no vienen embebidos en la API y se cargan como PDF para versionado. |
| Datos financieros, operativos y experiencia | Cumplido (sintético) / Parcial real | Sincronización live (`200`), PostgreSQL (`1` snapshot válido, `969` ítems, `2545` registros) y evaluación consumen finanzas, capacidad y experiencia; los datos actuales proceden del libro sintético (`synthetic=true`). |
| Comparables SECOP | Parcial | Ventana 36 meses por UNSPSC y tipo aplicado a procesos/contratos: 670 procesos (667 No/3 Sí), 89 contratos, top 10 proveedor_adjudicado en español con montos COP y gráfico Altair mensual con ejes explícitos (`Mes de firma` vs. `Cantidad de contratos`). Caché <=24 h; sin filas crudas. |
| Probabilidad de ganar | Bloqueado con fallback | No hay oferta individual ni resultado ligado a esta empresa. Adjudicatarios y volúmenes históricos son descriptivos, no recomendación ni predicción. Se mantiene `probability=null`. |
| Pliegos y requisitos | Parcial | Extractor y cruce automático Pliego PDF ↔ Empresa (`/v1/documentos/matriz-cumplimiento`, `documentos_orquestado.json`) probados live con PDF sintético (`3` requisitos); invalidación automática de borrador al registrar adenda (`documentos_versionar.json`). Falta validar sobre pliegos oficiales reales del proceso a presentar. |
| Material interno y plantillas SECOP II | Cumplido (`T20` cerrado) | PDF/DOCX/XLSX/ZIP interno + suite completa de plantillas CCE por sobres en `processing/secop_templates.py` (`Formato 1` DOCX/PDF, `Formato 3 Experiencia`, `Formato 4 Financiero RUP`, `Formato 5 Parafiscales`, `Propuesta Técnica Sobre 1` sin precios, `Oferta Económica Sobre 2` XLSX con fórmulas y `Kit Completo SECOP II (ZIP por Sobres)` con `manifest.json` SHA-256). `submissionAllowed=false`; nunca envía ofertas a SECOP. |
| Gate narrativo | Parcial | Ruta ordinaria bloqueó caso Borrador/sintético (`modelInvoked=false`). La rama demo generó 5/5 secciones con fuentes verificadas (`CO1.REQ.11438852`). Falta oportunidad vigente con datos y pliegos reales para probar la ruta ordinaria. |
| Dashboard por ID y simulador | Cumplido (`T19` cerrado) | Consolidado en 4 pestañas, traspaso automático a `Propuestas`, subnavegación por 5 anclas, gráficos de barras de margen (`proposal_margin_breakdown`), costos escalados al presupuesto activo, comparables con ejes explícitos, tarjeta de alertas y kit de plantillas SECOP II; `192 passed` en pytest y Chrome live `0` errores JS/DOM. |
| Histórico | Alcance ajustado | No se ejecuta descarga histórica completa por instrucción del usuario; se comparan cohortes de forma temporal y agregada. |
| CA HTTPS del usuario | Parcial | CA copiada a `data/security/caddy-local-root.crt`; `curl --cacert` valida `https://localhost:8443` (HTTP/2 200, verificación 0). `certutil` no está disponible, por lo que falta importarla manualmente en Chrome/Firefox del usuario. |
| Restauración y seguridad integral | Cumplido (DB/workflows) / Parcial n8n | `192 passed, 2 warnings`; `validar_paquete.py` OK; `py_compile` OK; 9/9 workflows n8n alineados sin diferencias (`0` diffs) y reiniciados en vivo; restore aislado de `secop` (20 tablas) y dump n8n verificados. Falta validar descifrado completo en instancia n8n restaurada aislada e importar CA en navegador. |
| Git/entrega | Completado (público `main` + paquete privado) | Repositorio público en `https://github.com/segilrios/SECOP-Intelligence` (`main`); `.env`, XLSX, CSV reales/sintéticos, CA, contraseñas y backups fuera de Git y empaquetados en `data/backups/secop_entorno_privado.tar.gz` (`0600`). |

La cobertura del diseño no se presenta como cumplimiento ejecutado. Las tareas sin evidencia observada permanecen en `TASKS.md`.

## Auditoría de la rúbrica — pendientes a cerrar

| Criterio | Evidencia actual | Pendiente |
|---|---|---|
| Memoria, misma sesión, recarga y sesión nueva | T03 y T05 comprobados live (`T08-774` recuperado vía `GET /webhook/v1/chat-historial`, sesión ajena `DESCONOCIDO`, `?session=` preservado tras recarga) | Repetir dentro del ensayo único cronometrado de 10 minutos (`T22`). |
| Tres capacidades con escritura controlada | Confirmación autenticada verificada live en `T06` (`vUB761mlvy31FoFk` alineado + `Registrar_confirmado`): login `200`, preparar `200`, rechazo sin check (`422`), rechazo sesión ajena, recibo único + replay idempotente, lectura `/aprobacion-registros`, logout (`401` posterior) y limpieza | Incluir el recorrido en vivo durante la demostración (`T22`). |
| Demo integrada en diez minutos | T08 completado live por componentes integrados; guion disponible en `contexto/ENTREGA_DEMO.md` | Ensayar los cinco pasos corridos y cronometrar <=10 min (`T22`). |
| Estructura de entrega | Nueve definiciones bajo `n8n/workflows/` alineadas `0` diffs contra la base viva; `n8n/workflow.json` enlaza a `agente_orquestado.json` | Importar las nueve definiciones al reproducir en otro equipo sin duplicar el enlace. |
| Presentación | Diez páginas y fuente en `Presentacion.py` / `Presentacion.pdf` | Completar nombres de integrantes/enlaces y alinear cifras finales (`192` tests, plantillas SECOP II y gráficos de margen). |
