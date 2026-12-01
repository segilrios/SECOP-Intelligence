# T12 — Radar UNSPSC, vigencia oficial y programación

Fecha: 2026-12-01.

## Verificación en vivo

- `GET http://n8n:5678/webhook/v1/afinidad-orquestada?onlyVigente=1` → HTTP `200`, `100` procesos analizados desde SECOP (`p6dx-8zbt`) con priorización por UNSPSC, inventario/servicios, región y cuantía.
- Ejecuciones registradas en n8n (`execution_entity`):
  - `SECOP oportunidades, radar y borradores v4` (`P102bXLHPuOmvwkt`): `81` exitosas de `82` ejecuciones.
  - `SECOP sincronización y alertas orquestada` (`3isNx0rawsCRXgE9`, cadencia cada 6 h): `10` exitosas de `10` ejecuciones.

## Limitaciones

El emparejamiento contra el perfil usa el snapshot sintético cargado (`synthetic=true`) y las señales orientativas de afinidad no acreditan habilitación jurídica ni financiera.
