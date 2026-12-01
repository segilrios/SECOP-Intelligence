# T20 — Expediente interno y plantillas SECOP II por sobres (cerrada)

- Fecha de cierre: `2026-12-01`
- Versión: `processing/secop_templates.py`, `processing/documents.py`, `app/app.py`
- Comandos ejecutados:
  - `python3 -m py_compile app/app.py processing/documents.py processing/secop_templates.py tests/test_secop_templates.py tests/test_ui.py` -> OK (`0`)
  - `.venv/bin/python -m pytest -q tests/test_secop_templates.py tests/test_drafts.py tests/test_documents.py tests/test_ui.py` -> `49 passed, 1 warning`
  - `.venv/bin/python -m pytest -q` -> `192 passed, 2 warnings`

## Entregables y separación de sobres SECOP II

1. **Expediente interno base (`processing/documents.py`)**:
   - PDF, DOCX, XLSX y ZIP interno con manifiesto SHA-256, comparables históricos, secciones narrativas y Carta Formato 1 con las 10 declaraciones juramentadas CCE (`build_secop_presentation_letter`).
   - Numeración de páginas en PDF, márgenes Letter y sombreado alterno en tablas DOCX/PDF.

2. **Suite de plantillas profesionales listas para diligenciar y cargar (`processing/secop_templates.py`)**:
   - **Sobre 1 · Jurídico y Habilitante**:
     - `Formato_1_Carta_Presentacion_CCE.docx` y `.pdf` (regla de inalterabilidad CCE, 10 declaraciones incluyendo Ley 80/1993, Matriz de Riesgos, Art. 442 C.P., Art. 50 Ley 789/2002, origen lícito de fondos, vigencia 90 días y sujeción a ley colombiana).
     - `Formato_3_Experiencia_Proponente_CCE.docx` (pre-diligenciado desde `matchingExamples` y UNSPSC con filas editables RUP/SMMLV).
     - `Formato_4_Capacidad_Financiera_RUP_CCE.docx` (indicadores Decreto 1082/2015 con marcadores `[Diligenciar según RUP vigente]` y firma dual Representante Legal + Contador/Revisor Fiscal).
     - `Formato_5_Certificacion_Parafiscales_Ley789_CCE.docx` (certificación 6 meses Salud, Pensión, ARL, CCF, ICBF/SENA).
   - **Sobre 1 · Técnico (sin precios)**:
     - `Propuesta_Tecnica_Sobre1_Sin_Precios.docx` y `.pdf`: excluye explícitamente `commercial_conditions` para proteger la reserva del Sobre 2.
   - **Sobre 2 · Económico separado**:
     - `Formato_Oferta_Economica_Sobre2.xlsx`: 3 pestañas (`Oferta Economica` con fórmulas `=E*F`, `=ROUND(...*(1+H),0)`, `=SUM(...)`, comparación vs. presupuesto `=IF(...)`; `Referencia Costos`; `Guia Carga SECOP II`).
   - **Kit completo ZIP por sobres (`render_secop_upload_kit_zip`)**:
     - Organizado bajo `interno/` con `00_GUIA_CARGA_SECOP_II.txt` y `manifest.json` (`submissionAllowed: false`, `envelopeSeparation: true`, hashes SHA-256).

## Limitaciones y salvaguardas
- Nunca presenta ni firma ofertas automáticamente en SECOP (`submissionAllowed=false`).
- Cuando el origen es sintético (`syntheticDemo=true`), todos los encabezados/callouts advierten explícitamente `DEMOSTRACIÓN CON DATOS EMPRESARIALES FICTICIOS` y los campos legales/contables quedan entre corchetes `[...]` para diligenciamiento y firma humana.
