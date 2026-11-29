# Documentación y paquete de postulación

Streamlit recibe propuesta estructurada, valida esquema y genera archivos con plantillas (pypdf/PyMuPDF para lectura, fpdf2 o ReportLab para PDF, python-docx para Word, openpyxl para XLSX, zipfile para ZIP). Fijar versiones y probar archivos legibles. PDF escaneado: informar texto ausente; OCR sólo si se implementa y se verifica su calidad, nunca asumir exactitud. Extraer por página y sección, conservar hash, adendas y orden de vigencia. Limitar tamaño y tipos; nombres seguros y paths controlados. Extraer desde app (compartir extractor interno para ingesta automática).

## Contenido
| Artefacto | Interno/externo | Secciones |
|---|---|---|
| Resumen ejecutivo PDF | Interno | proceso, objetivo, viabilidad, brechas y estrategia |
| Informe histórico PDF | Interno | cohortes, indicadores, fuente y límites de predicción |
| Matriz cumplimiento XLSX/PDF | Interno | requisito, página, obligatorio/puntuable, evidencia, estado, faltante |
| Análisis financiero XLSX | Interno | cantidades, costos, caja, margen, supuestos, escenarios |
| Comparación estrategias PDF | Interno | criterios y ranking, riesgos, estimación |
| Propuesta técnica DOCX/PDF | Potencialmente externo | identificación, alcance, metodología, entregables, cronograma, recursos requeridos, restricciones |
| Propuesta económica XLSX/PDF | Potencialmente externo | ítem, unidad, cantidad, precio unitario, total, impuestos sólo si aplican/verificados; sin margen/costos internos |
| Checklist y cronograma | Interno | documentos faltantes, actividades y fechas |
| Evidencias JSON | Interno | originales, IDs, fechas, versiones, cálculo y modelo |

Borradores llevan marca “Preliminar — sujeto a revisión humana”. Datos ficticios o supuestos claramente identificados; no fabricar certificados, firmas o requisitos. La propuesta externa es candidata a revisión, no afirmar que respeta formato oficial sin plantilla validada. Si faltan costos o requisitos críticos, documento parcial, no completar con números inventados. El ZIP final separa `interno/` y `postulacion/`, manifest.json con processId, proposalId/version, company/document versions, generatedAt, hashes y clasificación. No incluir credenciales ni CSV completo en ZIP externo. Descargar internamente después de aprobación para entrega final; vista previa/borrador claramente identificado disponible antes de aprobar. No presentar ofertas.
