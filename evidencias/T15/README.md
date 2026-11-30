# T15 — Cobertura de etiquetas y fallback (bloqueada para probabilidad de ganar)

Fecha: 2026-11-30.

La cohorte pública de procesos para `V1.92121504` entre 2023-11-30 y 2026-11-30 contiene 2.916 procesos únicos etiquetados `adjudicado`: 512 `Sí` y 2.404 `No`. La tabla de contratos tiene 957 contratos de esa categoría, 89 del tipo `Decreto 092 de 2017`.

Estos datos permiten estadísticas descriptivas de adjudicación del proceso y montos contratados. No contienen valores de oferta individual vinculados a los participantes ni desenlace de esta empresa. No se entrenó ni se publica un modelo para probabilidad de que la empresa gane. La API y los artefactos conservan `prediction.probability = null` y explican el motivo.

Pruebas: `.venv/bin/python -m pytest -q tests/test_comparables.py tests/test_company_fit.py`

Resultado observado: **pasó** con agregados de fixture. No hay split temporal ni métricas de modelo porque no hay una etiqueta de resultado a nivel de empresa/oferta.
