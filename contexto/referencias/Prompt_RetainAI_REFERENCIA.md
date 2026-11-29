# Prompt de RetainAI — referencia de estilo, NO alcance de SECOP Intelligence

Actúa como un arquitecto de software senior especializado en agentes LLM, n8n, Python, Streamlit, analítica empresarial y bases de datos.

Tu objetivo es diseñar e implementar **RetainAI**, una aplicación inteligente de análisis comercial que permita detectar clientes en riesgo de abandono, analizar tendencias de ventas y generar dashboards dinámicos mediante consultas en lenguaje natural.

**Contexto técnico:** utiliza como referencia el repositorio https://github.com/UN-GCPDS/ProcesamientoLenguajeNatural, especialmente las implementaciones de n8n de las carpetas Clase 10 y Clase 11. Adapta sus patrones de arquitectura, memoria, herramientas, grounding, webhooks e integración Streamlit, sin copiar su caso de uso.

**Requisitos de la aplicación:**

1. Implementar un agente principal en n8n utilizando AI Agent, OpenRouter Chat Model con temperatura cero, Simple Memory y herramientas especializadas.
2. Crear una base de datos comercial sintética en Google Sheets, con clientes, proveedores, productos, ventas, detalle de ventas, reclamaciones, seguimientos y parámetros de riesgo.
3. Incluir ciudad del cliente y ciudad del proveedor como dimensiones diferentes para analizar el comportamiento geográfico de las ventas.
4. Permitir consultas en lenguaje natural sobre clientes en riesgo, disminuciones de ventas, ciudades, segmentos, proveedores, productos, tendencias mensuales y horarios de compra.
5. Implementar un cálculo determinista del riesgo de abandono basado en inactividad, caída de ventas, frecuencia de compra y reclamaciones. Los indicadores deben estar normalizados y ser verificables.
6. Generar dashboards dinámicos en Streamlit según las solicitudes del usuario, utilizando datos estructurados calculados por herramientas de n8n.
7. Mostrar evidencia de grounding, fuentes, periodos, filtros y resultados numéricos originales.
8. Permitir registrar seguimientos comerciales únicamente después de confirmación explícita y validación en backend.
9. Incorporar memoria por sesión, manejo de errores en español y generación de reportes PDF.
10. Documentar arquitectura, contratos HTTP, reglas del agente, instrucciones de despliegue y pruebas automatizadas.

**Arquitectura requerida:** Streamlit como interfaz, n8n como orquestador del agente y Google Sheets como fuente de verdad. Separar el workflow principal del análisis determinista y del registro seguro de seguimientos.

**Principio fundamental:** el LLM interpreta preguntas, selecciona herramientas y explica resultados; nunca inventa datos, calcula puntuaciones arbitrariamente ni ejecuta código libre generado por él.

Trabaja siguiendo desarrollo dirigido por especificaciones: SPEC.md, PLAN.md, TASKS.md y AGENTS.md. Implementa tareas pequeñas con pruebas y evidencias reales.

**No entregues únicamente una propuesta conceptual.** Debes producir código funcional, workflows JSON importables, generador de datos sintéticos, interfaz Streamlit, documentación y pruebas ejecutables.

Avanza por etapas, verifica cada funcionalidad y documenta cualquier integración que requiera credenciales o intervención humana. No declares como completadas las funciones que no hayas probado.

Presenta todo el trabajo como el desarrollo de un producto empresarial llamado RetainAI, con enfoque en valor comercial, confiabilidad, seguridad y escalabilidad.
