# T20 — Estado parcial

Las pruebas generan y reabren un PDF sintético con texto y SHA-256 de fuente, además de un XLSX interno con un escenario calculado y su estado de factibilidad. El borrador parcial también genera DOCX editable y ZIP interno con PDF, DOCX, evidencia JSON y manifiesto con hashes.

Se generó un DOCX sintético, se abrió y convirtió a PDF mediante LibreOffice en modo headless, y se verificó el texto del identificador, título, presupuesto cero y etiqueta de datos ficticios. Los tests comprueban los hashes del ZIP. No existe aún una propuesta final ni un paquete público aprobado.
