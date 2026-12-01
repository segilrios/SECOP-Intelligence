# T05 — UI mínima académica y recuperación tras recarga (parcial)

Fecha: 2026-11-30.

## Recuperación de sesión tras recarga (AC02)

El cliente Streamlit (`app/app.py`) conserva el `sessionId` activo en el parámetro de URL `?session=<uuid>` y, al iniciar una carga con un UUID válido en la URL, consulta `GET http://n8n:5678/webhook/v1/chat-historial?sessionId=<uuid>` en `SECOP agente orquestado` (`YUeHv19GeCV3xLN4`). n8n valida `X-Internal-Token` y el formato UUID, ejecuta una consulta parametrizada (`$1`) sobre `public.secop_chat_history`, omite mensajes internos del flujo de aprobación y devuelve únicamente los turnos `user`/`assistant` de esa sesión.

El botón **Nueva conversación** rota el UUID en `st.query_params["session"]`, revoca el token de aprobación si existía y deja el historial limpio. Valores inválidos en `?session=` se ignoran sin llamar a n8n y se reemplazan por un UUID nuevo.

## Evidencias ejecutadas

1. Pruebas automatizadas (`tests/test_ui.py` y `tests/test_workflows.py`):
   - `test_fresh_session_writes_query_param_without_fetching_history`
   - `test_reload_recovers_session_and_messages_from_n8n`
   - `test_new_conversation_rotates_query_param_and_isolates_reload`
   - `test_invalid_query_param_session_is_replaced_with_fresh_uuid`
   - `test_agent_history_endpoint_uses_parameterized_postgres_query_and_uuid_guard`
   - Suite completa: `.venv/bin/python -m pytest -q` → **162 aprobadas**, 1 advertencia de deprecación.
2. Verificación live contra n8n desplegado (`http://n8n:5678/webhook/v1`):
   - `POST /chat-control` (sesión A) con código `VERDE-508` → HTTP 200.
   - `GET /chat-historial?sessionId=<A>` → HTTP 200, `2` mensajes (`user`, `assistant`).
   - `GET /chat-historial?sessionId=<B>` (UUID distinta) → HTTP 200, `messages: []`.
   - `GET /chat-historial?sessionId=invalido` → HTTP 422 (`Sesión inválida`).
   - `GET /chat-historial?sessionId=<A>` sin `X-Internal-Token` → HTTP 401 (`Acceso no autorizado`).
3. Verificación en navegador Chrome headless contra `https://localhost:8443`:
   - Carga inicial asignó `?session=7fd40f00-84ff-4667-bac7-536a36655318` y tras `Page.reload` conservó exactamente la misma URL de sesión.

## Límite

La recuperación restaura el historial conversacional (`messages`) y mantiene la sesión en la URL; el estado transitorio del formulario de aprobación (`review_auth`) nunca se guarda en la URL por seguridad y exige volver a autenticarse si se recarga la página.
