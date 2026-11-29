# Diseño UX de Streamlit

Meta: accesibilidad inmediata a acciones importantes, no replicar todos los workflows como menús. Interfaz empresarial sencilla, legible, en español. Página principal orientada a decisiones y no a métricas decorativas. Máximo dos acciones de navegación para llegar a chat, alerta prioritaria, propuesta destacada y radar; confirmar exige checkbox explícito adicional por seguridad. Mantener contexto al abrir chat sobre una ficha. Diseño responsive razonable, sin depender sólo de color; fecha/estado y limitaciones visibles.

## Navegación
- Inicio: última actualización, alertas sin leer, oportunidades relevantes y borradores listos/requieren revisión; botón Chat y campo de pregunta visible; acciones “Ver propuesta”, “Analizar”, “Preguntar”. Mostrar información faltante y fuente desactualizada.
- Asistente IA: chat con historial por UUID, selector/nueva sesión, ejemplos, contexto de proceso y estrategia. Render output, tablas/gráficas permitidas, evidencia desplegable. No mostrar razonamiento interno. Reintento seguro sin duplicar escritura.
- Oportunidades: filtros de presupuesto, región, UNSPSC, modalidad, cierre y viabilidad; ranking, estado y ficha con links, comparables, brechas, botón analizar/propuesta/chat.
- Propuestas: bandeja de borradores y aprobados, alertas, vista previa, escenarios (costo, utilidad, margen, caja mínima, riesgo, competitividad/estimación), modificación por chat o formulario, matriz cumplimiento, confirmar y descargar. Si parcial, destacar datos faltantes; si stale, recalcular antes de aprobar. No mezclar docs internos y externos.
- Inteligencia histórica: filtros, n, periodo, calidad y freshness, montos/percentiles, proveedores/entidades, competencia, series mensuales, comparables, ficha de modelo, exportación y referencias. Estimación de adjudicación rotulada y fallback sin %.
- Empresa: inventario/costos, series de caja real vs tentativa, última versión, campos faltantes y estado CSV; sólo lectura.
- Seguimiento: alertas, cierres, cambios/adendas y registros confirmados.
- Evidencias/Configuración/Sistema: navegación secundaria; JSON raw de tools con filtros/IDs, estado de sincronización, checkpoint, errores, configuración no secreta. Credenciales sólo env o sidebar protegida, nunca en logs.

## Estados y comportamiento
Vacío: explicar qué falta (CSV, ingesta inicial, sin coincidencias). Cargando: spinner y progreso job; evitar doble submit. Error: mensaje español y botón reintentar; distinguir no encontrado de dependencia caída. Datos obsoletos: fecha y aviso; no confirmar. Nueva sesión: nuevo UUID e historial aislado, sin filtrar contenido anterior. Guardar historia UI en `st.session_state` indexada por sesión; backend memoria persistente. Streamlit valida formulario, muestra preview y no envía POST sin check; n8n verifica otra vez. Generación archivos en app; lectura PDF con límite configurable 10MB inicial y páginas; para automación, extractor app compartido invocado por n8n. API interna exclusivamente.

## Aceptación UX
Prueba observada con usuario de demo: desde inicio puede preguntar y abrir alerta/borrador destacado sin buscar menú técnico; localizar fuente y restricciones en ficha; seleccionar estrategia y descargar después de confirmación. Evidencia capturas y conteo de navegación. No saturar inicio con logs, modelos o JSON; estos van en paneles secundarios. Plotly o visualización nativa según complejidad; el LLM sólo solicita especificación de gráfico allowlist, datos calculados por herramienta.
