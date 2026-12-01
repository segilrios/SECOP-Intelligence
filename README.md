# SECOP Intelligence

Aplicación local para consultar oportunidades SECOP II, contrastarlas con información empresarial y generar expedientes internos de revisión. No presenta ofertas en SECOP.

## Estado al 2026-11-30

El camino de preparación por ID está integrado y comprobado en el n8n local, el servicio `processing` y el dashboard Streamlit. El workflow activo se llama `SECOP oportunidades, radar y borradores v4` (ID `P102bXLHPuOmvwkt`). La instancia tiene nueve workflows activos; se eliminaron 12 workflows inactivos tras guardar una copia local de la base anterior a la limpieza. La deduplicación de alertas y los gates se describen en `TASKS.md`.

El dashboard permite escribir un ID SECOP en **Radar**. El flujo consulta el proceso actual, revisa estado/fase/fecha de recepción, carga los datos empresariales, consulta comparables agregados de 36 meses y entrega un expediente interno PDF/DOCX/XLSX/ZIP con evidencia y brechas. El resumen incluye adjudicatarios agregados y serie mensual, con período y fuente visibles; no recomienda proveedores ni predice adjudicación. Un botón separado solicita secciones narrativas; n8n solo llama a OpenRouter si hay oportunidad publicada y vigente, pliegos versionados con requisitos y página/hash, y datos empresariales reales. Si falla el gate, devuelve una plantilla vacía con motivos y `modelInvoked=false`.

Caso consultado: `CO1.REQ.4431013`, servicios de vigilancia, UNSPSC `V1.92121504`, tipo `Decreto 092 de 2017`, presupuesto 76.488.939 COP. SECOP lo reporta como `Borrador`, sin fase, publicación o recepción informadas y con un enlace genérico al login. Por tanto, no está habilitado para presentar una oferta; el registro consultado no incluye enlaces a pliegos, lo cual no demuestra que no existan documentos publicados en otra sección de SECOP.

El CSV empresarial actual procede de un libro **sintético**. Finanzas, capacidad y experiencia se conectan a la evaluación automática, que queda marcada `demo_only`. Para el corte 2026-11 se usan 9 registros financieros y 50 registros operativos vigentes (85 personas sumadas entre filas; no representan cupos libres). Ningún rol corresponde a vigilancia física y no hay experiencia declarada con el UNSPSC exacto. No usar esos datos en una postulación real.

Los comparables consultan solo agregados filtrados por código UNSPSC, tipo contractual y ventana temporal de 36 meses. El resumen se cachea por un máximo de 24 horas; no se descarga ni persiste el histórico masivo. El corte anterior por solo categoría tuvo 2.916 procesos etiquetados; la cohorte actual, que también filtra procesos por `tipo_de_contrato`, tiene 670 (667 `No`, 3 `Sí`) y 89 contratos del tipo. También se muestran los diez nombres más frecuentes de `proveedor_adjudicado` (sin documento de proveedor) y una serie por mes de firma con conteo, mediana y total; son resultados descriptivos, no recomendaciones. `prediction.probability` permanece `null`.

## Recorrido de preparación

La pestaña inicial **Preparar oferta** ofrece un recorrido en tres pasos: consultar el proceso por ID y generar secciones, descargar el DOCX para revisarlo, y adjuntar los archivos que se quieren reunir en un ZIP. El ZIP contiene los archivos aportados y un índice con huellas SHA-256 y verificaciones pendientes. Acepta hasta 30 archivos PDF/DOCX/XLSX/CSV, 10 MB por archivo y 40 MB en total. El modo sintético queda identificado como demostración.

La lista comprueba el estado, la fecha, documentos versionados, identificación sintética, contenido y la declaración del usuario. La casilla de revisión es una declaración: la aplicación no valida independientemente las firmas, el contenido de los anexos ni su cumplimiento. Antes de presentar es necesario comprobar de nuevo las condiciones en SECOP. Para cargar pliegos, usa **Documentos**; para detalle de oportunidades, usa **Radar**.

1. Inicia los contenedores: `docker compose up -d --build`.
2. Abre `https://localhost:8443` y entra a **Radar**.
3. Escribe el ID del proceso y pulsa **Verificar y preparar expediente interno**.
4. Revisa la vigencia, el resumen de finanzas/capacidad/experiencia, los comparables y los faltantes.
5. Descarga PDF, DOCX, XLSX o ZIP. El manifiesto registra SHA-256 y `submissionAllowed=false`.

