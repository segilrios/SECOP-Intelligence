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

## Estado de evidencia — corte 2026-11-30

| Requisito | Estado actual | Evidencia / límite |
|---|---|---|
| Estado y cierre oficial antes de preparar | Parcial | Consulta puntual SECOP y workflow local v4: `CO1.REQ.4431013` respondió `Borrador`, sin fechas de publicación/recepción; el paquete queda bloqueado. El registro consultado enlaza al login genérico y no incluye enlaces de pliegos. |
| Datos financieros, operativos y experiencia | Parcial | La evaluación consume las tres secciones. El snapshot inicial carecía de experiencia exacta; posteriormente se activó una ampliación sintética de vigilancia. Ninguna de esas filas acredita caja ni capacidad real. |
| Comparables SECOP | Parcial | Ventana 2023-11-30–2026-11-30 por UNSPSC y tipo aplicado a procesos/contratos: 670 procesos (667 No/3 Sí), 89 contratos, top 10 proveedor_adjudicado agregado sin documento y 31 meses activos con conteo/mediana/total. Caché <=24 h; sin filas crudas. |
| Probabilidad de ganar | Bloqueado con fallback | No hay oferta individual ni resultado ligado a esta empresa. Adjudicatarios y volúmenes históricos son descriptivos, no recomendación ni predicción. Se mantiene `probability=null`. |
| Pliegos y requisitos | Parcial | Extractor identifica candidatos con página y hash. Para la oportunidad consultada no existe documento versionado/cargado; no se afirma cobertura de requisitos. |
| Material interno | Parcial | PDF/DOCX/XLSX/ZIP se generaron desde la respuesta real del webhook; el manifiesto SHA-256 del ZIP coincide. Paquete demo en `data/outputs/interno/` con permisos `0600`. `submissionAllowed=false`; no es una postulación pública. |
| Gate narrativo | Parcial | La ruta ordinaria bloqueó el caso Borrador/sintético con `modelInvoked=false`. El modo demo separado generó cinco secciones con fuentes usando datos ficticios, con `submissionAllowed=false`. Falta una oportunidad vigente con datos reales y pliegos versionados para probar la ruta ordinaria. |
| Dashboard por ID | Parcial | HTTPS respondió 200; se inspeccionaron las nueve pestañas en estado vacío y el inicio en móvil emulado. La ruta manual devolvió expediente gateado; falta evaluar todos los estados poblados y accesibilidad asistiva. Ver T19. |
| Histórico | Alcance ajustado | No se ejecuta descarga histórica completa por instrucción del usuario; se comparan cohortes de forma temporal y agregada. |
| CA HTTPS del usuario | Parcial | CA copiada a `data/security/caddy-local-root.crt`; `curl --cacert` valida `https://localhost:8443` (HTTP 200, verificación 0). `certutil` no está disponible, por lo que falta importarla en NSS/Firefox del usuario. No se modifica el trust store global. |
| Restauración y seguridad integral | Parcial | La suite final registró 146 pruebas aprobadas y una advertencia de deprecación; `secop` restauró 20 tablas; n8n restauró aislado con 39 tablas, 21 workflows, 2 credenciales cifradas y 321 ejecuciones antes de limpiar inactivos. Falta validar descifrado de credenciales con N8N_ENCRYPTION_KEY e importar CA en Firefox/NSS. |
| Git/entrega | Completado (corte 2026-11-30) | Commit selectivo; `.env`, contraseña, XLSX empresarial, CA, cachés y datos generados fuera del índice. |

La cobertura del diseño no se presenta como cumplimiento ejecutado. Las tareas sin evidencia observada permanecen pendientes en `TASKS.md`.

## Auditoría de la rúbrica — pendientes a cerrar

| Criterio | Evidencia actual | Pendiente |
|---|---|---|
| Memoria, misma sesión, recarga y sesión nueva | T03 y T05 registran prueba live: A recordó `AZUL-319` y B respondió `DESCONOCIDO`; `GET /webhook/v1/chat-historial` recuperó `VERDE-508` tras recarga con `?session=<uuid>`, devolvió `[]` en sesión ajena, `422` en UUID inválido y `401` sin token; Chrome verificó conservación de `?session=` tras `Page.reload` | Repetir en un único ensayo integrado cronometrado con el recorrido completo. |
| Tres capacidades con escritura controlada | Cinco herramientas en `agente_orquestado.json`; en prueba live 2026-11-30 el chat respondió saludos sin alertas falsas, consultó empresa (`Soluciones TI y Mantenimiento del Eje S.A.S.`) y oportunidades SECOP reales; texto libre `"Confirmo..."` devolvió `Guia_registro` (`persisted=false`) sin persistir; `approval` no autenticado invocó `Registrar_confirmado` y fue rechazado (`http_409`) con conteo `0` en `approved_proposal`; tests offline verifican el flujo autenticado completo | Ensayar en vivo el recorrido completo con contraseña del aprobador local desde `Propuestas` hasta recibo verificable. No autorizar escritura definitiva desde texto del chat. |
| Demo integrada en diez minutos | T08 registra partes ejecutadas por separado; T22 ofrece guion | Ensayar los cinco pasos, medir duración, recoger evidencia sin secretos. |
| Estructura de entrega | Nueve definiciones bajo `n8n/workflows/`; `n8n/workflow.json` enlaza a la definición del agente | Importar las nueve definiciones, sin volver a importar el enlace como duplicado; en sistemas sin enlaces simbólicos usar el destino. |
| Presentación | Diez páginas y fuente regeneradas según rúbrica | Completar equipo/enlaces y revisar cifras y estado contra evidencia definitiva. |
