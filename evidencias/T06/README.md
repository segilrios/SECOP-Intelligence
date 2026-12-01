# T06 — Estado parcial

La función `secop.confirm_proposal` valida sesión, acción, caducidad, versión, hash recalculado e idempotencia, dentro de una transacción PostgreSQL. Su ejecución se restringe al rol `secop_approver` sin login y no existe endpoint de aprobación habilitado.

Con pglast 7.25 se analizaron sintácticamente las 24 sentencias del esquema, la migración de confirmación y el cuerpo PL/pgSQL. Este análisis no ejecuta la base de datos. Quedan pendientes identidad autenticada, integración con UI, semántica real de vigencia/adendas, y pruebas con PostgreSQL de concurrencia, permisos, fallos y replay.

## Prueba transaccional aislada — 2026-11-29

Se ejecutó `confirm_proposal` con `secop_approver` sobre registros sintéticos en una transacción PostgreSQL revertida. La primera confirmación y el replay devolvieron éxito, había exactamente un registro durante la prueba y una sesión distinta fue rechazada. La función aún no tiene un webhook de producción con identidad autenticada ni pruebas de concurrencia.

Se preparó `confirmacion_orquestada.json` inactivo con parámetros SQL ligados y un guardia que devuelve identidad no disponible. La ruta todavía no está conectada al dashboard y no puede confirmar mientras no se implemente la autenticación real.

## Aprobación local integrada — 2026-11-30

Se habilitó un aprobador local con contraseña PBKDF2, limitación de intentos y sesión de una hora. La contraseña se transmite solo al workflow de aprobación, que no almacena datos de ejecución. El dashboard exige una casilla explícita y registra un borrador parcial para seguimiento, sin afirmar habilitación ni presentación de oferta.

Se probó con un proceso sintético aislado el recorrido Streamlit → n8n → processing → PostgreSQL. Sin casilla no se ejecutó POST de confirmación. Con casilla se registró exactamente una confirmación y se obtuvo un recibo. Se rechazaron sesión ajena, sesión vencida, acción vencida, ausencia de confirmación, cambio de la fuente y nueva adenda. Cuatro confirmaciones concurrentes y un replay devolvieron un único recibo. Los registros de prueba se retiraron por sus identificadores únicos.

El cambio de CSV o de su mapeo entre preparación y confirmación también se probó: la operación se revirtió y la acción permaneció pendiente. Para un proceso no sincronizado o con una consulta anterior a 30 segundos, n8n consulta SECOP por ID e importa el registro antes de presentar la revisión. Las credenciales, tokens y respuestas de este workflow no se guardan en ejecuciones de n8n.

## Consulta posterior y cierre de sesión — 2026-11-30

La pestaña Registros consulta los recibos y borradores ya confirmados por el aprobador local. Una prueba aislada confirmó un borrador sintético, lo recuperó después de volver a autenticarse con otra sesión y verificó que el token anterior fue rechazado tras cerrar sesión. Las filas creadas exclusivamente para la prueba se retiraron por sus identificadores. El acceso corresponde a una cuenta local única y no ofrece separación entre varios aprobadores.

Se probó aparte una oportunidad real hasta borrador revisable sin confirmar. La autenticación es de un único aprobador local, no un sistema multiusuario. Falta validar la vigencia oficial y completar las brechas antes de una decisión comercial de fondo.

## Confirmación controlada desde el agente (`Registrar_confirmado`) — 2026-11-30

El formulario **Registrar para seguimiento** se centralizó en la pestaña `Propuestas` (`render_registration_panel`). Tras autenticar al aprobador local y preparar la revisión (`/aprobacion-preparar`), al marcar la casilla y pulsar `Confirmar registro` la UI envía `POST /webhook/v1/chat-control` con el objeto `approval` estructurado (`sessionToken`, `actionId`, `proposalId`, `version`, `contentHash`, `idempotencyKey`, `confirmed: true`). El nodo `Registrar_confirmado` no expone parámetros al modelo (`$fromAI` ausente) y llama `POST /v1/asistente/confirmar-registro`, que invoca la transacción PostgreSQL `secop.confirm_proposal` y registra evidencia sin tokens (`registro_confirmado`).

Pruebas verificadas:
- Offline (`tests/test_api.py`, `tests/test_ui.py`, `tests/test_workflows.py`): rechazo `409` si `confirmed=false`, rechazo `401` sin token interno, ausencia de tokens en evidencia, bloqueo de botón sin checkbox en UI, y verificación de ausencia de `$fromAI` y `saveDataSuccessExecution: "none"` en `agente_orquestado.json`.
- Live (`POST /webhook/v1/chat-control` el 2026-11-30): texto libre `"Confirmo el registro..."` no escribió en `secop.approved_proposal` (`0` filas); envío con `approval` con `sessionToken` no autenticado disparó `Registrar_confirmado` y fue rechazado (`http_409`), manteniendo `0` filas y `registrationReceipt=None`. Queda pendiente ensayar en vivo el paso final autenticado con la contraseña local del aprobador.

## Ensayo integrado en vivo con aprobador local — 2026-12-01

1. Durante la auditoría de los 9 workflows activos en la base de n8n se detectó que `vUB761mlvy31FoFk` (`SECOP revisión y aprobación local`) conservaba 16 nodos con parámetros vacíos respecto a `n8n/workflows/confirmacion_orquestada.json`; se sincronizó el JSON versionado hacia PostgreSQL (`UPDATE 1`) y se reinició `n8n`.
2. Flujo completo ejecutado en vivo contra `http://n8n:5678/webhook/v1/*` sobre el proceso sintético aislado `CO1.REQ.99990001` utilizando la contraseña configurada del aprobador local (sin imprimir secretos en consola):
   - Conteo inicial `secop.approved_proposal`: `0`.
   - `POST /webhook/v1/aprobacion-login` → HTTP `200`, `token_issued: true`.
   - `POST /webhook/v1/aprobacion-preparar` → HTTP `200` (`count_after_prepare: 0`).
   - `POST /webhook/v1/chat-control` con `confirmed=false` → HTTP `422`, `count_after_unconfirmed: 0`.
   - `POST /webhook/v1/chat-control` desde sesión distinta (`sid_b`) → rechazo transaccional, `count_after_foreign: 0`.
   - `POST /webhook/v1/chat-control` con `sessionId=sid_a` y `approval` completo (`confirmed=true`) invocando `Registrar_confirmado` → HTTP `200`, `receipt_verified: true`, `count_after_confirm: 1`.
   - Replay idempotente con el mismo `idempotencyKey` → mismo `receiptId` y `count_after_replay: 1`.
   - `POST /webhook/v1/aprobacion-registros` → listó el registro confirmado; `POST /webhook/v1/aprobacion-salir` revocó la sesión y la consulta posterior con el token revocado respondió HTTP `401`.
3. Al finalizar se eliminaron únicamente las filas temporales del ensayo `CO1.REQ.99990001` y `secop.approved_proposal` volvió a `0` filas. Limitación declarada: modelo de aprobador local único (no multiusuario).
