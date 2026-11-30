# T14 — Evaluación de datos empresariales (parcial)

Fecha: 2026-11-30. Fuente: `data/empresa/empresa.csv`, generado del libro empresarial sintético conservado en la raíz.

El snapshot contiene una sección financiera mensual, registros de capacidad operativa y experiencias declaradas. El evaluador usa el período más reciente; no suma centros de costo, no convierte liquidez reportada en saldo de caja y no atribuye capacidad laboral a los requisitos de un pliego ausente.

`processing/company_fit.py` entrega dimensiones separadas de finanzas, capacidad y experiencia. Un match de UNSPSC es evidencia declarada, no certificación de elegibilidad. La respuesta se marca `demo_only` para datos sintéticos y la probabilidad es nula.

En el caso `CO1.REQ.4431013`, el código UNSPSC oficial es `92121504`. El libro de prueba no tiene experiencia con ese código exacto y su origen está marcado ficticio. No debe usarse como evidencia de postulación.

Pruebas: `.venv/bin/python -m pytest -q tests/test_company_fit.py tests/test_api.py::test_preparation_packet_blocks_draft_process_and_uses_company_and_comparable_evidence`

Resultado observado: **pasó** con fixtures sintéticos. Las cifras empresariales reales no se han validado.
