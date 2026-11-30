# T19 — Dashboard del expediente y escenarios

Estado: recorrido funcional probado; revisión visual en Chrome headless completada.

## Expediente

El tab Radar acepta un ID manual y una oportunidad de la consulta. El botón de expediente llama `POST /webhook/v1/borrador-orquestado`; una acción separada solicita secciones narrativas de demostración. El dashboard muestra el estado del gate, motivos, secciones y fuentes, y ofrece descargas PDF/DOCX/XLSX/ZIP.

La definición del workflow `SECOP oportunidades, radar y borradores v4` agrupa radar, afinidad, expediente y la rama narrativa. En el modo de demostración, la empresa sintética y su hash deben coincidir; el resultado se identifica como ficticio, requiere revisión humana y conserva `submissionAllowed=false`. La ruta ordinaria mantiene los requisitos oficiales de vigencia, pliegos versionados y empresa real.

Prueba integrada registrada: la rama demo respondió HTTP 200, invocó el modelo y devolvió cinco secciones con fuentes; la ruta ordinaria del mismo caso devolvió HTTP 200 bloqueado, `modelInvoked=false` y `submissionAllowed=false`. El dashboard HTTPS respondió HTTP 200.

## Escenarios

El tab de escenarios permite ajustar contingencia, presupuesto, margen mínimo, liquidez conocida, estrategia, riesgo y cantidad de precios. Resume la fila mejor posicionada cuando el ranking está habilitado y aclara que no estima una probabilidad de adjudicación. La evidencia de fórmula, límites y pruebas está en `evidencias/T16/README.md`.

## Límites

La inspección visual confirmó el encabezado, navegación por pestañas y formulario de escenarios en Chrome. La interfaz también se verifica con AppTest. La prueba de propuesta es una demostración sintética, no una oferta, y no demuestra elegibilidad. Para probar la ruta ordinaria con redacción hacen falta pliegos oficiales versionados y datos empresariales reales.
