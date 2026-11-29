# PLAN — Arquitectura y construcción

## Arquitectura
Browser HTTPS -> Streamlit -> HTTP interno n8n:5678 -> agente OpenRouter, PostgreSQL memory y herramientas. n8n orquesta descargas SECOP, lector de carpetas, SQL y jobs analíticos Python; PostgreSQL guarda registros, estado y metadatos. Carpeta bind mount persiste raw/incoming/empresa/processed/rejected/outputs. Streamlit extrae/valida documentos y renderiza descargas; para ingesta automática de PDF, el mismo módulo extractor de aplicación puede exponerse en servicio interno acotado llamado por n8n. Ningún razonamiento o escritura comercial directa desde Streamlit. Proxy Caddy/Nginx o Codespaces; TLS local debe configurarse con CA confiable o entorno válido, no afirmar HTTPS si no se probó.

## Servicios
| Servicio | Rol | Acceso |
|---|---|---|
| streamlit | chat, formularios, archivos, dashboard | proxy HTTPS / puerto dev 8501 |
| n8n | webhooks, AI Agent, scheduled workflows, persistencia | sólo red interna :5678; editor local protegido |
| postgres | esquemas app, memoria y n8n separados | interno :5432 |
| processing | funciones Python deterministas y extractor compartido, API interna estrecha | interno, sin exposición externa |
| proxy | HTTPS | navegador |

Python auxiliar puede implementarse con un servicio HTTP mínimo (FastAPI si resulta necesario) sin trasladar la orquestación fuera de n8n. Justificar alternativas y fijar versiones tras comprobar compatibilidad. No se requiere pgvector para MVP: TF-IDF y filtros SQL bastan para primera búsqueda semántica. No se usa Google Sheets como base principal por volumen histórico y CSV único aprobado.

## Flujos
Ver `diseno/ARQUITECTURA.md` y `diseno/WORKFLOWS_N8N.md`. Descarga API y monitor de carpeta independientes, con atomicidad de escritura, checkpoint, hash y upsert. Analítica sobre lotes confirmados; clasificación, evaluación y alerta automática. Agente chat con herramientas read-only y preparación de acciones pendientes; webhook confirmado separado. Consultas largas en jobs con id/estado; no esperar entrenamiento en chat. El estado de sesión no reemplaza la DB ni datos frescos.

## Contratos y fuentes
`diseno/CONTRATOS_HTTP.md`, `diseno/HERRAMIENTAS.md`, `diseno/DATOS_INGESTA.md`, `database/schema_draft.sql`, `schemas/`. Toda evidencia identifica fuente, versión/fecha, filtros, ID y raw; no inventar nombres de campos de SODA. Validar metadatos de dataset y documentar relación portafolio/proceso de compra. CSV fuente única; mapeo real pendiente. Costos de escenarios en decimal COP; predicción probabilística sólo si calibración y soporte de datos.

## Seguridad y riesgos
| Riesgo | Mitigación |
|---|---|
| API retrasada o 429 | backoff, cuotas, cache, freshness, no asumir tiempo real |
| Archivos incompletos/duplicados | .part, rename atómico, hash, registro transaccional, cuarentena |
| Sesión cruzada o confirmación repetida | UUID ligado a sesión autenticada si se expone, hash/version, caducidad, idempotencia y transacción |
| LLM alucina o pliego inyecta órdenes | salida estructurada, tools allowlist, grounding real, documentos como datos |
| Datos insuficientes para ML | fallback no probabilístico, métricas y ficha del modelo, no falsear resultados |
| Caja insuficiente o costos faltantes | calendario de caja, restricciones duras, escenarios parciales y supuestos explícitos |
| Adenda cambia alcance | invalidar evaluación y confirmación, alertar y recalcular |
| Carga excesiva | lotes, filtros sectoriales, límites, checkpoints y jobs, evitar duplicar almacenamiento |
| Complejidad académica | MVP primero, luego histórico y automatización, finalmente ML y documentos ampliados |
| Exposición de datos | red interna, rutas restringidas, secretos en env/Credentials, mínimo dato al LLM, backups |

## Entregables y validación
T00–T22 en TASKS. Entrega funcional con JSON importables y dependencia documentada, app, migraciones, tests, datos/fixtures etiquetados, evidencia real, README final y presentación. No declarar como funcional lo no probado. Los lineamientos y decisiones aprobadas prevalecen sobre cualquier ejemplo previo.
