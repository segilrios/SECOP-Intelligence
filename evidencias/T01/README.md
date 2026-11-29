# T01 — Estado parcial

Fecha: 2026-11-29. `docker compose config --quiet` ejecutado con variables de ejemplo devolvió código 0. El stack define PostgreSQL, n8n, procesamiento, Streamlit y Caddy.

`docker info --format '{{.ServerVersion}}'` falló con `permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`. No se han construido ni iniciado contenedores. HTTPS, migraciones, conectividad de red, permisos de base de datos, importación y activación de workflows quedan sin verificar. Caddy usa una CA interna cuyo certificado debe ser confiable en el equipo cliente.

Streamlit se inició por separado en `127.0.0.1` y `GET /_stcore/health` respondió `ok`. Esta comprobación solo valida que el servidor local arranque. La interacción de interfaz se ha probado con AppTest y un cliente n8n simulado.
