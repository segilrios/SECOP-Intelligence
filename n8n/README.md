# Workflows de n8n

`workflows/` contiene las nueve definiciones correspondientes a los nueve workflows activos de la instancia local. El radar consolidado está activo como `SECOP oportunidades, radar y borradores v4` (ID `P102bXLHPuOmvwkt`, 58 nodos). Se eliminaron 12 workflows inactivos y sus ejecuciones asociadas de la instancia. Antes de la limpieza se guardó `data/backups/n8n/n8n-before-cleanup.dump`, fuera de Git; su restauración integral no se ha probado.

`workflow.json` es un enlace simbólico a `workflows/agente_orquestado.json`, la entrada del agente solicitada en la estructura académica. Es la misma definición, no otro workflow que deba importarse. Para la funcionalidad integral se requieren las nueve definiciones de `workflows/`; importar también el enlace crearía un duplicado. En sistemas que no soporten enlaces simbólicos, abrir el archivo de destino directamente.

| Definición | Funciones agrupadas |
|---|---|
| `radar_orquestado.json` | Oportunidades SECOP dirigidas por UNSPSC y filtros (sin fechas nulas), afinidad multicriterio y expediente por ID con borrador narrativo opcional detrás de un gate. |
| `consultas_orquestadas.json` | Empresa, alertas, caja y consultas de escenarios. |
| `agente_orquestado.json` | Chat con memoria PostgreSQL y cinco herramientas: empresa sintética (perfil/inventario/resúmenes), radar, oportunidades SECOP, guía de registro y `Registrar_confirmado` (solo con `approval` autenticado). No guarda datos de ejecución (`saveDataSuccessExecution: "none"`). |
| `confirmacion_orquestada.json` | Ingreso, preparación, confirmación y consulta de registros para aprobación local. |
| `escenarios_orquestados.json` | Evaluación de escenarios financieros. |
| `documentos_orquestado.json` | Extracción de páginas y candidatos de requisito. |
| `documentos_versionar.json` | Registro de documentos y adendas con hash y versión. |
| `empresa_orquestada.json` | Lectura y sincronización del snapshot empresarial. |
| `sincronizacion_orquestada.json` | Sincronización programada de empresa, muestra SECOP, ingesta y alertas. |

Los exports que dejaron de ser definiciones vigentes se conservan en `archivados/`; sirven como referencia y no se deben importar encima de los flujos activos. `archivados/agente_workflow_duplicado.json` conserva la copia anterior de `workflow.json`, duplicada por `agente_orquestado.json`.

## Radar, expediente y gate narrativo

El dashboard llama `POST /webhook/v1/borrador-orquestado`. Para el expediente evaluativo basta `processId`; para solicitar secciones narrativas envía `includeProposalSections: true`. El workflow consulta el ID exacto en SECOP y prepara evaluación empresarial, comparables acotados y documentos versionados.

La rama narrativa solo invoca OpenRouter si SECOP confirma publicación y plazo vigente, la empresa es real y versionada con datos de finanzas/capacidad/experiencia, y existen pliegos versionados con requisitos que incluyan página y SHA-256. Si falla alguna condición, el workflow devuelve una plantilla de cinco secciones vacías con motivos, `modelInvoked=false` y `submissionAllowed=false`. Los renderers PDF/DOCX/XLSX/ZIP conservan secciones, brechas y fuentes. El borrador nunca se envía a SECOP y siempre requiere revisión humana.

El caso probado `CO1.REQ.4431013` está en `Borrador` y usa datos empresariales sintéticos. La ruta devolvió HTTP 200, cinco secciones vacías y `modelInvoked=false`; por tanto, la prueba de la rama narrativa consumió cero tokens. No se declara una prueba de generación con pliegos reales.

## OpenRouter

El nodo `OpenRouter` del agente conserva el enlace a la credencial `OpenRouter account` de la instancia y temperatura 0. El modelo se lee de `OPENROUTER_MODEL`; en runtime y en Compose es `google/gemini-3.7-flash`. Su ficha documenta function calling mediante `tools` y `tool_choice`: [Gemini 3.7 Flash](https://openrouter.ai/google/gemini-3.7-flash). [Gemini 2.5 Flash](https://openrouter.ai/google/gemini-2.5-flash) aparece en retirada.

La redacción narrativa usa la misma credencial almacenada en n8n, una llamada sin iteraciones, máximo 8.192 tokens, cero reintentos y temperatura 0. Nunca se copia la API key al JSON o al repositorio. El nodo junto a la credencial documenta el gate y los límites.

## Consultas y límites

La consulta histórica completa se retiró de los workflows. Los comparables usan consultas públicas agregadas de 36 meses por UNSPSC y tipo contractual cuando existe, y conservan estadísticas por no más de 24 horas. El resumen incluye top 10 `proveedor_adjudicado` por cantidad/mediana/total y serie mensual `date_trunc_ym(fecha_de_firma)`; no se solicita `documento_proveedor` ni se retienen filas crudas. Estos adjudicatarios son descriptivos y no recomendaciones. El contexto de propuesta lleva sus IDs de fuente, período y filtros con una advertencia explícita; el fallback conserva `probability=null` y no estima la posibilidad de que esta empresa gane.

## Importación local

Importa solo las nueve definiciones listadas en la tabla y asocia las credenciales locales de OpenRouter/PostgreSQL cuando aplique. Configura `INGEST_DATABASE_URL`, `READ_DATABASE_URL` e `INGEST_WORKER_TOKEN` según el README principal. Revisa primero las rutas y la configuración activa para evitar webhooks duplicados. Los JSON del repositorio no deben contener contraseñas ni tokens.

La definición del radar incluye una demostración explícita: el dashboard envía `syntheticDemo=true` junto a `includeProposalSections=true`. El gate exige que la empresa esté marcada sintética en el snapshot y sus metadatos, y que coincida su SHA-256 con la versión del expediente; exige también registros de finanzas, ejecución y experiencia. El texto generado se identifica como demostración y los archivos internos llevan la misma marca. `submissionAllowed` permanece falso. Esta rama permite ensayar con un proceso sin pliegos o vigencia confirmados, sin presentarlo como elegible ni como oferta. Para la rama ordinaria se mantienen los controles de publicación, plazo, pliegos versionados y empresa real. La definición está activa en la instancia local y se comprobó con el CSV sintético ampliado el 2026-11-30: cinco secciones con fuentes para revisión humana. Una primera respuesta del modelo llegó truncada; se ajustó el límite y la segunda llamada respondió correctamente.
