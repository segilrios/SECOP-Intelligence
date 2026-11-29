# Plan de pruebas

SPEC AC01–32 es la fuente normativa. Cada prueba debe registrar datos, precondición, comando, esperado, obtenido y evidencia. Fixtures offline se rotulan; integraciones reales requieren credenciales y acceso.

| Prueba | Escenario | Resultado esperado |
|---|---|---|
| HTTP | POST válido, inválido, URL producción, timeout | output, 400/422, error español |
| Memoria | dos turnos y nueva UUID | recuerda sólo sesión activa |
| Grounding | API e inventario reales | raw original, sourceId, fechas y cifras |
| Ingesta | arranque vacío, 2 páginas, 429, caída, restart | automático y checkpoint sin pérdida |
| Carpeta | nuevo, repetido, .part, CSV inválido | una versión, parcial ignorado, cuarentena |
| Joins | proceso 1:N y sin contrato | presupuesto no duplicado y estado no inventado |
| Stats | cohortes con ceros y faltantes, n bajo | n y percentiles reproducibles, límites |
| ML | fuga temporal, falta negativos, modelo inválido | rechazo, fallback sin %; si apto ficha real |
| Documentos | PDF textual/ilegible/adenda/inyección | páginas y fragmentos, aviso, invalida, no ejecuta |
| Viabilidad | cantidad insuficiente/experiencia ausente | no viable / por verificar |
| Finanzas | ejemplo OPTIMIZACION, saldo insuficiente | C=1155000, U=245000, M=17.5%, caja gate |
| Estrategias | tres objetivos, restricción y cambio | top 3 factibles, recalcula |
| Automatización | oportunidad relevante y reejecución | borrador o parcial + alerta una vez |
| Escritura | sin check, «confirmo» chat, con check, replay | sin registro, un registro y mismo recibo |
| Adversarial | sesión ajena, acción vencida, hash alterado, dos confirmaciones | rechazos y transacción sin duplicado |
| UI | inicio y navegación, vacío/cargando/error | máximo 2 pasos a principales, español |
| Archivos | PDF/DOCX/XLSX/ZIP abiertos | coherencia, separación interno/externo, hashes |
| Seguridad | rutas fuera de carpeta, SQL libre, secretos | rechazo, no filtración |
| Infra | Compose, HTTPS, backup/restore | red interna y persistencia verificadas |
| Demo | ensayo 10 min | 5 requisitos de demostración cubiertos |

Automatizar pruebas unitarias Python, integración con PostgreSQL y HTTP real, pruebas UI de confirmación (mock para comprobar ausencia de POST y caso real). No marcar AC por prueba de fixture solamente cuando exige API real. `scripts/smoke_http.py` es herramienta inicial para comprobar contrato vivo, no un juez exhaustivo.
