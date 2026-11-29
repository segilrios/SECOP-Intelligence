# T09 — Estado parcial

El 2026-11-29 se guardó una muestra pública real acotada a dos procesos de `p6dx-8zbt` con archivo JSON, manifiesto y SHA-256 `000be7d36728b1d8f176282d7e482edc86be0f929222bd77f0f3cb8bc38d7635`. Los tests verifican el hash y el manifiesto sobre datos sintéticos. El nombre del lote real es `20261129T164402-6f09ab98-e4a8-4554-ae3a-efd7af8e4d69.json`.

Existe un workflow inactivo para solicitar muestras acotadas. Se implementaron paginación acotada, checkpoint por ventana, lock, reintentos y recuperación tras interrupción y se probaron únicamente con fixtures. La descarga histórica completa no se ha ejecutado ni autorizado y quedan pendientes la validación de orden contra la fuente, reconciliación de cambios y la ingesta de lotes en PostgreSQL. La ejecución programada no se ha probado en n8n y necesita permisos de escritura en la carpeta montada.

Se preparó la importación transaccional de manifiestos verificados, con upsert de procesos y contratos e invalidación de borradores al cambiar un proceso. Los tests usan fixtures para validar hash, fuente, cantidad, rutas y mapeos. La muestra real acotada se leyó localmente y sus dos registros se normalizaron. El endpoint de importación requiere el token de proceso separado y el workflow está inactivo. El importador no se ha ejecutado contra PostgreSQL; su idempotencia y aislamiento requieren comprobación real.
