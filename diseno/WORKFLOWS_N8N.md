# Workflows n8n — diseño implementado

La instancia local mantiene nueve workflows activos. Sus nueve definiciones reproducibles viven en `n8n/workflows/`; exports sustituidos viven en `n8n/archivados/`. Las versiones inactivas de la instancia y sus ejecuciones se conservan. No importar exports archivados ni borrar workflows históricos: n8n elimina ejecuciones al borrar un workflow.

| Definición activa | Responsabilidad |
|---|---|
| `radar_orquestado.json` | Consulta SECOP dirigida por UNSPSC empresarial, filtros (`q`, `department`, `onlyVigente`) y exclusión de fechas nulas; evaluación de afinidad multicriterio y expediente por ID con rama narrativa detrás de gates. |
| `consultas_orquestadas.json` | Empresa, alertas, caja y consultas empresariales agrupadas. |
| `agente_orquestado.json` | Chat-control, memoria PostgreSQL y seis herramientas (`Inventario ficticio`, `Radar SECOP`, `Oportunidades_SECOP`, `Simular_escenarios`, `Guia_registro`, `Registrar_confirmado` ligada exclusivamente al objeto `approval` autenticado); OpenRouter con Gemini 3.7 Flash, temperatura 0 y `saveDataSuccessExecution: "none"`. |
| `confirmacion_orquestada.json` | Inicio de sesión del aprobador, preparación, confirmación y consulta de registros. |
| `escenarios_orquestados.json` | Escenarios financieros y validación de entradas/resultados (`Calcular costo base → Generar escenarios`). |
| `documentos_orquestado.json` | Extracción local de páginas, detección de candidatos de requisitos y cruce automático `Cruzar requisitos con empresa` (`/v1/documentos/matriz-cumplimiento`). |
| `documentos_versionar.json` | Registro/versionado de documentos por proceso con hash y transacciones seguras. |
| `empresa_orquestada.json` | Consulta y sincronización del snapshot empresarial versionado. |
| `sincronizacion_orquestada.json` | Sincronización programada de empresa, consulta SECOP acotada, importación y generación de alertas. |

## Borrador narrativo

El dashboard llama `POST /webhook/v1/borrador-orquestado`. Con `includeProposalSections=true`, el workflow permite invocar una única cadena OpenRouter solo si el proceso está publicado y vigente con plazo abierto, la empresa es real y versionada con datos financieros/operativos/de experiencia, y existen pliegos versionados con requisitos y referencias de página/hash. La rama de bloqueo devuelve plantilla vacía, brechas y `modelInvoked=false`; nunca invoca al modelo. Una respuesta generada debe citar solo evidence IDs suministrados, pasa una validación de fuentes y requiere revisión humana. No se habilita ni se envía oferta alguna.

El caso de prueba actual `CO1.REQ.4431013` está en Borrador y usa datos sintéticos, así que sirve para verificar el bloqueo sin consumir tokens. La generación narrativa requiere una oportunidad vigente, datos empresariales reales y pliegos oficiales versionados; mientras no estén disponibles, esa rama permanece sin prueba de generación.

## Integridad y límites

- `OPENROUTER_MODEL=google/gemini-3.7-flash`; el chat-control permite hasta 10 iteraciones, mientras la redacción usa una sola llamada, máximo 8.192 tokens y cero reintentos.
- La credencial OpenRouter vive en n8n, enlazada a los nodos; no se copian claves a JSON/Git.
- Las consultas comparables son temporales y agregadas por UNSPSC/tipo; no hay barrido masivo ni persistencia de proveedores.
- El expediente se conserva como interno; estados no vigentes, falta de evidencia y datos sintéticos bloquean el uso comercial.
- Para importar, usar solamente las nueve definiciones vigentes, asociar credenciales de la instancia y evitar activar rutas duplicadas. Ver `n8n/README.md`.
