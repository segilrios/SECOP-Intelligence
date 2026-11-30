# T16 — Escenarios y optimización indicativa

Estado: implementación local y pruebas focalizadas aprobadas; la recomendación sigue siendo indicativa.

## Alcance

El motor `processing/scenarios.py` genera una malla discreta de entre 2 y 100 precios dentro del presupuesto. El límite inferior respeta el margen mínimo sobre costos directos, indirectos y contingencia. Cada fila calcula utilidad, margen y viabilidad financiera; la liquidez desconocida se trata como no comprobada. Los datos históricos SECOP no se convierten en probabilidad de ganar.

El ranking solo se activa si la persona indica que el precio es un criterio de evaluación y aporta una valoración de riesgo entre 0 y 1. Usa pesos configurados: rentabilidad (0,7 margen / 0,2 precio / 0,1 seguridad), competitividad (0,2 / 0,7 / 0,1) y equilibrado (0,4 / 0,4 / 0,2). Este resultado ordena los escenarios conforme a esos supuestos; no predice adjudicación ni reemplaza restricciones de los pliegos.

## Interfaz

La pestaña de escenarios permite ajustar costos, contingencia, presupuesto máximo, margen mínimo, caja conocida, estrategia, riesgo y cantidad de precios. Presenta el escenario mejor posicionado, su precio, utilidad, margen y liquidez; muestra las demás filas en una tabla. Cuando no hay riesgo o criterio de precio confirmado, explica por qué no hay ranking. Los supuestos y límites quedan en un panel desplegable.

## Evidencia

Prueba manual de referencia: costos directos COP 1.000.000, indirectos COP 100.000, contingencia 5 % producen costo COP 1.155.000. A precio COP 1.400.000, la utilidad es COP 245.000 y el margen 17,5 %. Con caja COP 800.000, el escenario se marca inviable por liquidez insuficiente.

Pruebas automatizadas: `.venv/bin/python -m pytest -q tests/test_scenarios.py tests/test_ui.py` — 11 aprobadas. Se verifican presupuesto y margen, ranking con criterios suficientes, no ranking con liquidez desconocida y rechazo de presupuesto insuficiente.

## Límites pendientes

El modelo genera una malla discreta, no una optimización global. Solo considera costos que ingresa la persona; no añade salarios, impuestos, pólizas, plazos ni costos de financiación de forma automática. Para seleccionar estrategia y supuestos deben revisarse los pliegos. La experiencia empresarial cargada es sintética y no demuestra elegibilidad.
