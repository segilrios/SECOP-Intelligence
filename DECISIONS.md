# Registro de decisiones aprobadas

El usuario aprobó por defecto P01–P30 salvo los cambios explícitos de P18, P21 y E01–E05. Las siguientes decisiones son normativas. Los defaults cuantitativos de implementación son configurables, no resultados medidos.

| ID | Decisión |
|---|---|
| P01 | Docker Compose local, compatible con Codespaces; HTTPS para navegador |
| P02 | n8n orquestador |
| P03 | PostgreSQL |
| P04 | OpenRouter, modelo configurable y temperature=0 |
| P05 | Streamlit web |
| P06 | Agente central, herramientas/subworkflows especializados |
| P07 | Ingesta histórica automática desde primer arranque |
| P08 | API procesos, contratos, proponentes si disponibles + carpeta automática |
| P09 | Tres años inicialmente, configurable |
| P10 | Cobertura Colombia, filtros regionales |
| P11 | Carpeta cada 5 min; vigentes cada 6 h; histórico diario |
| P12 | Originales en carpeta, normalizados PostgreSQL |
| P13 | Única fuente empresarial inicial: CSV |
| P14 | Sincronización automática de cambios |
| P15 | CSV de solo lectura para agente |
| P16 | Sector electrónica/electricidad, inventario y descripción de usuario |
| P17 | Pedir datos faltantes, etiquetar supuestos y no verificarlos ficticiamente |
| P18 | Patrones de precios, proveedores, modalidades, competencia, adjudicación, recurrencia y estacionalidad; notebook como referencia de extracción y UNSPSC |
| P19 | Filtros estructurados, UNSPSC y similitud semántica |
| P20 | SQL/Python para cálculo, OpenRouter interpreta |
| P21 | Estimar adjudicación con ML validado; si no apto, score no probabilístico claramente rotulado |
| P22 | Búsqueda autónoma y conversacional |
| P23 | Pliegos por acceso autorizado o carpeta documental |
| P24 | Rentabilidad, competitividad, equilibrio |
| P25 | Objetivos y restricciones modificables por chat |
| P26 | Comparación matemática de escenarios |
| P27 | Postulación humana, no transaccional automática |
| P28 | Chat principal + dashboard intuitivo |
| P29 | Propuesta técnica/económica, análisis histórico, matriz de cumplimiento y financiero; PDF/Word/Excel/JSON/ZIP |
| P30 | Registro confirmado de propuesta u oportunidad en PostgreSQL |
| E01 | Proveedor de electrónica y electricidad |
| E02 | Movimientos históricos y proyecciones tentativas |
| E03 | Costos unitarios presentes |
| E04 | Venta de productos, servicios y ejecución de proyectos |
| E05 | Borradores preliminares autónomos y alerta visible en dashboard |

## Defaults de ingeniería (adoptados para construir, sujetos a validación técnica)
- PostgreSQL Chat Memory, ventana 10 intercambios, max 10 iteraciones agente, chat timeout 120s, UUID de sesión, endpoints v1.
- Top 10 oportunidades; histórico mínimo operativo 20 comparables para indicadores robustos, si hay menos mostrar advertencia; no representa criterio de suficiencia de ML. Candidatos por UNSPSC y texto; TF-IDF como base simple, pgvector/embeddings opcionales si aportan valor.
- Escenarios discretos 20; margen mínimo inicial 10% y contingencia 5% como políticas ficticias configurables y nunca hechos del CSV; estrategias 70/20/10, 20/70/10, 40/40/20 (utilidad, competitividad, reducción riesgo).
- Propuesta autónoma cuando afinidad >=70/100 y proceso potencialmente vigente; si falta información indispensable, borrador parcial o alerta de revisión, no recomendación definitiva. Umbral inicial de diseño, ajustar con pruebas.
- Alertas cierre próximo 72 h; deduplicación por proceso, tipo y versión; no correo por defecto. Intervalos ajustables; ingesta por lotes acotados con backoff y checkpoint.
- HTTPS mediante proxy o Codespaces; no publicar n8n ni DB. Históricos, borradores y alertas son espacio automático autorizado por configuración. Confirmación sólo para registro comercial final; sin chat bypass.
- Pendientes de validación: esquema real CSV, endpoints/campos y cobertura ofertas; modelo OpenRouter compatible con tools, límites API y volumen; métricas ML y datos suficientes; pliegos accesibles; nombre y miembros del equipo. No inventar respuestas.
