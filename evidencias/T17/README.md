# T17 — Expediente interno de preparación (parcial)

El endpoint de herramienta `/v1/analisis/borrador` recibe del workflow n8n el registro SECOP actual y la versión empresarial; vuelve a calcular estado, evaluación determinista y comparables agregados. Genera un expediente interno con brechas, hashes y estado de presentación explícitamente falso.

Caso verificado desde el workflow local activo: `CO1.REQ.4431013` respondió HTTP 200 y aparece `Borrador`, sin fechas de publicación/cierre en la fuente. El registro no incluye URL de pliegos. La respuesta fue `status=blocked`, `vigency=no_publicado` y `submissionAllowed=false`. No se redactan requisitos, experiencia ni precio que no estén respaldados por fuentes.

El origen empresarial es sintético y no coincide con el UNSPSC de vigilancia. Se requiere pliego oficial, anexos, documentos legales y datos empresariales reales antes de elaborar una oferta revisable.

El paquete de demostración real se generó como `data/outputs/interno/expediente_interno_CO1_REQ_4431013_demo_20261130T110946Z.zip` (permisos `0600`). Contiene expediente interno PDF/DOCX/XLSX y evidencia JSON; no es una oferta para presentar.

Prueba focalizada del constructor y API: `.venv/bin/python -m pytest -q tests/test_api.py::test_preparation_packet_blocks_draft_process_and_uses_company_and_comparable_evidence tests/test_drafts.py`. La llamada integrada al webhook n8n y el render de artefactos se verificaron aparte; el material publicable sigue bloqueado hasta contar con proceso abierto, pliegos y datos empresariales reales.
