# T19 — Dashboard del expediente por ID (integración parcial)

El tab Radar acepta un ID manual y una oportunidad de la última consulta. El botón de expediente llama `POST /webhook/v1/borrador-orquestado`; una acción aparte envía `includeProposalSections=true` para solicitar secciones narrativas. El dashboard muestra el estado del gate, motivos, secciones y fuentes, y conserva las secciones en descargas PDF/DOCX/XLSX/ZIP.

El workflow live `SECOP oportunidades, radar y borradores v4` (58 nodos, ID `P102bXLHPuOmvwkt`) agrupa radar, afinidad, expediente y la rama narrativa opcional. Las versiones v2 (`nEz5pEYDbkv6Uusy`) y v3 (`OfzB9HgUvAcmH1q6`) quedaron inactivas con sus historiales; no se borraron flujos ni ejecuciones. La configuración se exportó antes del cambio para rollback.

El POST real de `CO1.REQ.4431013` respondió HTTP 200. SECOP informa `Borrador`/`no_publicado` y la empresa es sintética; el gate devolvió cinco secciones vacías, tres brechas, `modelInvoked=false` y `submissionAllowed=false`. No se llamó a OpenRouter.

La ruta del dashboard por HTTPS respondió HTTP 200. No se hizo una inspección visual con navegador; la interacción UI se cubre con AppTest y pruebas de renderizado.
