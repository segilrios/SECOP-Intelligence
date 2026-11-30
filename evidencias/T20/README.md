# T20 — Expediente y secciones de postulación (parcial)

El paquete de preparación descarga PDF, DOCX, XLSX y ZIP interno. Cuando la respuesta n8n incluye `proposalSections`, los cuatro formatos conservan estado, contenido, motivo, fuentes y la obligación de revisión humana. El XLSX agrega la hoja `Propuesta narrativa`; el ZIP agrega `interno/secciones_propuesta.json`. La plantilla vacía también se renderiza con el motivo del bloqueo.

Las pruebas de `tests/test_drafts.py` comprueban PDF/DOCX/XLSX/ZIP con una respuesta sintética bloqueada: cinco funciones de formato mantienen las secciones vacías y la razón, el ZIP incluye el JSON de secciones, y `modelInvoked=false`/`submissionAllowed=false` permanecen explícitos.

El webhook real para `CO1.REQ.4431013` devolvió HTTP 200 con el gate bloqueado por `Borrador`, empresa sintética y ausencia de pliegos versionados. Entregó cinco secciones vacías y tres brechas; no se llamó a OpenRouter. La rama de redacción con pliegos reales no se ha ejecutado. El paquete generado en `data/outputs/interno/` es una salida local ignorada por Git, modo `0600`; no es una postulación pública.