El caso Borrador debe aparecer bloqueado. Para un proceso vigente, aún se requiere revisar pliegos/adendas, validar todos los requisitos y reemplazar el dataset sintético por información real antes de preparar una oferta.

## Workflows

`radar_orquestado.json` concentra consulta de oportunidades, afinidad y preparación por ID. El dashboard llama `POST /webhook/v1/borrador-orquestado`. La ruta ordinaria bloquea oportunidades no publicadas y empresas sintéticas antes de invocar el modelo. La ruta separada de demostración sintética generó cinco secciones con fuentes para revisión humana; `submissionAllowed=false` permanece en ambas rutas. Los archivos fuente mantienen nueve definiciones en `n8n/workflows`; exports anteriores se guardan en `n8n/archivados/`.

Asocia dentro de n8n las credenciales locales y configura `INGEST_DATABASE_URL`, `READ_DATABASE_URL` e `INGEST_WORKER_TOKEN`. Los JSON del repositorio no deben contener contraseñas ni tokens. Los workflows reemplazados en `n8n/archivados/` son solo referencia.

El agente usa el modelo `google/gemini-3.7-flash` a través de la credencial OpenRouter ya guardada en n8n, con temperatura 0. `OPENROUTER_MODEL` permite cambiarlo localmente. OpenRouter documenta soporte de function calling para [Gemini 3.7 Flash](https://openrouter.ai/google/gemini-3.7-flash) y marca [Gemini 2.5 Flash](https://openrouter.ai/google/gemini-2.5-flash) como en retirada. La clave no se guarda en el workflow ni en Git.

## Preparación local

1. Copia `.env.example` a `.env` y configura valores secretos en el equipo local; no subas `.env`.
2. Genera la contraseña de aprobación local con `scripts/configurar_aprobador.py`; protege `.env` y `data/security/aprobador_inicial.txt` con permisos `0600`.
3. Convierte el libro empresarial solo según `data/empresa/README.md`. El conversor no sustituye el original y los archivos empresariales no se versionan.
4. Ejecuta `docker compose up -d --build`, confirma `docker compose ps` y revisa migraciones existentes antes de aplicar cambios sobre un volumen con datos.
5. El proxy Caddy genera una CA local. El certificado está en `data/security/caddy-local-root.crt`. HTTPS en `https://localhost:8443` respondió HTTP 200 y verificó TLS al pasarle ese certificado a `curl`. `certutil` no está instalado en este equipo y no se toca el trust store global; para confiar en la CA en el navegador, impórtalo manualmente:
   - **Chrome:** `chrome://certificate-manager/localcerts/usercerts` (o *Configuración → Privacidad y seguridad → Seguridad → Gestionar certificados → Autoridades → Importar*).
   - **Firefox:** *Ajustes → Privacidad y seguridad → Certificados → Ver certificados → Autoridades → Importar* y marcar *Confiar en esta CA para identificar sitios web*.
   Ver detalle en `evidencias/T21/README.md`.

## Verificación

Con `.venv` preparado, ejecutar:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m py_compile app/app.py processing/*.py
python3 scripts/validar_paquete.py
docker compose ps
```

Las evidencias por tarea están en `evidencias/`. Un expediente interno de demostración quedó en `data/outputs/interno/`; esa carpeta está excluida de Git. El paquete no es una oferta y `submissionAllowed=false`. Las tareas siguen parciales o bloqueadas donde faltan documentos oficiales, datos reales, importación de CA o validación de descifrado tras restaurar n8n; revisar `TASKS.md` y `contexto/MATRIZ_CUMPLIMIENTO.md`.

Último QA: `.venv/bin/python -m pytest -q` → 124 pruebas pasaron; `scripts/validar_paquete.py` y compilación pasaron en el corte previo. El backup/restore aislado de `secop` comparó 20 tablas y el de n8n restauró 39 tablas, 21 workflows, 2 credenciales cifradas y 321 ejecuciones. Chrome revisó navegación y escenarios; HTTPS, salud de Streamlit y UI n8n respondieron HTTP 200. n8n usa `OPENROUTER_MODEL=google/gemini-3.7-flash`. Detalle en `evidencias/T21/README.md`.

## Alcance y límites

- Los puntajes de afinidad son orientativos y no prueban habilitación.
- Las razones, importes y documentos deben estar sustentados por la fuente oficial o por registros empresariales verificados.
- La fecha de cierre solo se considera confirmada cuando el campo oficial está presente y vigente.
- No hay datos de oferta a nivel de participante para estimar probabilidad empresarial de adjudicación.
- Las aprobaciones registran seguimiento interno; el sistema no publica ni presenta ofertas.
