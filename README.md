# SECOP Intelligence — Paquete de construcción v2

**Estado: implementación parcial en curso. El MVP integrado todavía no se ha verificado.** Este repositorio es el punto de partida autocontenido para un agente local, no un sistema desplegado. Los archivos de contratos, SQL y fixtures son insumos iniciales, no evidencia de funcionamiento. No contiene el CSV real de la empresa ni credenciales.

## Estado de implementación local

La aplicación inicial incluye consultas SECOP acotadas, un panel Streamlit, validación del CSV de ejemplo, simulación básica, descarga XLSX interna y extracción local de PDF. `data/empresa/empresa_dummy.csv` contiene datos ficticios y `data/empresa/empresa.csv` queda reservado para el archivo real. El parser valida un esquema explícito de columnas y admite un mapeo configurable para formatos UTF-8 compatibles. Los demás componentes de la especificación siguen pendientes o parciales, como se indica en `TASKS.md` y `evidencias/`. `Presentacion.pdf` es un borrador de diez diapositivas generado desde `Presentacion.py`.

El daemon Docker no es accesible para el usuario actual. La configuración de Compose pasó validación sintáctica, pero las imágenes, migraciones, workflows, HTTPS y recorridos integrados no se han probado. El almacenamiento atómico y un workflow inactivo permiten preparar muestras acotadas de SECOP. El descargador histórico tiene paginación, checkpoint y reintentos probados con fixtures. La descarga histórica real y la prueba en PostgreSQL del importador transaccional están pendientes. La carpeta `data/raw/secop/procesos` debe ser escribible por el usuario del contenedor antes de activar ese workflow. El agente OpenRouter es un workflow experimental inactivo con memoria temporal, requiere credencial y no se ha probado. El chat principal informa que todavía no está conectado. Los borradores del radar son parciales, se mantienen en la sesión y no habilitan acciones de aprobación. La sincronización empresarial y la función de confirmación son código inicial que requiere roles separados, activación y pruebas reales de transacciones y concurrencia antes de su uso. No existe interfaz de aprobación comercial activa.

### Comprobaciones locales

Crear un entorno con `python3.12 -m venv .venv`, instalar `-r app/requirements.txt -r processing/requirements.txt pytest==8.3.5 httpx==0.28.1` con `.venv/bin/pip install` y ejecutar `.venv/bin/python -m pytest -q` y `.venv/bin/python -m py_compile app/app.py processing/*.py`. Para validar Compose sin contraseñas reales, ejecutar `POSTGRES_PASSWORD=example N8N_DB_PASSWORD=example INGEST_DB_PASSWORD=example READ_DB_PASSWORD=example N8N_ENCRYPTION_KEY=example INTERNAL_WEBHOOK_TOKEN=example docker compose config --quiet`.

### Preparación del stack

1. Copiar `.env.example` a `.env` y configurar contraseñas únicas, clave de cifrado y token interno. El archivo `.env` está excluido de Git.
2. Para el ejemplo sintético, establecer `COMPANY_FILE=empresa_dummy.csv`. La opción `empresa.csv` admite el esquema documentado en `data/empresa/README.md`. Si el archivo tiene otras columnas, crear `config/company_mapping.json` desde el ejemplo y ajustar el mapeo. Las convenciones de fecha e importes deben corresponder al esquema documentado.
3. Con Docker autorizado, ejecutar `docker compose up -d --build`, abrir `http://localhost:5678` y crear el usuario administrador local de n8n. Importar y activar `n8n/workflow.json` y los workflows `empresa.json`, `afinidad.json`, `alertas.json`, `borrador.json`, `caja.json`, `escenario.json`, `escenarios.json` y `oportunidades.json` desde `n8n/workflows/`. Verificar cada ruta antes de usar el sistema.
4. Abrir `https://localhost:8443`. Caddy emite una CA local, que debe instalarse como confiable en el cliente para validar HTTPS.
5. La inicialización define cuentas PostgreSQL separadas para lectura, ingesta y la base de n8n. `READ_DATABASE_URL` configura la lectura de alertas, por ejemplo `postgresql://secop_read:<contraseña-codificada>@postgres:5432/secop`. Para ingesta se usa el usuario `secop_ingest`. Los caracteres especiales de la contraseña deben codificarse para URL. La sincronización automática necesita configurar `INGEST_DATABASE_URL` con la cuenta de ingesta, definir `INGEST_WORKER_TOKEN` distinto del token de lectura y verificar sus permisos. Los workflows `sincronizar_empresa.json` y `sincronizar_radar.json` están inactivos. El segundo prepara una muestra acotada, la importa y evalúa alertas sobre el mismo lote. Deben validarse transacciones, permisos y recuperación antes de activarlos. Las muestras anteriores que no declaran cobertura completa no se pueden importar. La función de confirmación necesita una identidad autenticada, rol de aprobación independiente y pruebas de concurrencia.

