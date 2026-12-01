# Presentación y demostración

## Presentación

`Presentacion.py` genera `Presentacion.pdf` con diez páginas que siguen los diez puntos de la rúbrica. El equipo y los enlaces están señalados como pendientes, sin valores inventados. Actualizar las afirmaciones al corte de ejecución que realmente se vaya a mostrar y volver a generar con `.venv/bin/python Presentacion.py`.

## Guion de ensayo: máximo diez minutos

Este guion describe un **ensayo integrado pendiente**, no una prueba ya realizada. Una prueba anterior de T03 sí comprobó dos turnos y aislamiento: la sesión A recordó `NARANJA-742` y la B respondió `DESCONOCIDO`. La guía de registro fue invocada y devolvió una intención no persistida; la confirmación sintética se probó por separado en T06. Usar datos empresariales sintéticos etiquetados y un registro de demostración aislado. No presentar una oferta en SECOP.

1. **0:00–1:30 · Memoria y recuperación al recargar:** iniciar conversación en `Asistente`, hacer una pregunta natural (saludo o consulta de memoria con un código no privado) y seguir en la misma sesión; recargar la pestaña (`F5`) para demostrar que la sesión (`?session=<uuid>`) recupera la conversación desde PostgreSQL. Abrir `Nueva conversación` y verificar que no conozca ese dato.
2. **1:30–3:00 · Fuente de verdad y búsqueda personalizada:** preguntar al agente qué servicios y productos tiene la empresa (`Inventario ficticio`) y mostrar en `Inicio` / `Oportunidades -> Recomendadas para mi empresa` las licitaciones vigentes ordenadas por código UNSPSC, inventario, región y cuantía, con sus motivos de encaje. Aclarar que el CSV es sintético y no acredita elegibilidad real.
3. **3:00–5:30 · Escritura con control desde el agente:** pedir al agente registrar un proceso por ID (`Guia_registro` devuelve intención no persistida y nunca escribe por texto libre). Ir a `Propuestas`, iniciar sesión con el aprobador local, preparar la revisión, mostrar el conteo sin marcar la casilla (sin POST), marcarla y pulsar `Confirmar registro`: la UI envía `/chat-control` con el objeto `approval` verificado y el agente ejecuta `Registrar_confirmado` tras la validación transaccional, devolviendo el recibo. La operación registra seguimiento interno y nunca presenta ofertas en SECOP. Limpiar solo los registros identificados como pruebas.
4. **5:30–7:30 · Función distintiva:** consultar una oportunidad por ID y enseñar vigencia, brechas y comparables históricos con filtros, período y fuentes. La ventana histórica es agregada y no estima probabilidad de adjudicación.
5. **7:30–9:00 · Artefacto:** usar la generación de demostración sintética, tras autorizarla, y descargar un expediente o ZIP. Abrirlo para enseñar secciones, fuentes y la indicación de demostración.
6. **9:00–10:00 · Límites:** explicar que sin pliegos y datos de una empresa real no se acredita cumplimiento ni se produce una oferta lista para presentar; mostrar matriz y pendientes.

Cronometrar una ejecución completa y guardar resultado real, fecha, versión, datos utilizados y limitaciones en `evidencias/T22/`. Si la fuente externa o el modelo no responden, identificar capturas como evidencia previa: no presentar fixtures como una ejecución en vivo.

## Preparación de entrega

- Confirmar estado de servicios, credenciales configuradas y conexión local; nunca mostrar ni versionar secretos.
- Alinear las nueve definiciones `n8n/workflows/` con la instancia y seguir `n8n/README.md` para su importación. `n8n/workflow.json` es un enlace a la definición del agente; no importarlo adicionalmente como duplicado.
- Completar integrantes, responsabilidades y enlaces cuando el equipo los proporcione.
- Revisar Git antes de publicar: `.env`, backups, XLSX empresarial y datos generados deben quedar fuera del repositorio público.
