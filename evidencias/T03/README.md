# T03 — Agente y contrato base (parcial)

El workflow `SECOP agente orquestado` está activo en n8n con memoria PostgreSQL, herramientas internas y el enlace existente a la credencial `OpenRouter account`. El modelo runtime es `google/gemini-3.7-flash`, con temperatura 0.

El 2026-11-30, `POST /webhook/v1/chat-control` respondió HTTP 200 con Gemini 3.7. La consulta creó en `secop.evidence` una evidencia de herramienta `empresa`, con fuente sintética y marca de tiempo 11:50 UTC. El resumen empresarial enviado al modelo está acotado; los datos siguen siendo ficticios y no respaldan una postulación real.

Esa primera evidencia cubría una interacción y una herramienta. El agente no aprueba, registra ni presenta ofertas; las pruebas posteriores se describen abajo.

## Agente ampliado y memoria — 2026-11-30

El workflow activo `YUeHv19GeCV3xLN4` fue actualizado conservando sus credenciales. Se guardó antes un dump local de la base n8n en `data/backups/n8n/n8n-before-agent-update.dump` (0600, excluido de Git). El agente tiene cuatro herramientas: empresa sintética, radar, oportunidades recientes de SECOP y guía de registro. Cada una indica cuándo usarla, parámetros fijos y prohibiciones. La guía devuelve una intención no persistida cuando el mensaje contiene el ID; no autentica, registra ni confirma. El registro empresarial real sigue siendo el workflow separado con sesión de aprobación y confirmación humana.

Prueba live desde Streamlit al webhook de producción, con dos UUID nuevas: el primer turno solicitó recordar `NARANJA-742`; en el segundo turno de la misma sesión el agente respondió ese código. En la sesión diferente respondió `DESCONOCIDO`. Una solicitud de registro para `CO1.REQ.4431013` invocó `guia_registro` y devolvió evidencia y `pendingAction` con `persisted=false`, `requiresAuthentication=true` y `requiresHumanConfirmation=true`. Una consulta separada invocó `oportunidades` y devolvió evidencia de SECOP. Las cinco llamadas respondieron HTTP 200; no se confirmó ni creó un registro comercial. La evidencia de cada herramienta fue producida por processing y asociada a la sesión y solicitud.

El primer intento detectó que el proveedor rechaza acentos en nombres de herramientas y que la instancia tenía tres nodos de respuesta sin parámetros; se corrigieron a nombres ASCII y se restauraron las respuestas desde el JSON versionado antes de repetir. Estas pruebas verifican un caso de memoria y aislamiento, no garantizan determinismo ni cubren todas las conversaciones. La recuperación de sesión al recargar la página sigue por verificar en el cliente.

## Actualización de conversación natural, herramientas filtradas y escritura controlada — 2026-11-30

Se actualizó `SECOP agente orquestado` (`YUeHv19GeCV3xLN4`) en n8n preservando las credenciales locales (`OpenRouter account` y `Postgres account`), con cinco herramientas: `Inventario ficticio` (perfil/resúmenes y búsqueda `q`), `Radar SECOP` (`q`, `department`, `onlyVigente`), `Oportunidades_SECOP` (`processId`, `q`, `department`, `onlyVigente`), `Guia_registro` y `Registrar_confirmado` (sin `$fromAI`, ligado únicamente al objeto `approval` autenticado del formulario). Se ajustó el `systemMessage` para responder de forma natural en español y se retiró la advertencia amarilla cuando un turno puramente conversacional no invoca herramientas.

Pruebas live ejecutadas contra `http://n8n:5678/webhook/v1/chat-control` (sin imprimir secretos):
1. Saludo inicial (`"Hola, ¿en qué me puedes ayudar?"`) → HTTP 200, respuesta natural en español, `warnings=[]`, `evidence=[]`.
2. Consulta de empresa (`"¿Qué servicios ofrece nuestra empresa y tenemos UPS o switches en inventario?"`) → HTTP 200, herramienta `empresa` invocada, respuesta citando el perfil sintético (`Soluciones TI y Mantenimiento del Eje S.A.S.`) e inventario.
3. Consulta de oportunidades (`"Búscame oportunidades vigentes para nuestra empresa"`) → HTTP 200, herramienta `oportunidades` invocada con resultados publicados reales y explicación legible sin JSON crudo.
4. Memoria y aislamiento → sesión A recordó `AZUL-319` (HTTP 200); sesión B distinta respondió `DESCONOCIDO` (HTTP 200).
5. Texto libre de confirmación (`"Confirmo el registro de CO1.REQ.11438852"`) → invocó `guia_registro`, devolvió `pendingAction` con `persisted=False`, `requiresAuthentication=True`, `requiresHumanConfirmation=True` y `registrationReceipt=None`; `secop.approved_proposal` mantuvo `0` filas.
6. Llamada con objeto `approval` (`confirmed=True`) y `sessionToken` no autenticado → HTTP 200 con invocación controlada de `Registrar_confirmado`, rechazo transaccional del backend (`http_409`), `registrationReceipt=None` y `0` filas en `secop.approved_proposal`.
7. **Cierre 2026-12-01**: tras alinear los nodos de respuesta de `SECOP revisión y aprobación local` (`vUB761mlvy31FoFk`) en n8n, se completó el recorrido live autenticado con la contraseña local (`CO1.REQ.99990001` aislado): login (`200`) → preparar (`200`) → confirmación autenticada vía `Registrar_confirmado` (`200`, recibo verificado, `1` fila) → replay idempotente → lectura y logout (`401` tras cierre), retirando luego las filas de prueba (`0` filas finales). Asimismo se revalidó memoria live (`T08-774`) recuperada vía `/chat-historial` y aislada en sesión distinta (`DESCONOCIDO`).
