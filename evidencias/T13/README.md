# T13 — Estado parcial

Fecha: 2026-11-29. Tests con PDF textual generado en memoria comprueban número de página, texto, hash de fuente y lectura del informe PDF generado. La extracción informa cuando no hay texto y rechaza archivos inválidos o protegidos.

Un buscador por reglas identifica fragmentos candidatos con página y los marca para revisión, probado con texto sintético. No es una extracción semántica completa. La relación con un proceso, el control de adendas y las pruebas OCR aún están pendientes.

## Orquestación y versionado — 2026-11-29

El workflow activo `documentos_orquestado.json` valida la petición, extrae páginas y solicita candidatos con referencia de página. Desde el contenedor de Streamlit se comprobó un PDF sintético, con respuesta 200, una página y un candidato, un token inválido con 401 y un PDF inválido con 422. `documentos_versionar.json` registra el hash y versión de un PDF ligado a un proceso importado. En una transacción PostgreSQL revertida se verificaron versiones 1 y 2, deduplicación y que un borrador anterior pasa a `stale`. Una invocación HTTP con proceso inexistente devolvió 422, y sin token 401. Falta comprobar el registro HTTP exitoso sin alterar información comercial real y la invalidación de una confirmación pendiente con identidad autenticada.

Con posterioridad se probó el workflow de versionado HTTP con un proceso y dos PDF sintéticos identificados únicamente para la prueba. La primera llamada registró la versión 1, la repetición devolvió la versión 1 sin cambios y la adenda registró la versión 2, todas con HTTP 200. Los registros y archivos exclusivos de esa prueba se retiraron al terminar. La invalidación de borradores se probó en la transacción revertida descrita arriba.

## Matriz Pliego ↔ Empresa y alerta de adenda — 2026-11-30

Se implementó `match_requirements_against_company` (`POST /v1/documentos/matriz-cumplimiento`), conectada explícitamente en `n8n/workflows/documentos_orquestado.json` mediante el nodo `Cruzar requisitos con empresa` → `Matriz disponible` → `Responder análisis`, en `processing/proposal_packet.py` (`requirementMatrix`) y en `app/app.py` (matriz visual + banner de adenda desactualizada con botón de regeneración tras registrar una nueva versión).

Prueba live (`POST http://n8n:5678/webhook/v1/documentos-orquestado` con PDF sintético de 3 requisitos): HTTP `200`, `complianceMatrix.summary = {total: 3, withDeclaredSupport: 2, externalDocumentRequired: 1, toVerify: 0, syntheticCompany: true}`, categorizando `Jurídico` (`requiere_soporte_externo`), `Experiencia / UNSPSC` (`respaldo_parcial_declarado` con contratos `#2023-005` / `#2026-008`) y `Operativo / Plazo` (`respaldo_parcial_declarado`).
