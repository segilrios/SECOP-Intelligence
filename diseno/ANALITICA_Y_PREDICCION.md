# Inteligencia histórica, similitud y predicción

## Comparables y patrones (P18)
Recuperar por categoría UNSPSC, modalidad, objeto/alcance, periodo, región y entidad; TF-IDF de descripciones normalizadas como baseline (fit sólo en pasado para ML), opcional embeddings versionados. Primero filtrar estructuralmente y luego ranking semántico. Guardar criterios, score, identificadores y cantidad de candidatos. Usar moneda COP y año; comparar valores nominales con advertencia o deflactar con IPC oficial documentado (no mezclar unidades). Valor total no es precio unitario: comparar cantidades/alcance cuando existan; si no, sólo referencia agregada. Evitar duplicación por join 1:N.

| Indicador | Definición | Límite |
|---|---|---|
| Volumen y monto | conteo de IDs distintos, suma contractual por cohorte | contratos no equivalen a procesos |
| Precio histórico | mediana, P25/P75, P10/P90, n válido, IQR | sólo montos positivos interpretables, no borrar ceros del raw |
| Relación adjudicación/presupuesto | suma adjudicada comparable / presupuesto por proceso cuando granularidad coincide | no comparar contrato parcial con presupuesto total ni tratar como descuento de precio unitario |
| Competencia | número de ofertas válidas distintas, distribución | si no hay cobertura, desconocido; invitados no son ofertas |
| Proveedores recurrentes | conteo y valor por proveedor identificado | no inferir favoritismo ni causalidad |
| Concentración | HHI de participaciones por valor o número, indicar denominador | sólo cohorte observada |
| Modalidad/entidad | frecuencias y distribución de montos | no confundir contratación directa con licitación competitiva |
| Estacionalidad | conteo mensual por publicación/firma, año | indicar meses faltantes |
| Recurrencia | similitud objeto por entidad y separación temporal | no implica compra futura segura |
| Duración | diferencia de fechas válidas o duración declarada | distinguir ejecución y proceso |
| Procesos desiertos | tasa entre procesos con estado comparable y resultado conocido | no asumir ausencia de contrato como desierto |
| Requisitos | frecuencia de requisitos explícitos extraídos con páginas | sólo documentos disponibles |

n<20: advertir baja muestra y no presentar estadísticas como representativas. IQR sólo flag de outlier; documentar si se excluye. SQL/Python calculan y OpenRouter interpreta sin alterar cifras. Persistir `cohort`, `filters`, `as_of`, `n`, `missing`, `metrics`, `record_ids`, `method_version` y fuente.

## Predicción P21 (no garantía)
Objetivo si los datos lo permiten: probabilidad condicional de adjudicación de una oferta presentada en un proceso competitivo comparable, no probabilidad de ganar por simple existencia de contrato. Unidad: oferta dentro de proceso; positivo ganador verificado, negativo oferta válida no seleccionada verificada; procesos cancelados, retiradas o etiquetas ambiguas excluidos o tratados aparte. Para múltiples ganadores, documentar etiquetas y unidad. Verificar disponibilidad de precios de oferta y atributos pre-adjudicación tanto positivos como negativos. Sin etiquetas verificables no entrenar clasificador de ganadores con proxies engañosos. No usar inventario/caja de empresa como features del modelo si no existen variables equivalentes para entrenamiento histórico; sirven a viabilidad y optimización por separado.

Características: modalidad, UNSPSC, entidad, región, presupuesto disponible antes de cierre, precio ofertado relativo a presupuesto (si verificable), texto de pliego/objeto disponible entonces, estadísticas históricas construidas sólo con eventos anteriores. Prohibidos ganador, valor adjudicado final, estado final, cantidad de competidores conocida después del momento de predicción, fechas de ejecución y cualquier fuga futura. Documentar cutoff y cobertura. Agrupar por process_id; ningún proceso cruza train/calibración/test; dividir temporalmente (p. ej. 60/20/20 ordenado) y hacer preprocessing sólo con train. Calibrar con validación, test final una vez; baseline tasa base y regresión logística, comparar Random Forest y Gradient Boosting; ROC-AUC, PR-AUC, Brier, reliability curve, precision/recall, métricas por modalidad y n de positivos/negativos. Acordar umbrales de aceptación antes de test (default inicial: mejora Brier frente a tasa base, AUC > 0.5, ambos grupos con soporte suficiente; documentar intervalos y no usar sólo umbral numérico como garantía). Si muestra insuficiente, modelo no calibrado, drift, fuera de dominio o features ausentes -> no publicar porcentaje.

Salida tipada: `kind=validated_probability|heuristic_score|not_evaluable`; `probability` en [0,1] sólo en primer caso; `score` 0–100 sólo en segundo; `model_version`, `trained_until`, `evaluation`, `cohort_n`, `limitations`, `evidence_ids`. UI: “Estimación del modelo, no garantía”, periodo y métricas; no mostrar % para score. Fallback determinista basado en criterios oficiales observables, ajuste técnico conocido y referencia histórica de precio; no llamar probabilidad. Si no hay datos para score, not_evaluable. No convertir puntuación arbitraria del LLM en indicador.

## Operación
Guardar dataset manifest, splits, código/versiones, artefacto de modelo y ficha con hash y métricas. Entrenamiento offline invocado por n8n, no en webhook de chat. Aceptar únicamente modelo de procedencia propia; no cargar pickle externo. Reentrenar si datos nuevos relevantes y comparar a baseline. Registrar casos fuera de dominio, vigilar drift y desactivar versión si cae calidad. No mostrar métricas inventadas. AC12 permanece pendiente si no hay etiquetas; AC13 siempre demostrable.
