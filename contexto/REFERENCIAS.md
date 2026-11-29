# Referencias y procedencia

## Curso (obligatorio como patrón)
Repositorio https://github.com/UN-GCPDS/ProcesamientoLenguajeNatural/tree/main. Revisar `Clase 10/Clase10 - Agente Logistica UNAL.json`, `Clase 10/Peticion.py`, `Clase 10/Guia_Codespace.md`; `Clase 11/Clase11 - Agente Logistica UNAL.json`, `SPEC.md`, `PLAN.md`, `TASKS.md`, `AGENTS.md`, `starter/`, `skills/`. La documentación del curso indica que la solución de referencia del profesor no debe utilizarse para el ejercicio. Tomar como patrones webhook POST, AI Agent, OpenRouter temp 0, Simple Memory por sessionId, tools de lectura y API, toolDescription, `[{output}]` o `{output}`, DNS interno `http://n8n:5678`, thin-client, pypdf/fpdf2, checkbox sin POST, evidencia y SDD. La escritura definitiva se añade en clase mediante tool; nuestro diseño usa guard separado más fuerte. La rama PDF de clase es preview simple; no asumir que ya extrae requisitos por LLM. No copiar logística ni credenciales. Registrar commit de referencia al implementar.

## SECOP y tecnología
- https://www.datos.gov.co/resource/p6dx-8zbt.json
- https://www.datos.gov.co/resource/jbjy-vk9h.json
- https://www.datos.gov.co/api/views/p6dx-8zbt.json
- https://www.datos.gov.co/api/views/jbjy-vk9h.json
- https://www.colombiacompra.gov.co/ (datos abiertos y guías SECOP II)
- https://dev.socrata.com/ (SoQL, filtros, paginación, App Token)
- https://docs.n8n.io/ (HTTP Request, AI Agent, memory, workflows, files, deployment)
- https://openrouter.ai/docs/ (modelos y herramientas)
- https://docs.streamlit.io/ ; https://www.postgresql.org/docs/ ; https://scikit-learn.org/stable/

## Insumos adjuntos
`referencias/Pipeline_SECOP_Interactivo.ipynb` original; `system_prompt_busqueda_original.md` y `system_prompt_propuesta_original.md` originales; `Notas_originales.png`; `Planeacion_previa_NO_NORMATIVA.docx` preservada como contexto histórico. Las referencias antiguas pueden mencionar bases de personal/experiencia ficticias; quedan sustituidas por el CSV único aprobado. Prompt RetainAI sirve sólo como patrón de instrucciones, no como alcance funcional. Ver `PROMPT_INICIAL.md` y prompts adaptados. No se ejecutó aquí el notebook ni se consultaron endpoints en vivo; validar en T02. El enunciado académico completo está en LINEAMIENTOS_ACADEMICOS.md.
