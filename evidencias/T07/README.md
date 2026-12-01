# T07 — Reporte básico en PDF con evidencia y trazabilidad

Fecha: 2026-12-01.

## Verificación ejecutada

- Origen de datos: respuesta en vivo de `POST http://n8n:5678/webhook/v1/borrador-orquestado` para `CO1.REQ.11438852` (`includeProposalSections=true`, `syntheticDemo=true`) → HTTP `200`, `5` secciones narrativas generadas con fuentes.
- Generación PDF en cliente local: `processing.documents.render_partial_draft_pdf(draft)` → cabecera `%PDF-1.` válida, tamaño `16.614` bytes, `6` páginas, SHA-256 `114eee85fc60...`.
- Inspección con `pypdf.PdfReader`: presencia verificada del identificador `CO1.REQ.11438852`, presupuesto/indicadores formateados, citas de evidencia y leyenda explícita de demostración / revisión humana (`submissionAllowed=false`).
- Cobertura automatizada adicional: `tests/test_documents.py` y `tests/test_drafts.py` verifican que PDF, DOCX y XLSX no filtren diccionarios crudos e incluyan la estructura SECOP II (`Formato 1`, Bloques A/B/C).

## Limitaciones

El PDF generado corresponde a un borrador interno de demostración con empresa sintética y no constituye una oferta habilitada ante SECOP II sin empresa real ni pliegos cargados.
