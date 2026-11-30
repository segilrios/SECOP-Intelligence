# T03 — Agente y contrato base (parcial)

El workflow `SECOP agente orquestado` está activo en n8n con memoria PostgreSQL, herramientas internas y el enlace existente a la credencial `OpenRouter account`. El modelo runtime es `google/gemini-3.7-flash`, con temperatura 0.

El 2026-11-30, `POST /webhook/v1/chat-control` respondió HTTP 200 con Gemini 3.7. La consulta creó en `secop.evidence` una evidencia de herramienta `empresa`, con fuente sintética y marca de tiempo 11:50 UTC. El resumen empresarial enviado al modelo está acotado; los datos siguen siendo ficticios y no respaldan una postulación real.

Esa primera evidencia cubría una interacción y una herramienta. El agente no aprueba, registra ni presenta ofertas; las pruebas posteriores se describen abajo.

## Agente ampliado y memoria — 2026-11-30

El workflow activo `YUeHv19GeCV3xLN4` fue actualizado conservando sus credenciales. Se guardó antes un dump local de la base n8n en `data/backups/n8n/n8n-before-agent-update.dump` (0600, excluido de Git). El agente tiene cuatro herramientas: empresa sintética, radar, oportunidades recientes de SECOP y guía de registro. Cada una indica cuándo usarla, parámetros fijos y prohibiciones. La guía devuelve una intención no persistida cuando el mensaje contiene el ID; no autentica, registra ni confirma. El registro empresarial real sigue siendo el workflow separado con sesión de aprobación y confirmación humana.

Prueba live desde Streamlit al webhook de producción, con dos UUID nuevas: el primer turno solicitó recordar `NARANJA-742`; en el segundo turno de la misma sesión el agente respondió ese código. En la sesión diferente respondió `DESCONOCIDO`. Una solicitud de registro para `CO1.REQ.4431013` invocó `guia_registro` y devolvió evidencia y `pendingAction` con `persisted=false`, `requiresAuthentication=true` y `requiresHumanConfirmation=true`. Una consulta separada invocó `oportunidades` y devolvió evidencia de SECOP. Las cinco llamadas respondieron HTTP 200; no se confirmó ni creó un registro comercial. La evidencia de cada herramienta fue producida por processing y asociada a la sesión y solicitud.

El primer intento detectó que el proveedor rechaza acentos en nombres de herramientas y que la instancia tenía tres nodos de respuesta sin parámetros; se corrigieron a nombres ASCII y se restauraron las respuestas desde el JSON versionado antes de repetir. Estas pruebas verifican un caso de memoria y aislamiento, no garantizan determinismo ni cubren todas las conversaciones. La recuperación de sesión al recargar la página sigue por verificar en el cliente.
