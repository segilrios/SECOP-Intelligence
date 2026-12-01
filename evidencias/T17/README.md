# T17 — Expediente interno de preparación (parcial)

El endpoint de herramienta `/v1/analisis/borrador` recibe del workflow n8n el registro SECOP actual y la versión empresarial; vuelve a calcular estado, evaluación determinista y comparables agregados. Genera un expediente interno con brechas, hashes y estado de presentación explícitamente falso.

Caso verificado desde el workflow local activo: `CO1.REQ.4431013` respondió HTTP 200 y aparece `Borrador`, sin fechas de publicación/cierre en la fuente. El registro no incluye URL de pliegos. La respuesta fue `status=blocked`, `vigency=no_publicado` y `submissionAllowed=false`. No se redactan requisitos, experiencia ni precio que no estén respaldados por fuentes.

El origen empresarial es sintético y no coincide con el UNSPSC de vigilancia. Se requiere pliego oficial, anexos, documentos legales y datos empresariales reales antes de elaborar una oferta revisable.

El paquete de demostración real se generó como `data/outputs/interno/expediente_interno_CO1_REQ_4431013_demo_20261130T110946Z.zip` (permisos `0600`). Contiene expediente interno PDF/DOCX/XLSX y evidencia JSON; no es una oferta para presentar.

Prueba focalizada del constructor y API: `.venv/bin/python -m pytest -q tests/test_api.py::test_preparation_packet_blocks_draft_process_and_uses_company_and_comparable_evidence tests/test_drafts.py`. La llamada integrada al webhook n8n y el render de artefactos se verificaron aparte; el material publicable sigue bloqueado hasta contar con proceso abierto, pliegos y datos empresariales reales.

## Demostración sintética integrada — 2026-11-30

Se activó un CSV derivado identificado como `vigilancia-demo-v1`; el original quedó en `data/empresa/empresa_original_antes_demo.csv`, fuera de Git. El workflow `P102bXLHPuOmvwkt` se actualizó conservando el ID y la referencia de la credencial. La llamada local al webhook para `CO1.REQ.4431013`, con `includeProposalSections=true` y `syntheticDemo=true`, respondió HTTP 200, `syntheticCompany=true`, `syntheticDemo=true`, `modelInvoked=true`, `narrativeStatus=needs_human_review`, `submissionAllowed=false` y cinco secciones no vacías con citas estructuradas. Es una demostración, no evidencia de habilitación ni de cumplimiento de pliegos. Se invocó OpenRouter y la salida debe ser revisada contra sus fuentes.

La primera llamada falló porque la salida del modelo contenía JSON incompleto. Se amplió el límite de salida, se pidió brevedad y se añadió salida controlada ante error; la segunda llamada terminó correctamente. La misma solicitud sin `syntheticDemo` respondió HTTP 200, `narrativeStatus=blocked`, `modelInvoked=false`, cinco plantillas vacías y `submissionAllowed=false`. No se verificó la conservación de ejecuciones anteriores al primer import porque no se registró su conteo previo; las nuevas ejecuciones permanecen visibles.

## Actualización de generador ejecutivo y formatos de exportación — 2026-11-30

Se detectó en vivo (`executionId` 527 y 535) que `Borrador · Validar secciones citadas` descartaba la respuesta de `google/gemini-3.7-flash` cuando incluía bloques markdown (```` ```json ````) o cuando el presupuesto de salida (`2400` tokens) quedaba corto frente al razonamiento del modelo, devolviendo `narrativeStatus=empty_model_output`. Se actualizó `n8n/workflows/radar_orquestado.json`:
- `Borrador · Gate narrativo` enriquece el contexto con `perfil`, `inventario` y `assessmentSummary`, e instruye redactar 5 secciones ejecutivas claras (60–100 palabras con viñetas y citas obligatorias en `sourceIds`).
- `Borrador · Validar secciones citadas` elimina cercos markdown, recupera objetos de sección completos ante cortes parciales y conserva únicamente `sourceIds` verificados dentro de `gate.sources`.
- `Borrador · Modelo OpenRouter narrativo` fija `maxTokens=8192` (`temperature=0`, `maxRetries=0`, una sola llamada).
- `processing/documents.py` formatea montos y rangos COP en español sin diccionarios Python crudos, con tablas y cajas de advertencia en PDF, DOCX y XLSX.

Verificación live sobre proceso vigente `CO1.REQ.11438852` (`includeProposalSections=true`, `syntheticDemo=true`, ejecución `541`):
- `POST http://n8n:5678/webhook/v1/borrador-orquestado` → HTTP `200`, `narrativeStatus=needs_human_review`, `modelInvoked=True`, `submissionAllowed=False`.
- Las 5 secciones (`executive_summary` 86 palabras / 2 fuentes, `technical_approach` 84 / 2, `operational_plan` 92 / 4, `relevant_experience` 81 / 5, `commercial_conditions` 86 / 5) quedaron en estado `borrador_para_revision_humana`.
- Renderizado sobre la respuesta live: PDF (`12.696` bytes), DOCX (`6.160` bytes), XLSX (`14.905` bytes), sin fugas de diccionarios crudos (`DICT_LEAK=False`).
- Estructura oficial SECOP II (Colombia Compra Eficiente): se añadieron `build_secop_presentation_letter` (**Formato 1 – Carta de Presentación de la Oferta** con las 7 declaraciones bajo gravedad de juramento y marcadores explícitos `[Completar por representante legal]` sin inventar datos jurídicos) y `build_secop_checklist_rows` (matriz Formato 1 + Bloques A1–A4 de habilitantes, Bloque B de oferta técnica con regla de reserva económica y Bloque C de cuestionario económico SECOP II), integrados en PDF, DOCX, UI y archivo `interno/formato1_carta_presentacion.txt` del ZIP.
