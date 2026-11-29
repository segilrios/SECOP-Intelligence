# Presentación y demostración

## Presentación (máximo 10 diapositivas)
1. Problema y usuarios: proveedor eléctrico/electrónico, búsqueda y preparación manual.
2. Proceso actual y costo: medir tiempo y errores, no inventar ahorros.
3. Propuesta y límites: radar, histórico, optimización, borradores; no postulación.
4. Flujo completo: demo con proceso real y CSV disponible.
5. n8n: triggers, agente, OpenRouter temp 0, memoria, herramientas, nodos y guard.
6. SDD: SPEC -> PLAN -> TASKS -> evidencias, justificar PostgreSQL, cliente delgado y separación de cálculo.
7. Grounding y controles: fuentes, confirmación y errores.
8. Evaluación: mostrar criterios y pruebas reales, métricas de ML sólo si validadas.
9. Limitaciones: cobertura histórica, caja tentativa, datos faltantes, fallback, futuro.
10. Equipo y enlaces: completar nombres/reparto/repo/demo reales, no inventarlos.

Crear `Presentacion.pdf` y fuente editable (p.ej. Presentacion.tex o pptx) en raíz, no exceder 10.

## Demo de 10 min
0:00–1:00 inicio/alertas y estado ingesta; 1:00–2:30 chat sobre proceso y segundo turno; 2:30–3:00 nueva sesión aislada; 3:00–4:00 consulta real CSV/DB con raw; 4:00–5:30 patrones y escenarios; 5:30–6:30 borrador y estimación/fallback; 6:30–7:30 intento sin confirmación (sin POST y DB intacta); 7:30–8:30 confirmación y recibo/consulta persistida; 8:30–9:30 descarga en Streamlit; 9:30–10:00 límites. Preparar histórico previamente por schedules, no fingir ingesta live instantánea. Mostrar timestamp y datos reales. Tener backup de evidencias de ejecuciones reales, si API falla explicar y diferenciar cache de vivo. Ensayar y ajustar al tiempo.

## Rúbrica
30% problema/propuesta, 30% sistema funcionando, 20% SDD/ingeniería, 20% presentación/defensa. No sacrificar MVP por ML. Checklist final: repositorio limpio, .env.example, import de workflows, versiones, instrucciones, >=2 skills, evidencias por tarea, presentación PDF y fuente, demo, links y miembros reales.
