# T04 — Estado parcial

Fecha: 2026-11-29. Se creó `data/empresa/empresa_dummy.csv` con el fixture sintético, protegido por `.gitignore`. Los tests comprueban lectura, hash sin modificación, datos inválidos, separación de movimientos proyectados y saldo real calculado de 900000 COP.

La API interna se inició localmente con un token de prueba. Respondió 200 con dos artículos y saldo real de 900000 COP, 200 con escenario proyectado de 1400000 COP y 401 sin token. El archivo real no se ha recibido. Cuando llegue se validarán sus columnas, unidades y convenciones contra el esquema soportado. La persistencia transaccional de versiones y el workflow de sincronización se han implementado pero no se han probado en PostgreSQL ni en n8n, por ausencia de un daemon Docker accesible y credenciales de ingesta configuradas. La cuarentena conserva una copia y reporte con hash de un archivo rechazado sin modificar el original y se probó con fixtures. La programación y los permisos de la carpeta de cuarentena siguen sin probarse en contenedores.

El mapeo opcional de columnas y tipos se probó con un fixture de delimitador alternativo. Se calcula un hash del mapeo y hay una migración para asociarlo con el hash del archivo; esta migración y la persistencia siguen pendientes de prueba con PostgreSQL.

## Verificación posterior en Docker local — 2026-11-29

El CSV ficticio se sincronizó contra PostgreSQL real. Dos solicitudes internas consecutivas devolvieron 200, con `changed=true` la primera y `changed=false` la segunda. El workflow `empresa_orquestada.json` quedó activo cada cinco minutos; su invocación interna manual devolvió 401 con token inválido y 200 con la misma versión. El CSV real y la cuarentena en contenedor necesitan pruebas adicionales.

## Libro sintético de contratista, 2026-11-30

El archivo `BD_Contratista_SECOP_Masiva.xlsx` fue convertido a un CSV único sin modificar el original. La lectura completa identificó 1 perfil, 1000 recursos, 540 registros financieros, 500 de ejecución y 500 de experiencia; las otras tres hojas están vacías. Los 969 recursos con estado Disponible se publican al radar, y los 1000 registros originales se conservan con sus atributos. No se dedujo una fecha de inventario ni un saldo inicial de caja. El libro no contiene fórmulas. El archivo fuente está etiquetado sintético y sus datos completos permanecen locales.

La llamada n8n `/v1/sincronizar-empresa-orquestado` respondió 200 y PostgreSQL contiene 2542 registros de sección, incluyendo metadatos, y 969 registros normalizados de inventario en la versión vigente. La lectura Streamlit → n8n → processing respondió 200 con los mismos conteos y `synthetic=true`. El resultado `changed=false` se comprobó en la segunda sincronización. Las pruebas locales y el validador se ejecutan desde la raíz del proyecto; ver resultado en la entrega. El agente experimental no está conectado a esta fuente y no se ha enviado información a OpenRouter.

## Acceso del agente — 2026-11-30

Tras esa prueba inicial, el agente se conectó a un resumen limitado del CSV sintético identificado por su hash. Una consulta real mediante n8n devolvió 969 recursos disponibles, con un máximo de cinco ejemplos en el resultado de la herramienta. La versión completa del CSV permanece fuera de la respuesta de la herramienta. Si cambia el archivo, debe actualizarse el hash autorizado antes de que el agente lo consulte.

## Cierre verificado — 2026-12-01

- `GET http://n8n:5678/webhook/v1/empresa` sin token → HTTP `401`.
- `GET http://n8n:5678/webhook/v1/empresa` con `X-Internal-Token` → HTTP `200`, `synthetic: true`, `sha256: bca78bc85c91...`, `969` ítems de inventario y `cashBalanceCop: null` (al ser libro sintético sin saldo inicial de caja deducido).
- PostgreSQL `secop`: `1` snapshot válido (`company_snapshot`), `969` filas vigentes en `secop.inventory_item` y `2545` registros vigentes en `secop.company_record`.
- Integridad de originales: SHA-256 sin cambios antes y después (`data/empresa/empresa.csv` `bca78bc85c91...`, `BD_Contratista_SECOP_Masiva.xlsx` `47061beaa85a...`).
- Resultado: **Cumplido** en modo sintético verificado live; cuando el equipo aporte un CSV empresarial real se repetirá la validación con columnas reales.
