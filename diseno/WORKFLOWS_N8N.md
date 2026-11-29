# Especificación de workflows importables

Los nombres son identificadores lógicos; consolidar sólo si se preservan contratos y evidencias. `n8n/workflow.json` corresponde a WF07 principal. Exportar dependencias a `n8n/workflows/WFxx_*.json`. No inventar IDs de credenciales; documentar importación, remapeo de subworkflow IDs y Publish/Active. Nombres de nodos/versiones a verificar contra versión fijada de n8n. Usar webhook producción `/webhook/`, no `/webhook-test/`.

| WF | Trigger / nodos (orden) | Entrada -> salida / control |
|---|---|---|
| WF01 histórico | Schedule -> Postgres checkpoint -> IF bootstrap -> HTTP Request paginado -> Code validate -> Convert to File -> Write Files -> checkpoint | fecha inicial 3 años, lotes por dataset, cursor durable; diario, reanudar |
| WF02 vigentes | Schedule 6h -> HTTP Request -> raw file -> checkpoint | ventana actualizada, no confundir cierre con estado; errores visibles |
| WF03 carpetas | Schedule 5min -> Read Files from Disk -> hash -> IF nuevo -> Extract From File / extractor -> Switch schema -> validación -> Postgres upsert -> job | archivos completos, manifest, dedupe transaccional; cuarentena |
| WF04 empresa | Execute Workflow desde WF03 -> map CSV -> validate -> snapshot transaction -> invalidate drafts | hash versión, inventario/caja, sólo lectura del original |
| WF05 histórico analítico | Execute Workflow / schedule -> SQL comparables -> Python stats -> OpenRouter explicación -> upsert indicators; job ML separado | lote/version -> métricas y modelo candidato; evidencia |
| WF06 radar | Execute Workflow tras update -> SQL vigentes+empresa -> NLP structured classification -> score -> IF relevante -> WF08/09/10/11 -> upsert draft + alert | proceso/version, no auto aprobar; si brecha, borrador parcial y alerta |
| WF07 agente | Webhook POST -> Edit Fields validate -> AI Agent + OpenRouter Chat Model temp 0 + Postgres Chat Memory -> Call n8n Workflow Tool -> normalize envelope -> Respond to Webhook | sessionId, chatInput -> output,evidence,opportunities,proposal,pendingAction,jobId; tool allowlist; max iterations 10 |
| WF08 documentos | Execute Workflow -> obtener versión oficial / carpeta -> extractor app vía HTTP interno -> chunk pages -> LLM structured output -> validate citations | process_id, document_id -> requirements + page, version; archivos ilegibles explícitos |
| WF09 viabilidad | Execute Workflow -> consultar proceso/CSV/requisitos -> Code validate -> LLM classification sólo texto -> deterministic gate | ids/version -> estado y matriz + brechas |
| WF10 escenarios | Execute Workflow -> PostgreSQL read -> HTTP processing determinista -> validate output | restricciones y costos -> escenarios, score/probabilidad modelada, ranking |
| WF11 formulación | Execute Workflow -> WF09/10 -> OpenRouter structured -> validate vs source -> draft | propuesta versionada; salida parcial si faltan datos; persistencia borrador sólo en área de sistema |
| WF12 registro | Webhook POST confirmar -> validate structured -> IF authorized -> Postgres transacción -> Respond | sessionId/actionId/version/hash/confirmed + idempotency -> receipt; no tool directo de escritura |
| WF13 seguimiento | Schedule -> cambios/fechas -> invalidar pendientes -> alerts | cierre, adendas, resultados; no notificar duplicados |
| WF14 errores | Error Trigger + log -> bounded retry/job state -> dashboard | workflow/execution/error category sin secretos |

Subworkflows usan `Execute Workflow Trigger` con esquema de entrada y salida. Para llamadas de herramientas, `Call n8n Workflow Tool` (o equivalente en versión fijada). El AI Agent tiene adjuntos `ai_languageModel`, `ai_memory`, `ai_tool`; conectar respuestas tool reales a collector de evidencia por requestId. No reconstruir JSON crudo desde output textual. Activar return intermediate steps sólo si son adecuados y redactar secretos; mejor registrar envelope de herramienta en DB con requestId y devolverlo por collector determinista. No exponer razonamiento privado, sólo nombres de tools, parámetros seguros, resultados y fuentes.

UI endpoints de lectura pueden agruparse en un workflow Switch; jobs persistentes para operaciones largas. Separar ingesta programada con identidad de sistema de chat y confirmaciones. Nunca pasar credenciales al LLM. Validar entrada antes del agente; `Respond to Webhook` fija HTTP status. Workflow de pruebas debe usar path distinto para no colisionar. Configurar timezone America/Bogota, publicar workflow y comprobar que no hay duplicidad de paths. Documentar modelo OpenRouter concreto y test real de tool-calling; si falla cambiar modelo configurable sin inventar resultados.
