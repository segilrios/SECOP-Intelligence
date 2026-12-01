# T18 — Estado parcial

Los tests con oportunidades sintéticas comprueban que una afinidad superior al umbral produce una alerta y un borrador parcial, que sus identificadores son estables para la misma versión y cambian al modificarse el registro fuente. La vigencia y la habilitación se mantienen por verificar. El radar muestra estas coincidencias tras una consulta del usuario.

Se preparó una función interna que verifica la versión empresarial y el proceso antes de insertar borrador y alerta en una transacción PostgreSQL, e invalida borradores automáticos anteriores. Hay un workflow programado inactivo que conecta muestra acotada, importación y radar sobre el mismo lote mediante un token de proceso separado. El recorrido se probó con fixtures y persistencia simulada; la transacción, los permisos, el reintento y la concurrencia no se han probado en PostgreSQL real. No se ha implementado envío de notificaciones externas.

Se preparó una ruta de lectura de alertas con una cuenta PostgreSQL separada y una pestaña de consulta en Streamlit. La interfaz y el endpoint se probaron con conexión simulada. Los permisos y las alertas persistidas siguen pendientes de verificación en PostgreSQL.

## Verificación posterior en Docker local — 2026-11-29

El workflow `sincronizacion_orquestada.json` consulta la empresa y SECOP, guarda la muestra, importa el lote y genera alertas. Una invocación interna real devolvió 401 sin token y 200 con token. El resultado indicó 0 candidatos para la muestra real y el umbral configurado. PostgreSQL contenía una versión de empresa ficticia y 20 procesos importados. Una prueba con datos existentes y umbral de fixture dentro de una transacción revertida insertó una alerta y detectó un duplicado en la segunda ejecución. La lectura de alertas reales devolvió 200 y lista vacía. La creación de un candidato real sobre el umbral y la recuperación tras interrupción quedan pendientes de prueba.

## Corrección y verificación en vivo de alertas sobre umbral real — 2026-12-01

1. **Causa raíz corregida**:
   - `synchronize_radar` (`POST /v1/radar/sincronizar` en `processing/api.py`) llamaba a `rank_opportunities` sin `company_data`, ignorando los códigos UNSPSC del perfil y experiencia empresarial, y `sincronizacion_orquestada.json` traía 20 procesos sin filtrar publicados/vigentes ni UNSPSC.
   - Se devolvió `unspscCodes` desde `POST /v1/empresa/sincronizar`, se elevó `SourceSample.records` a `max_length=100`, se actualizó `Consultar SECOP` en `sincronizacion_orquestada.json` para filtrar `estado_del_procedimiento = 'Publicado' AND fecha_de_recepcion_de > now` por UNSPSC de la empresa (hasta 100 procesos), se pasó `company_data` en `synchronize_radar` y se mejoró la tarjeta **«Alertas para revisar»** en `app/app.py` (título, porcentaje de afinidad y botón «Preparar en Propuestas»).
   - Se documentaron con Sticky Notes explicativos todos los flujos y subflujos de los 9 workflows y se alineó `respondToWebhook` a `typeVersion: 1.2` en repositorio y base viva (`0` nodos con `?`, `0` parámetros vacíos).
2. **Resultados live verificados**:
   - Primera ejecución `POST /webhook/v1/sincronizar-orquestado` (con `X-Worker-Token`) → HTTP `200`, `candidates: 13`, `inserted: 13`, `duplicates: 0`, `skippedProcessIds: []`.
   - Segunda ejecución inmediata → HTTP `200`, `candidates: 13`, `inserted: 0`, `duplicates: 13` (deduplicación transaccional verificada).
   - `GET /webhook/v1/alertas` (`X-Internal-Token` / rol de solo lectura) → HTTP `200`, `13` alertas reales vigentes en `secop.alert` (ej. `CO1.REQ.11438852` `0.90`, `CO1.REQ.11432616` `0.8554`, `CO1.REQ.11414596` `0.8177`).
   - Chrome headless (`https://localhost:8443`): clic en «Consultar alertas» renderizó las alertas con `Afinidad`, `13 alertas registradas` y `0` errores DOM.
