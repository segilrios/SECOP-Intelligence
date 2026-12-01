# Contratos HTTP v1

Base interna `http://n8n:5678/webhook/v1`; JSON UTF-8. UI browser HTTPS; app server llama DNS interno. Validación de tipos y límites antes de agente. Autenticación interna con secreto de servicio; si se expone a varios usuarios, identidad autenticada vinculada a sesión, no confiar sólo en UUID. Timeout chat 120 s configurable; para operaciones largas devolver 202 + jobId y consultar estado, sin bloquear UI indefinidamente.

## Chat POST /chat
Request: `{"sessionId":"UUID estable", "chatInput":"texto 1..10000 chars", "requestId":"UUID opcional para trazabilidad"}`. Opcional `context` estructurado con processId, estrategia y documentId; no confiar en datos financieros enviados por navegador. Response 200 objeto canónico (aceptar `[{output:...}]` de clase únicamente durante transición, normalizar antes de UI):
```json
{"output":"Texto en español", "requestId":"uuid", "evidence":[], "opportunities":[], "proposal":null, "pendingAction":null, "visualizations":[], "jobId":null, "warnings":[]}
```
`evidence[]`: evidenceId, tool, source, retrievedAt, dataset/recordIds, filters, raw (resultado original), sourceUrl opcional, dataVersion, status. El colector determinista añade estos datos al envelope; LLM no los genera. `opportunities[]`: processId, title, entity, budgetCop (decimal string/null), deadlineAt, status, viability, affinityScore, sourceUrl, evidenceIds. `proposal`: proposalId, version, processId, status, strategy, companyVersion, documentVersion, analysis, requirements, scenarios, selectedScenario, prediction, evidenceIds, assumptions, missingFields. `visualizations[]`: type enum bar/line/table, title, x, y, rows estructuradas validadas; no HTML/JS ni código libre.

Las herramientas internas del agente incluyen lectura de empresa sintética, radar, consulta acotada de diez procesos recientes de SECOP y guía para preparar un registro. La guía devuelve, cuando el mensaje actual contiene un ID válido, `pendingAction` con `type=prepare_registration`, `processId`, `persisted=false`, `requiresAuthentication=true` y `requiresHumanConfirmation=true`. Es una intención de navegación, no una acción pendiente persistida ni un registro comercial. La preparación y confirmación efectivas se realizan por el workflow de aprobación separado; el agente no recibe contraseñas ni tokens de aprobación. Cada resultado se asocia a la sesión y solicitud para la evidencia.

Tras la preparación y revisión autenticadas, el formulario puede llamar `/chat-control` con `approval` estructurado: `sessionToken`, `actionId`, `proposalId`, `version`, `contentHash`, `confirmed: true` e `idempotencyKey`. Solo se envía al pulsar Confirmar con la casilla marcada. El agente recibe una instrucción fija sin credenciales; la herramienta `Registrar_confirmado` toma esos campos de la solicitud, no del modelo, y llama al backend transaccional existente. Sin ese objeto, una llamada de la herramienta es inválida; el texto libre no autoriza escrituras. El backend vincula sesión y acción, comprueba versión, hash, expiración e idempotencia. La respuesta `registrationReceipt` se adjunta solo desde evidencia ligada a sesión, solicitud y acción coincidentes; el modelo no la fabrica. El workflow del agente no guarda datos de ejecuciones para proteger el token. Si no llega recibo, consultar Registros antes de reintentar. La operación registra seguimiento interno, nunca envía ofertas a SECOP.

## Otros endpoints
| Método/path | Entrada | Salida |
|---|---|---|
| GET /oportunidades | sessionId, region, sector, limit<=100, cursor | items, nextCursor, freshness |
| GET /historicos | sessionId, processId, period, limit | comparables, evidence |
| GET /patrones | sessionId, cohortId o filtros | metrics, n, period, evidence |
| GET /empresa | sessionId, scope inventory/cash | snapshotVersion, items/events, evidence |
| POST /analizar | sessionId, processId, documentIds | evaluation o jobId |
| POST /optimizar | sessionId, processId, strategy, weights, suppliedAssumptions | scenarios, constraints, evidence |
| POST /propuesta | sessionId, processId, strategy | draft o jobId |
| POST /documentos | sessionId, processId, filename, pages[{page,text}], sha256 | documentId, extraction result o jobId |
| GET /propuestas | sessionId, cursor, status | items y versión |
| GET /alertas | sessionId, cursor | items, count, priority |
| POST /alertas/leer | sessionId, alertId | estado de UI no aprobación comercial |
| GET /jobs | sessionId, jobId | status, progress, result/error |
| GET /sistema | sessionId | latest sync, checkpoint, failures, modelStatus |
| POST /confirmar | contrato siguiente | receipt |
| POST /v1/documentos/matriz-cumplimiento | `candidates` o `pages` (`X-Internal-Token`) | `{rows, summary, warning}` cruce orientativo Pliego ↔ Empresa (`respaldo_parcial_declarado`, `requiere_soporte_externo`, `por_verificar`) |
| GET /v1/asistente/escenarios | `sessionId`, `requestId`, `budget`, `direct?`, `indirect?`, `minMargin?`, `strategy?` | escenarios decimales deterministas (`needsUserCosts=true` si falta `direct`, `probability=null`) y evidencia persistida |
| GET /chat-historial | sessionId (UUID en query) | `{sessionId, messages:[{role, content}]}` desde `public.secop_chat_history` (SQL parametrizado `$1`, requiere `X-Internal-Token`; 401/422 si falta token o UUID) |

Filtros allowlist, límites, parámetros SQL ligados. GET no escribe negocio. JobId ligado a propietario o scope autorizado. 400 entrada inválida, 401/403 autorización, 404 recurso, 409 versión/estado obsoleto, 422 datos insuficientes para acción requerida, 429 límite, 502 dependencia, 503 servicio, 504 timeout; mensaje en español, `error:{code,message,retryable,requestId}`. No exponer secretos, stack traces ni datos de otra sesión.

## Confirmación separada
Preparación: herramienta `preparar_registro` genera acción pendiente ligada a proposalId, version, sessionId, canonical SHA256, tipo y expiry (default 15 min), preview de payload y actionId aleatorio. Puede recuperarse desde propuesta en UI mediante endpoint de preparación o chat; no crea registro aprobado. UI renderiza exactamente la vista previa, checkbox sin marcar por defecto y botón; sin check no POST. Si cambia propuesta, limpiar checkbox y preparar nueva acción. El texto «confirmo» no es autorización.

```json
{"sessionId":"uuid", "actionId":"uuid", "proposalId":"uuid", "version":1, "contentHash":"sha256", "confirmed":true, "idempotencyKey":"uuid"}
```
Backend verifica identidad/sesión, tipo permitido, acción PENDING, expiración, hash del contenido almacenado (no del payload libre), versión actual de propuesta/empresa/pliego, estado vigente y `confirmed` boolean true. Recalcular/invalidar si cambios. Transacción bloquea acción, inserta registro aprobado con clave única, consume acción y registra recibo. Repetición exacta devuelve mismo recibo sin duplicado; replay con otra sesión/hash/versión falla. No confiar en LLM ni checkbox como única defensa. Response: `{"ok":true,"receiptId":"uuid","proposalId":"uuid","version":1,"persistedAt":"ISO-8601"}`. Aprobación interna nunca habilitación legal ni envío a SECOP.
