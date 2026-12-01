# T10 — Monitor automático empresarial, idempotencia y cuarentena

Fecha: 2026-12-01.

## Verificación en vivo y en contenedor

1. **Autenticación e idempotencia vía n8n (`empresa_orquestada.json` / `CcOyrVWRPk0LFPAJ`)**:
   - `POST http://n8n:5678/webhook/v1/sincronizar-empresa-orquestado` sin `X-Worker-Token` → HTTP `401`.
   - `POST http://n8n:5678/webhook/v1/sincronizar-empresa-orquestado` con `X-Worker-Token` → HTTP `200`, `changed: false`, `version: 7a164f36-d645-450c-abed-080b5233d8f0`, `sha256: bca78bc85c91...` (sin duplicar snapshots ni registros vigentes).
2. **Archivo parcial (en escritura) y CSV inválido en cuarentena (`processing` container, carpetas aisladas `/tmp/t10_*` luego eliminadas)**:
   - Archivo reciente (`mtime < 30s`) → HTTP `409` (`"El archivo aún puede estar en escritura"`).
   - CSV con columnas inválidas (`mtime > 60s`) → HTTP `422` (`"Las columnas no coinciden con el mapeo de ejemplo; revise el CSV real"`), copia inalterada y reporte JSON con SHA-256 (`16adca81fdd3...`) guardados en cuarentena (`2` archivos generados) manteniendo el archivo de origen sin modificar.
3. **Ejecuciones programadas registradas en n8n (`execution_entity`)**:
   - `SECOP sincronización empresarial orquestada` (cada 5 min): `377` ejecuciones exitosas de `378`.
   - `SECOP sincronización y alertas orquestada` (cada 6 h): `10` ejecuciones exitosas de `10`.
   - Archivo original `data/empresa/empresa.csv` y `BD_Contratista_SECOP_Masiva.xlsx` sin cambios de hash.

## Limitaciones

El CSV sincronizado actualmente en la instancia corresponde a la conversión del libro sintético de demostración (`synthetic=true`); cuando se incorpore un archivo empresarial real deberá pasar por el mismo monitor y esquema.
