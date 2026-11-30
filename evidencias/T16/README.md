# T16 — Estado parcial

Fecha: 2026-11-29. Para directos 1000000 COP, indirectos 100000 COP y contingencia 5 %, el costo calculado es 1155000 COP. Para precio de 1400000 COP se obtienen utilidad 245000 COP y margen 0,175. Con caja de 800000 COP se rechaza el escenario por liquidez insuficiente. La probabilidad es nula y se informa la falta de modelo validado.

La comparación discreta genera hasta 20 precios y aplica pesos configurados por estrategia. El ranking requiere que se informe el riesgo y se confirme que el precio es un criterio pertinente. El calendario separa eventos reales y proyectados por fecha. Faltan históricos comparables, otros costos, financiación, plazos, validación integral de liquidez y ejecución de workflows en n8n.

## Orquestación — 2026-11-29

El workflow `escenarios_orquestados.json` valida la solicitud, calcula una base de costos, solicita los escenarios deterministas y bifurca según sus restricciones. En una prueba desde el contenedor de Streamlit se verificaron 401 sin token, 422 por datos inválidos, 200 con 20 escenarios y 200 sin escenarios para un presupuesto insuficiente. Los cálculos mantienen supuestos configurables y no acreditan habilitación.
