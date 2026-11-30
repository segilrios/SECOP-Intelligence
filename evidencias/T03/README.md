# T03 — Agente y contrato base (parcial)

El workflow `SECOP agente orquestado` está activo en n8n con memoria PostgreSQL, herramientas internas y el enlace existente a la credencial `OpenRouter account`. El modelo runtime es `google/gemini-3.7-flash`, con temperatura 0.

El 2026-11-30, `POST /webhook/v1/chat-control` respondió HTTP 200 con Gemini 3.7. La consulta creó en `secop.evidence` una evidencia de herramienta `empresa`, con fuente sintética y marca de tiempo 11:50 UTC. El resumen empresarial enviado al modelo está acotado; los datos siguen siendo ficticios y no respaldan una postulación real.

Esta evidencia es de una interacción y una herramienta. Siguen pendientes las pruebas multivuelta, sesión nueva, recuperación después de volver a cargar el dashboard y una revisión de calidad de respuestas. El agente no aprueba, registra ni presenta ofertas.
