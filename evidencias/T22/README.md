# T22 — Presentación y defensa (parcial)

Fecha del corte: 2026-11-30. La presentación se regeneró desde `Presentacion.py` y tiene diez páginas. Cubre problema, proceso y costo pendiente de medir, propuesta, demo, n8n, SDD, grounding/controles, evaluación, limitaciones y equipo/enlaces pendientes.

Comandos ejecutados:

```text
.venv/bin/python Presentacion.py
Presentación generada: .../Presentacion.pdf
pdfinfo Presentacion.pdf
Pages: 10
Page size: 960 x 540 pts
pdftotext -layout Presentacion.pdf - | rg '<títulos de las diez secciones>'
```

El texto extraído contiene las diez secciones. La suite final ejecutada en el cierre registró **146 pruebas aprobadas y una advertencia de deprecación**. El agente y la interfaz pueden cambiar después de este corte; cotejar el PDF con el resultado final antes de entregar.

El [guion de ensayo](../../contexto/ENTREGA_DEMO.md) incluye los cinco puntos de la rúbrica y tiempos propuestos. T03 registra ahora una prueba live multivuelta: la sesión A recordó `NARANJA-742` y la B respondió `DESCONOCIDO`; el agente tiene cuatro herramientas y la guía de registro devolvió una intención no persistida. T06 documenta la confirmación sintética por separado. **No se afirma un ensayo integrado completo ni una duración medida**. Faltan nombres y reparto del equipo, enlaces verificados, grabación o ensayo cronometrado y verificación de recuperación tras recargar. La ejecución con empresa ficticia debe identificarse como tal.