El archivo `agente_openrouter.experimental.json` es un borrador de integración separado del chat principal. No configurarlo con información empresarial real ni activarlo hasta configurar la credencial, acordar el límite de gasto y comprobar compatibilidad de nodos, memoria y evidencia.


## Producto
Sistema agéntico de inteligencia comercial para un proveedor de electrónica y electricidad en Colombia. Detecta licitaciones, suministros, servicios y proyectos; descarga y sincroniza datos históricos de SECOP II con una carpeta local automáticamente; extrae patrones, estima adjudicación si hay datos suficientes para validarlo y prepara propuestas técnicas y económicas según inventario, costos y flujo de caja. El usuario consulta y refina mediante chat web HTTPS; recibe alertas y borradores automáticos; revisa, confirma y descarga documentos. No presenta ofertas oficialmente.

## Arranque del agente
1. Extraer el paquete; abrir la raíz `SECOP-Intelligence/` en el agente de desarrollo local.
2. Leer `PROMPT_INICIAL.md`, `AGENTS.md`, `SPEC.md`, `PLAN.md`, `TASKS.md`, `DECISIONS.md` y `contexto/LINEAMIENTOS_ACADEMICOS.md`.
3. Leer las especificaciones en `diseno/`, los prompts de ejecución en `prompts/` y las skills correspondientes.
4. Revisar referencias de Clase 10/11 siguiendo `contexto/REFERENCIAS.md` y el notebook original. No copiar el caso logístico ni la solución reservada al profesor.
5. Colocar el CSV real en `data/empresa/empresa.csv`; configurar el mapeo real después de inspeccionar columnas. Si aún no existe, usar exclusivamente el fixture etiquetado de `tests/fixtures/` para pruebas.
6. Copiar `.env.example` a `.env` y completar localmente; no subir secretos. Implementar tareas en orden, comenzando por T00. No activar descargas ilimitadas.
7. Verificar este paquete con `python scripts/validar_paquete.py`. Después de implementar, ejecutar los tests y comandos documentados en `TASKS.md`.

## Lectura por objetivo
| Archivo | Función |
|---|---|
| SPEC.md | Historias, requisitos, límites, criterios medibles |
| PLAN.md | Diseño de servicios, separación de responsabilidades, riesgos |
| TASKS.md | Dependencias, entregables, evidencia y definición de terminado |
| DECISIONS.md | Decisiones P01–P30, E01–E05 y defaults |
| diseno/ | Contratos, workflows, datos, modelos, optimización, UX, documentos y seguridad |
| prompts/ | Instrucciones runtime independientes del agente desarrollador |
| database/ | Borrador DDL para migraciones; revisar antes de aplicar |
| tests/ | Matriz de aceptación, fixtures y smoke de webhook para sistema implementado |
| contexto/ | Enunciado íntegro y referencias originales; documentos previos no normativos |
| n8n/, app/, processing/ | Guías de construcción, no implementaciones terminadas |

## Entrega final exigida
Crear `n8n/workflow.json` importable (agente principal) y JSON de cada dependencia, `app/app.py`, `app/requirements.txt`, `app/.env.example`, `Presentacion.pdf` y su fuente, además de tests, evidencias y documentación de arranque. El paquete no incluye esos entregables como si estuvieran terminados.
